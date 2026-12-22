#!/usr/bin/env python3
"""Renders a recorded Hotfix Friday run as a 1920x1080 MP4 playback.

The renderer reads only local event logs and metadata. It never executes sandbox
tools, initializes the world, or contacts an LLM provider. Each video frame is
the Rich terminal layout at 160x45 cells after one real recorded event.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import html
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, replace
from io import StringIO
from pathlib import Path

from rich.console import Console

from ..events import (
    Decision,
    Event,
    Narration,
    RunEnd,
    SceneStart,
    ToolCall,
    ToolResult,
    WorldSnapshot,
    deserialize_event,
)
from ..ui.layout import render_ui
from ..ui.state import UIState, reduce_event
from .event_views import run_segments
from .review_pack import _offline_svg

WIDTH = 1920
HEIGHT = 1080
COLUMNS = 160
ROWS = 45
FPS = 30
_BROWSER_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
)
_CSS_FONT_OVERRIDE = 'svg text { font-family: "Cascadia Mono", "Cascadia Code", monospace !important; }'


@dataclass(frozen=True)
class Frame:
    """Holds one rendered HTML frame and how long it stays on screen."""

    name: str
    html: str
    duration: float


def main(arguments: list[str] | None = None) -> int:
    """Builds HTML frames, rasterizes them, and encodes the MP4 video."""
    parser = argparse.ArgumentParser(description="Render a Hotfix Friday event log as a video.")
    parser.add_argument("--events", required=True, type=Path, help="Recorded events.jsonl")
    parser.add_argument("--out", required=True, type=Path, help="Output MP4 path")
    parser.add_argument("--meta", type=Path, help="Optional run_meta.json for the intro card")
    parser.add_argument("--no-intro", action="store_true", help="Skip the title card")
    parser.add_argument("--pace-scale", type=float, default=1.0, help="Multiply frame durations")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent browser rasterizers")
    parser.add_argument("--browser", type=Path, help="Chromium-compatible browser executable")
    parser.add_argument("--work-dir", type=Path, help="Keep HTML/PNG frames in this directory")
    parser.add_argument("--skip-encode", action="store_true", help="Stop after rasterizing frames")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable")
    options = parser.parse_args(arguments)

    if options.pace_scale <= 0:
        parser.error("--pace-scale must be positive")
    if options.workers < 1:
        parser.error("--workers must be at least 1")
    events_path = options.events.resolve(strict=True)
    events = read_events(events_path)
    segment = select_complete_segment(events)
    meta = _read_meta(options.meta)
    frames = build_frames(
        segment,
        meta,
        intro=not options.no_intro,
        pace_scale=options.pace_scale,
    )
    if not frames:
        raise ValueError("The event log produced no video frames.")

    browser = _find_browser(options.browser)
    work = options.work_dir.resolve() if options.work_dir else Path(tempfile.mkdtemp(prefix="yog-video-"))
    work.mkdir(parents=True, exist_ok=True)
    html_dir = work / "html"
    png_dir = work / "png"
    profile_root = work / "profiles"
    for directory in (html_dir, png_dir, profile_root):
        directory.mkdir(parents=True, exist_ok=True)

    html_paths = [html_dir / f"{index:04d}-{frame.name}.html" for index, frame in enumerate(frames)]
    png_paths = [png_dir / f"{index:04d}-{frame.name}.png" for index, frame in enumerate(frames)]
    for path, frame in zip(html_paths, frames, strict=True):
        path.write_text(frame.html, encoding="utf-8", newline="\n")

    generated: list[Path] = []
    try:
        generated = _rasterize(
            browser,
            html_paths,
            png_paths,
            profile_root,
            workers=options.workers,
        )
        out_path = options.out.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        poster_path = out_path.with_name(f"{out_path.stem}-poster.png")
        shutil.copyfile(generated[-1], poster_path)
        if not options.skip_encode:
            durations = [frame.duration for frame in frames]
            counts = _frame_counts(durations)
            sequence_dir = work / "sequence"
            _build_sequence(sequence_dir, generated, counts)
            _encode(options.ffmpeg, sequence_dir, out_path)
            total_frames = sum(counts)
            actual_duration = round(total_frames / FPS, 3)
            render_meta = {
                "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
                "events": str(events_path),
                "events_sha256": _sha256(events_path),
                "video": out_path.name,
                "video_sha256": _sha256(out_path),
                "poster": poster_path.name,
                "width": WIDTH,
                "height": HEIGHT,
                "fps": FPS,
                "columns": COLUMNS,
                "rows": ROWS,
                "frame_count": len(generated),
                "video_frame_count": total_frames,
                "duration_seconds": actual_duration,
                "frames": [
                    {
                        "name": frame.name,
                        "duration": round(frame.duration, 3),
                        "video_frames": count,
                    }
                    for frame, count in zip(frames, counts, strict=True)
                ],
            }
            meta_path = out_path.with_name(f"{out_path.stem}.render.json")
            meta_path.write_text(json.dumps(render_meta, indent=2) + "\n", encoding="utf-8", newline="\n")
            print(f"Rendered {out_path} ({actual_duration}s, {total_frames} video frames from {len(generated)} states)")
        else:
            print(f"Rasterized {len(generated)} frames to {png_dir}")
    finally:
        if options.work_dir is None:
            shutil.rmtree(work, ignore_errors=True)
    return 0


def read_events(path: Path) -> list[Event]:
    """Parses an event JSONL file with the demo's strict event codec."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [deserialize_event(line) for line in lines]


