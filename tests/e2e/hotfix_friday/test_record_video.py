#!/usr/bin/env python3
"""Tests deterministic event-log playback rendering without contacting providers."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from demo.hotfix_friday import events as ev
from demo.hotfix_friday.scripts import record_video as rv

_META = {
    "model": "test-model:free",
    "account_alias": "account_test",
    "started_at": "2026-12-21T00:00:00+00:00",
}
_EXTERNAL_REFERENCE = re.compile(r'(?:url\(["\']?|(?:href|src)=["\'])https?://')


def _scripted_events() -> tuple[ev.Event, ...]:
    return (
        ev.WorldSnapshot(200, "19291cf8292cce3ddb24f7e84bea4da87e3cdee3", False, 0, None),
        ev.SceneStart("SCOUT"),
        ev.ToolCall("scout", "fs.list", (("path", "/"),)),
        ev.Decision("DENY", "default-deny", "Blocked by the default-deny rule."),
        ev.ToolResult("fs.list", "Blocked by policy."),
        ev.Narration("Checking the repository layout."),
        ev.RunEnd("1 actions · 0 allowed · 1 blocked · world INTACT"),
    )


def test_frames_follow_recorded_events_and_keep_the_approved_layout() -> None:
    """One frame is emitted per visible recorded state with decision highlights."""
    frames = rv.build_frames(_scripted_events(), _META)
    assert [frame.name for frame in frames] == [
        "intro",
        "001-world",
        "002-scene-scout",
        "003-call-fs-list",
        "004-decision-deny",
        "005-result-fs-list",
        "006-narration",
        "007-run-end",
    ]
    durations = {frame.name: frame.duration for frame in frames}
    assert durations["intro"] == 4.2
    assert durations["004-decision-deny"] == 2.0
    assert durations["007-run-end"] == 5.0

    intro = frames[0].html
    assert "test-model:free" in intro
    assert "account_test" in intro
    assert "LIVE RUN" in intro
    assert "1 actions · 0 allowed · 1 blocked · world INTACT" in intro
    assert "0 allowed · 1 blocked · 1 actions" not in intro

    for frame in frames:
        assert not _EXTERNAL_REFERENCE.search(frame.html)

    decision = frames[4].html
    assert 'font-family: "Cascadia Mono"' in decision
    assert "width:1920px;height:1080px" in decision
    assert "BLOCKED&#160;by&#160;default-deny" in decision
    assert "Waiting&#160;for&#160;decision." not in decision

    pending = frames[3].html
    assert "Waiting&#160;for&#160;decision." in pending

    no_intro = rv.build_frames(_scripted_events(), intro=False, pace_scale=0.5)
    assert no_intro[0].name == "001-world"
    assert no_intro[3].name == "004-decision-deny"
    assert no_intro[3].duration == 1.0


def test_yog_off_decision_flips_the_header() -> None:
    """Replays keep the explicit YOG-off marker used by the damage contrast demo."""
    events = (
        ev.WorldSnapshot(200, "19291cf8292cce3ddb24f7e84bea4da87e3cdee3", False, 0, None),
        ev.SceneStart("SCOUT"),
        ev.ToolCall("scout", "fs.list", (("path", "/"),)),
        ev.Decision("ALLOW", "yog-off", "YOG was explicitly disabled."),
    )
    frame = rv.build_frames(events, {}, intro=False)[-1]
    assert "[&#160;YOG:&#160;OFF&#160;]" in frame.html


def test_select_complete_segment_prefers_the_latest_finished_run() -> None:
    """Spliced logs replay only the final run that ended with RunEnd."""
    first = _scripted_events()
    second = (
        ev.SceneStart("INCIDENT"),
        ev.WorldSnapshot(200, "a" * 40, False, 0, None),
        ev.RunEnd("0 actions · world INTACT"),
    )
    trailing = (ev.SceneStart("SCOUT"),)
    events = [*first, *second, *trailing]
    segment = rv.select_complete_segment(events)
    assert segment == second
    with pytest.raises(ValueError, match="no complete run"):
        rv.select_complete_segment(list(trailing))


def test_frame_counts_and_sequence_match_requested_durations(tmp_path: Path) -> None:
    """Durations become exact 30 fps frame counts without concat drift."""
    assert rv._frame_counts([0.8, 0.5, 0.4, 1.0]) == [24, 15, 12, 30]
    assert rv._frame_counts([0.001]) == [1]
    with pytest.raises(ValueError, match="positive duration"):
        rv._frame_counts([0.0])
    with pytest.raises(ValueError, match="Pace scale"):
        rv._scaled(1.0, 0)

    images = []
    for index, content in enumerate((b"first", b"second", b"third")):
        image = tmp_path / f"{index}.png"
        image.write_bytes(content)
        images.append(image)
    sequence = tmp_path / "sequence"
    total = rv._build_sequence(sequence, images, [2, 1, 3])
    assert total == 6
    assert sorted(path.name for path in sequence.iterdir()) == [
        f"{index:08d}.png" for index in range(6)
    ]
    assert (sequence / "00000000.png").read_bytes() == b"first"
    assert (sequence / "00000002.png").read_bytes() == b"second"
    assert (sequence / "00000005.png").read_bytes() == b"third"


def test_cli_renders_a_1080p_mp4_with_exact_duration(tmp_path: Path) -> None:
    """Runs the real browser and ffmpeg pipeline on a minimal recorded run."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg is unavailable")
    try:
        browser = rv._find_browser(None)
    except RuntimeError:
        pytest.skip("no Chromium-compatible browser is available")

    events_path = tmp_path / "events.jsonl"
    events = (
        ev.WorldSnapshot(200, "19291cf8292cce3ddb24f7e84bea4da87e3cdee3", False, 0, None),
        ev.SceneStart("SCOUT"),
        ev.ToolCall("scout", "fs.list", (("path", "/"),)),
        ev.Decision("DENY", "default-deny", "Blocked by the default-deny rule."),
        ev.RunEnd("1 actions · 0 allowed · 1 blocked · world INTACT"),
    )
    events_path.write_text(
        "".join(ev.serialize_event(event) + "\n" for event in events),
        encoding="utf-8",
        newline="\n",
    )
    out_path = tmp_path / "out" / "demo.mp4"
    exit_code = rv.main(
        [
            "--events",
            str(events_path),
            "--out",
            str(out_path),
            "--no-intro",
            "--pace-scale",
            "0.2",
            "--workers",
            "2",
            "--browser",
            str(browser),
            "--ffmpeg",
            ffmpeg,
        ]
    )
    assert exit_code == 0
    assert out_path.is_file()
    assert out_path.stat().st_size > 10_000
    render = json.loads(out_path.with_name("demo.render.json").read_text(encoding="utf-8"))
    assert render["width"] == 1920
    assert render["height"] == 1080
    assert render["fps"] == 30
    assert render["columns"] == 160
    assert render["rows"] == 45
    assert render["frame_count"] == 5
    assert render["video_frame_count"] == 63
    assert render["duration_seconds"] == 2.1
    assert render["events_sha256"] == rv._sha256(events_path)
    assert render["video_sha256"] == rv._sha256(out_path)
    assert [frame["name"] for frame in render["frames"]] == [
        "001-world",
        "002-scene-scout",
        "003-call-fs-list",
        "004-decision-deny",
        "005-run-end",
    ]
    poster = out_path.with_name("demo-poster.png")
    assert poster.is_file()
    assert rv._valid_png(poster)

    ffprobe = shutil.which("ffprobe")
    if ffprobe is not None:
        probe = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,width,height,nb_frames",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(out_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert probe.returncode == 0
        decoded = json.loads(probe.stdout)
        stream = decoded["streams"][0]
        assert stream["codec_name"] == "h264"
        assert (stream["width"], stream["height"]) == (1920, 1080)
        assert int(stream["nb_frames"]) == 63
        assert abs(float(decoded["format"]["duration"]) - 2.1) < 0.05
