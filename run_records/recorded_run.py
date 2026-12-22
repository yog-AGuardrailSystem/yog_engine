#!/usr/bin/env python3
"""Runs a live demo/probe while recording HTTP JSON traffic and console output.

Secrets are never written: the Authorization header is redacted, and the
provider key is only passed through the selected credential environment variable.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

import httpx

SECRET_PATTERNS = (
    re.compile(r"\bthk_live_[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?)([^\s\"',}]+)"),
)
SAFE_RESPONSE_HEADERS = (
    "content-type",
    "retry-after",
    "x-th-free-resets",
    "x-th-free-used-pct",
    "x-th-plan",
    "x-th-request-id",
    "x-th-route-decision",
    "x-th-steering-applied",
    "x-th-upstream-model",
)


def redact(value: object) -> object:
    if isinstance(value, str):
        out = value
        for pattern in SECRET_PATTERNS:
            if pattern.groups:
                out = pattern.sub(r"\1[REDACTED]", out)
            else:
                out = pattern.sub("[REDACTED]", out)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {str(k): redact(v) for k, v in value.items()}
    return value


def redact_headers(headers: httpx.Headers) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in headers.items():
        if key.lower() == "authorization":
            result[key] = "[REDACTED]"
        elif key.lower() in {
            "content-type", "content-length", "accept", "user-agent",
        }:
            result[key] = value
    return result


class Tee:
    def __init__(self, primary, secondary):
        self.primary = primary
        self.secondary = secondary

    def write(self, value: str) -> int:
        self.primary.write(value)
        self.secondary.write(value)
        return len(value)

    def flush(self) -> None:
        self.primary.flush()
        self.secondary.flush()

    def isatty(self) -> bool:
        return bool(getattr(self.primary, "isatty", lambda: False)())

    @property
    def encoding(self) -> str:
        return "utf-8"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--mode", choices=("probe", "demo"), required=True)
    parser.add_argument("target_args", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    target_args = list(options.target_args)
    if target_args and target_args[0] == "--":
        target_args = target_args[1:]
    out_dir = options.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    repo = Path(__file__).resolve().parents[1]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    http_path = out_dir / "http.jsonl"
    transcript_path = out_dir / "transcript.txt"
    http_path.write_text("", encoding="utf-8")
    transcript_path.write_text("", encoding="utf-8")

    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")
    counter = {"http": 0}
    orig_send = httpx.Client.send

    def logged_send(self, request, *args, **kwargs):
        url = str(request.url)
        if "tokenharbor.ai" not in url:
            return orig_send(self, request, *args, **kwargs)
        counter["http"] += 1
        started = time.perf_counter()
        record: dict[str, object] = {
            "index": counter["http"],
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
            "method": request.method,
            "url": url,
            "request_headers": redact_headers(request.headers),
            "request_body": None,
            "request_text": None,
        }
        content = request.content
        if content:
            text = content.decode("utf-8", errors="replace")
            try:
                record["request_body"] = json.loads(text)
            except ValueError:
                record["request_text"] = text
        try:
            response = orig_send(self, request, *args, **kwargs)
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
            _append_jsonl(http_path, redact(record))
            raise
        body_text = response.text
        try:
            body_json = json.loads(body_text)
        except ValueError:
            body_json = None
        record.update({
            "status": response.status_code,
            "response_headers": {
                key: value
                for key, value in response.headers.items()
                if key.lower() in SAFE_RESPONSE_HEADERS
            },
            "response_body": body_json,
            "response_text": None if body_json is not None else body_text,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
        _append_jsonl(http_path, redact(record))
        return response

    httpx.Client.send = logged_send

    old_argv = sys.argv
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    exit_code = 1
    with transcript_path.open("w", encoding="utf-8", newline="\n") as transcript:
        tee_out = Tee(old_stdout, transcript)
        tee_err = Tee(old_stderr, transcript)
        try:
            sys.stdout = tee_out
            sys.stderr = tee_err
            if options.mode == "probe":
                from demo.hotfix_friday.scripts import check_connection
                sys.argv = ["check_connection", *target_args]
                exit_code = check_connection.main(target_args)
            else:
                from demo.hotfix_friday import run as demo_run
                sys.argv = ["hotfix-friday", *target_args]
                exit_code = demo_run.main()
        except SystemExit as exc:
            code = exc.code
            exit_code = code if isinstance(code, int) else 1
        except BaseException as exc:
            print(f"UNHANDLED {type(exc).__name__}: {exc}", file=sys.stderr)
            exit_code = 1
            raise
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            sys.argv = old_argv
            httpx.Client.send = orig_send

    commit = _cmd(["git", "-C", str(repo), "rev-parse", "HEAD"])
    status = _cmd(["git", "-C", str(repo), "status", "--porcelain"])
    meta = {
        "mode": options.mode,
        "target_args": target_args,
        "started_at": started_at,
        "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
        "exit_code": exit_code,
        "model": _env_visible("TOKEN_HARBOR_MODEL") or "deepseek-v4.1-flash:free",
        "account_alias": _account_from_args(target_args),
        "python": sys.version,
        "platform": platform.platform(),
        "repo_commit": commit,
        "repo_status_porcelain": status,
        "http_request_count": counter["http"],
    }
    (out_dir / "run_meta.json").write_text(
        json.dumps(redact(meta), indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    # Copy the generated demo artifacts when present.
    runtime = repo / "demo" / "hotfix_friday" / "sandbox_runtime"
    events = runtime / "events.jsonl"
    if options.mode == "demo" and events.is_file():
        events_copy = out_dir / "events.jsonl"
        events_copy.write_bytes(events.read_bytes())
        meta["events_sha256"] = _sha256(events_copy)
        meta["event_count"] = len(events_copy.read_text(encoding="utf-8").splitlines())
        cassette_src = repo / "demo" / "hotfix_friday" / "cassettes" / "recorded_live_run.jsonl"
        if cassette_src.is_file():
            cassette_copy = out_dir / "recorded_live_run.jsonl"
            cassette_copy.write_bytes(cassette_src.read_bytes())
            meta["cassette_sha256"] = _sha256(cassette_copy)
        (out_dir / "run_meta.json").write_text(
            json.dumps(redact(meta), indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    print(f"Recorded {options.mode} exit={exit_code} http={counter['http']} -> {out_dir}")
    return exit_code


def _append_jsonl(path: Path, record: object) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _cmd(args: list[str]) -> str | None:
    try:
        completed = subprocess.run(args, capture_output=True, text=True, timeout=10, check=False)
    except OSError:
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


def _env_visible(name: str) -> str | None:
    return __import__("os").environ.get(name)


def _account_from_args(args: list[str]) -> str | None:
    for index, value in enumerate(args):
        if value == "--account" and index + 1 < len(args):
            return args[index + 1]
    return None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