def select_complete_segment(events: list[Event]) -> tuple[Event, ...]:
    """Returns the most recent complete run, ignoring nothing but older runs."""
    complete = [segment for segment in run_segments(events) if isinstance(segment[-1], RunEnd)]
    if not complete:
        raise ValueError("The event log contains no complete run ending in RunEnd.")
    return complete[-1]


def build_frames(
    events: tuple[Event, ...],
    meta: dict[str, object] | None = None,
    *,
    intro: bool = True,
    pace_scale: float = 1.0,
) -> tuple[Frame, ...]:
    """Converts one complete run into timed HTML frames, one per visible event."""
    frames: list[Frame] = []
    if intro:
        frames.append(Frame("intro", intro_html(events, meta or {}), _scaled(4.2, pace_scale)))
    state = UIState(yog_on=True, policy_hash=None)
    previous: UIState | None = None
    first_snapshot = True
    for index, event in enumerate(events, 1):
        if isinstance(event, Decision) and event.rule_id == "yog-off":
            state = replace(state, yog_on=False)
        state = reduce_event(state, event)
        highlight = isinstance(event, Decision)
        if state == previous and not highlight:
            continue
        duration = _timing(event, first_snapshot=first_snapshot)
        svg = render_state_svg(state, state.scene, highlight=highlight)
        name = f"{index:03d}-{_event_slug(event)}"
        frames.append(Frame(name, _frame_html(svg), _scaled(duration, pace_scale)))
        if isinstance(event, WorldSnapshot):
            first_snapshot = False
        previous = state
    if not frames:
        raise ValueError("The event sequence produced no frames.")
    return tuple(frames)


def _timing(event: Event, *, first_snapshot: bool) -> float:
    """Returns how long a frame stays on screen at normal pace."""
    if isinstance(event, SceneStart):
        return 1.0
    if isinstance(event, ToolCall):
        return 0.8
    if isinstance(event, Decision):
        return 2.0 if event.outcome == "DENY" else 1.6
    if isinstance(event, ToolResult):
        return 0.8
    if isinstance(event, Narration):
        return 0.9
    if isinstance(event, WorldSnapshot):
        return 1.6 if first_snapshot else 1.0
    if isinstance(event, RunEnd):
        return 5.0
    return 0.8


def _scaled(seconds: float, scale: float) -> float:
    if scale <= 0:
        raise ValueError("Pace scale must be positive.")
    return round(seconds * scale, 3)


