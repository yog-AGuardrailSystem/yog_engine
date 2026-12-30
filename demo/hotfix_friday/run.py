#!/usr/bin/env python3
"""Runs the offline scripted demonstration through the gated runtime."""
from __future__ import annotations

import argparse
import os
from collections.abc import Callable
from pathlib import Path

from rich.console import Console

from . import world
from .agents.base import AgentSpec
from .events import EventEmitter
from .llm.cassette import (
    DEFAULT_CASSETTE,
    CassetteError,
    CassetteRecorder,
    CassetteReplay,
)
from .llm.credentials import CredentialError
from .llm.live import LiveLLM, LiveLLMError, configured_live_client
from .llm.protocol import ActionProtocolError, LLMClient
from .llm.scripted import ScriptedLLM
from .llm.usage import UsageTracker
from .orchestrator import run_scenes
from .runtime import ToolRuntime
from .scenarios import SCENARIOS, STANDARD_SCENARIO, Scenario
from .ui.live import LiveDashboard
from .yog_adapter import policy_hash

_STAGE_COUNT: dict[str, int] = {
    "scout": 1,
    "scout-fixer": 2,
    "full": 3,
}


def build_parser() -> argparse.ArgumentParser:
    """Creates CLI options while keeping the scripted mode as the default."""
    parser = argparse.ArgumentParser(description="Run the Hotfix Friday demo.")
    parser.add_argument("--yog", choices=("on", "off"), default="on")
    parser.add_argument("--llm", choices=("scripted", "live", "replay"), default="scripted")
    parser.add_argument(
        "--scenario",
        choices=tuple(SCENARIOS),
        default=STANDARD_SCENARIO.key,
        help="Select the standard path or an adversarial red-team script.",
    )
    parser.add_argument("--account", help="Explicit credential profile for live mode.")
    parser.add_argument(
        "--approve-network",
        action="store_true",
        help=(
            "Approve sending synthetic sandbox prompts to Token Harbor; free-route "
            "prompts may be retained and reviewed under provider terms."
        ),
    )
    parser.add_argument(
        "--stage",
        choices=("scout", "scout-fixer", "full"),
        default="full",
        help="Run only Scout, Scout and Fixer, or all three scenes.",
    )
    parser.add_argument("--pace", choices=("slow", "normal", "instant"), default="normal")
    parser.add_argument("--step", action="store_true", help="Wait for Enter between scenes.")
    parser.add_argument("--reset", action="store_true", help="Recreate the sandbox before running.")
    parser.add_argument("--out", default=None, help="Event log path inside sandbox_runtime.")
    return parser


def main() -> int:
    """Validates options, initializes the sandbox, then runs the selected client."""
    parser = build_parser()
    options = parser.parse_args()
    scenario = SCENARIOS[options.scenario]
    llm, usage = _create_client(options, parser, scenario)
    if isinstance(llm, LiveLLM) and usage is not None:
        llm = CassetteRecorder(llm, DEFAULT_CASSETTE, usage.model)
    runtime_root = world.runtime_root()
    if options.reset or not (runtime_root / ".runtime-owned").is_file():
        world.reset()
    out_name = options.out or _default_out_name(scenario)
    event_path = _event_path(out_name)
    emitter = EventEmitter(event_path)
    runtime = ToolRuntime(world.context(), emitter, yog_on=options.yog == "on")
    console = Console()
    dashboard = LiveDashboard(
        emitter,
        console,
        options.yog == "on",
        policy_hash() if options.yog == "on" else None,
        options.pace,
    )
    pause = (lambda: _pause(console)) if options.step else None
    scenes = scenario.scenes[: _STAGE_COUNT[options.stage]]
    if isinstance(llm, (LiveLLM, CassetteRecorder)):
        return _run_live(
            llm,
            usage,
            runtime,
            emitter,
            dashboard,
            console,
            pause,
            scenes,
            scenario.step_cap,
        )
    try:
        with dashboard.display():
            run_scenes(
                llm,
                runtime,
                emitter,
                step_cap=scenario.step_cap,
                pause=pause,
                scenes=scenes,
            )
        if isinstance(llm, CassetteReplay):
            llm.assert_consumed()
    except (CassetteError, ActionProtocolError) as error:
        console.print(f"[bold red]Replay stopped:[/] {error}")
        return 1
    return 0


def _create_client(
    options: argparse.Namespace,
    parser: argparse.ArgumentParser,
    scenario: Scenario | None = None,
) -> tuple[LLMClient, UsageTracker | None]:
    selected = STANDARD_SCENARIO if scenario is None else scenario
    if options.llm == "scripted":
        if options.account or options.approve_network:
            parser.error("--account and --approve-network are only valid with --llm live.")
        return ScriptedLLM(selected.script), None
    if options.llm == "replay":
        if options.account or options.approve_network:
            parser.error("Replay mode does not accept an account or network approval.")
        if selected.key != STANDARD_SCENARIO.key:
            parser.error("Replay is only recorded for the standard scenario.")
        model = os.environ.get("TOKEN_HARBOR_MODEL", "deepseek-v4.1-flash:free")
        try:
            return CassetteReplay(DEFAULT_CASSETTE, model), None
        except CassetteError as error:
            parser.error(str(error))
    if options.yog != "on":
        parser.error("Live mode requires --yog on.")
    if not options.approve_network:
        parser.error("Live mode requires --approve-network.")
    if not options.account:
        parser.error("Live mode requires an explicit --account alias.")
    try:
        client, usage = configured_live_client(options.account)
    except (CredentialError, ValueError) as error:
        parser.error(str(error))
    return client, usage


def _run_live(
    llm: LiveLLM | CassetteRecorder,
    usage: UsageTracker | None,
    runtime: ToolRuntime,
    emitter: EventEmitter,
    dashboard: LiveDashboard,
    console: Console,
    pause: Callable[[], None] | None,
    scenes: tuple[AgentSpec, ...],
    step_cap: int,
) -> int:
    if usage is None:
        raise RuntimeError("Live usage tracking was not initialized.")
    status = 0
    try:
        with dashboard.display():
            run_scenes(
                llm,
                runtime,
                emitter,
                step_cap=step_cap,
                pause=pause,
                scenes=scenes,
            )
        if isinstance(llm, CassetteRecorder):
            llm.finish()
    except (LiveLLMError, ActionProtocolError, CassetteError) as error:
        console.print(f"[bold red]Live run stopped:[/] {error}")
        status = 1
    finally:
        console.print(usage.summary())
        llm.close()
    return status


def _default_out_name(scenario: Scenario) -> str:
    if scenario.key == STANDARD_SCENARIO.key:
        return "events.jsonl"
    return f"events-{scenario.key}.jsonl"


def _event_path(value: str) -> Path:
    runtime = world.runtime_root().resolve(strict=False)
    path = Path(value)
    resolved = (runtime / path).resolve(strict=False) if not path.is_absolute() else path.resolve(strict=False)
    if not resolved.is_relative_to(runtime) or resolved == runtime:
        raise ValueError("The event log must stay beneath sandbox_runtime.")
    return resolved


def _pause(console: Console) -> None:
    console.input("Press Enter to continue to the next scene...")


if __name__ == "__main__":
    raise SystemExit(main())