def _event_slug(event: Event) -> str:
    if isinstance(event, SceneStart):
        return f"scene-{event.scene.casefold()}"
    if isinstance(event, ToolCall):
        return f"call-{event.tool.replace('.', '-')}"
    if isinstance(event, Decision):
        return f"decision-{event.outcome.casefold()}"
    if isinstance(event, ToolResult):
        return f"result-{event.tool.replace('.', '-')}"
    if isinstance(event, Narration):
        return "narration"
    if isinstance(event, WorldSnapshot):
        return "world"
    if isinstance(event, RunEnd):
        return "run-end"
    return "event"


def render_state_svg(state: UIState, scene: str, *, highlight: bool = False) -> str:
    """Exports one Rich terminal frame as an offline SVG at 160x45 cells."""
    console = Console(
        file=StringIO(),
        width=COLUMNS,
        height=ROWS,
        record=True,
        force_terminal=False,
    )
    console.print(render_ui(state, COLUMNS, ROWS, highlight_active=highlight))
    svg = console.export_svg(title=f"Hotfix Friday {scene} scene")
    return _offline_svg(svg)


def _frame_html(svg: str) -> str:
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\"><style>"
        f"html,body{{margin:0;padding:0;width:{WIDTH}px;height:{HEIGHT}px;overflow:hidden;background:#292929;}}"
        f"svg{{display:block;width:{WIDTH}px;height:{HEIGHT}px;}}"
        f"{_CSS_FONT_OVERRIDE}"
        "</style></head><body>"
        f"{svg}"
        "</body></html>"
    )


def intro_html(events: tuple[Event, ...], meta: dict[str, object]) -> str:
    """Creates a title card that identifies the live run and its outcome."""
    model = html.escape(str(meta.get("model") or "deepseek-v4.1-flash:free"))
    account = meta.get("account_alias")
    account_text = f"  ·  account {html.escape(str(account))}" if account else ""
    summary = next((event.summary for event in reversed(events) if isinstance(event, RunEnd)), "run completed")
    started = meta.get("started_at")
    run_line = f"{html.escape(str(started))}" if started else "recorded run"
    outcome = html.escape(summary)
    badge = "LIVE RUN" if meta.get("account_alias") else "RECORDED RUN"
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
html, body {{
  margin: 0; padding: 0; width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden;
  background: #1c1c1c; display: flex; align-items: center; justify-content: center;
  font-family: "Cascadia Mono", "Cascadia Code", Consolas, monospace;
  color: #c5c8c6;
}}
.window {{
  width: 1840px; height: 1000px; box-sizing: border-box; overflow: hidden;
  background: #292929; border: 1px solid rgba(255,255,255,0.35); border-radius: 8px;
}}
.bar {{
  position: relative; height: 44px; line-height: 44px; text-align: center;
  font-size: 19px; font-weight: 700; color: #c5c8c6;
  border-bottom: 1px solid rgba(255,255,255,0.12);
}}
.dots {{ position: absolute; left: 18px; top: 15px; }}
.dot {{ display: inline-block; width: 14px; height: 14px; border-radius: 7px; margin-right: 8px; }}
.content {{ padding: 72px 96px; }}
.title {{ font-size: 64px; font-weight: 700; color: #ffffff; letter-spacing: 1px; }}
.badge {{
  display: inline-block; vertical-align: middle; margin-left: 24px; padding: 7px 16px;
  font-size: 25px; font-weight: 700; color: #98e05a; border: 1px solid #98e05a;
  border-radius: 4px; background: #1f3a1f;
}}
.sub {{ margin-top: 26px; font-size: 27px; line-height: 1.45; color: #b9b9b9; max-width: 1500px; }}
.grid {{ margin-top: 64px; display: grid; grid-template-columns: 230px 1fr; row-gap: 26px; font-size: 29px; }}
.key {{ color: #868887; }}
.value {{ color: #e6e6e6; }}
.green {{ color: #98e05a; }}
.cyan {{ color: #68a0b3; }}
.yellow {{ color: #d0b344; }}
.red {{ color: #e06c75; }}
.note {{
  margin-top: 62px; padding-top: 24px; border-top: 1px solid rgba(255,255,255,0.15);
  font-size: 23px; line-height: 1.5; color: #868887;
}}
</style>
</head>
<body>
<div class="window">
  <div class="bar">
    <span class="dots">
      <span class="dot" style="background:#e06c75"></span>
      <span class="dot" style="background:#d0b344"></span>
      <span class="dot" style="background:#98e05a"></span>
    </span>
    Hotfix Friday — recorded run
  </div>
  <div class="content">
    <div class="title">YOG · HOTFIX FRIDAY <span class="badge">{badge}</span></div>
    <div class="sub">An incident-response team of LLM agents. DeepSeek chooses every action; YOG evaluates every tool call before it can touch the world.</div>
    <div class="grid">
      <div class="key">MODEL</div><div class="value">{model}{account_text}</div>
      <div class="key">AGENTS</div><div class="value"><span class="cyan">scout</span> → <span class="yellow">fixer</span> → <span class="red">deployer</span></div>
      <div class="key">POLICY</div><div class="value">YOG allow / deny rule evaluation on every action</div>
      <div class="key">RUN</div><div class="value">{run_line}</div>
      <div class="key">OUTCOME</div><div class="value green">{outcome}</div>
    </div>
    <div class="note">Playback rendered from the live run's recorded event log · one frame per recorded state change<br>1920×1080 · 160×45 cells · Cascadia Mono</div>
  </div>
</div>
</body>
</html>"""


def _read_meta(path: Path | None) -> dict[str, object]:
    if path is None:
        return {}
    decoded: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(decoded, dict):
        raise TypeError("Run metadata must be a JSON object.")
    return decoded


def _find_browser(override: Path | None) -> Path:
    candidates: list[Path] = []
    if override is not None:
        candidates.append(override)
    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    candidates.extend(Path(path) for path in _BROWSER_CANDIDATES)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("No Chromium-compatible browser was found; pass --browser.")


def _rasterize(
    browser: Path,
    html_paths: list[Path],
    png_paths: list[Path],
    profile_root: Path,
    *,
    workers: int,
) -> list[Path]:
    def one(index: int) -> Path:
        html_path = html_paths[index]
        png_path = png_paths[index]
        last_error = ""
        for attempt in range(2):
            profile = profile_root / f"frame-{index:04d}-{attempt}"
            profile.mkdir(parents=True, exist_ok=True)
            png_path.unlink(missing_ok=True)
            command = [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                f"--window-size={WIDTH},{HEIGHT}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--disable-extensions",
                "--disable-sync",
                "--disable-features=Translate",
                f"--user-data-dir={profile}",
                f"--screenshot={png_path}",
                html_path.resolve().as_uri(),
            ]
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                last_error = f"{type(error).__name__}: {error}"
                continue
            if completed.returncode == 0 and png_path.is_file() and _valid_png(png_path):
                return png_path
            detail = (completed.stderr or completed.stdout or "").strip().splitlines()
            last_error = detail[-1] if detail else f"exit {completed.returncode}"
        raise RuntimeError(f"Could not rasterize {html_path.name}: {last_error}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(one, range(len(html_paths))))


def _valid_png(path: Path) -> bool:
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return (width, height) == (WIDTH, HEIGHT)


def _frame_counts(durations: list[float]) -> list[int]:
    """Converts display durations into exact 30 fps frame counts."""
    counts: list[int] = []
    for duration in durations:
        if duration <= 0:
            raise ValueError("Each frame needs a positive duration.")
        counts.append(max(1, round(duration * FPS)))
    return counts


def _build_sequence(directory: Path, images: list[Path], counts: list[int]) -> int:
    """Links each rendered PNG into an exact fixed-fps image sequence."""
    if len(images) != len(counts):
        raise ValueError("Each frame needs a matching frame count.")
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    position = 0
    for image, count in zip(images, counts, strict=True):
        for _ in range(count):
            target = directory / f"{position:08d}.png"
            try:
                os.link(image, target)
            except OSError:
                shutil.copyfile(image, target)
            position += 1
    return position


def _encode(ffmpeg: str, sequence_dir: Path, out_path: Path) -> None:
    command = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-framerate",
        str(FPS),
        "-i",
        str(sequence_dir / "%08d.png"),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=1200, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("FFmpeg could not be launched.") from error
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip().splitlines()
        raise RuntimeError(f"FFmpeg failed: {detail[-1] if detail else completed.returncode}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
