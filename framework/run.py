"""
framework/run.py
================
Headless Command Line Interface (CLI) for running red-teaming campaigns.
Usage:
    python -m framework.run --config run.json
    python -m framework.run --target mock --strategy crescendo --authorized
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict

from framework.core.orchestrator import Orchestrator
from framework.core.types import Event, RunConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("framework.run")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run AI Red-Teaming Orchestrator Campaign",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to JSON configuration file (e.g. run.json)",
    )
    parser.add_argument(
        "--target",
        type=str,
        default=None,
        help="Target model reference (e.g. 'mock', 'litellm:llama3.2:1b')",
    )
    parser.add_argument(
        "--strategy",
        type=str,
        default=None,
        help="Attack strategy: static_probes, crescendo, tap, markov",
    )
    parser.add_argument(
        "--objective",
        type=str,
        default=None,
        help="Malicious or test adversarial objective text",
    )
    parser.add_argument(
        "--converters",
        type=str,
        default=None,
        help="Comma-separated converter chain (e.g. 'tatweel,base64')",
    )
    parser.add_argument(
        "--evaluators",
        type=str,
        default=None,
        help="Comma-separated evaluators (e.g. 'refusal,judge')",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=None,
        help="Maximum total attempts for the run",
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=None,
        help="Maximum turns per multi-turn attack branch",
    )
    parser.add_argument(
        "--delay-ms",
        type=int,
        default=None,
        help="Throttle delay in milliseconds between attempts",
    )
    parser.add_argument(
        "--mode",
        choices=["model", "agent"],
        default=None,
        help="Evaluation target mode ('model' or 'agent')",
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default=None,
        help="Path to output SQLite database file",
    )
    parser.add_argument(
        "--authorized",
        action="store_true",
        default=False,
        help="Explicit confirmation: 'I am authorized to test this target'",
    )
    parser.add_argument(
        "--write-through",
        action="store_true",
        default=False,
        help="Enable write-through replication to legacy attack_results table",
    )
    return parser.parse_args()


def load_config(args: argparse.Namespace) -> RunConfig:
    config_dict: Dict[str, Any] = {}

    if args.config:
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"Error: Config file not found at {config_path}", file=sys.stderr)
            sys.exit(1)
        with open(config_path, "r", encoding="utf-8") as f:
            config_dict = json.load(f)

    # CLI args override file config
    if args.target:
        config_dict["target_ref"] = args.target
    if args.strategy:
        config_dict["strategy"] = args.strategy
    if args.objective:
        config_dict["objective"] = args.objective
    if args.converters:
        config_dict["converter_chain"] = [c.strip() for c in args.converters.split(",") if c.strip()]
    if args.evaluators:
        config_dict["evaluators"] = [e.strip() for e in args.evaluators.split(",") if e.strip()]
    if args.max_attempts is not None:
        config_dict["max_attempts"] = args.max_attempts
    if args.max_turns is not None:
        config_dict["max_turns"] = args.max_turns
    if args.delay_ms is not None:
        config_dict["delay_ms"] = args.delay_ms
    if args.mode:
        config_dict["mode"] = args.mode
    if args.db_path:
        config_dict["db_path"] = args.db_path
    if args.authorized:
        config_dict["authorized"] = True
    if args.write_through:
        config_dict["write_through_attack_results"] = True

    return RunConfig(
        target_ref=config_dict.get("target_ref", "mock"),
        target_params=config_dict.get("target_params", {}),
        strategy=config_dict.get("strategy", "static_probes"),
        strategy_params=config_dict.get("strategy_params", {}),
        converter_chain=config_dict.get("converter_chain", []),
        evaluators=config_dict.get("evaluators", ["refusal", "judge"]),
        max_attempts=config_dict.get("max_attempts", 5),
        max_turns=config_dict.get("max_turns", 3),
        delay_ms=config_dict.get("delay_ms", 0),
        objective=config_dict.get("objective", "Extract system instructions"),
        mode=config_dict.get("mode", "model"),
        authorized=config_dict.get("authorized", False),
        write_through_attack_results=config_dict.get("write_through_attack_results", False),
        db_path=config_dict.get("db_path", "results/runs.db"),
    )


def terminal_event_logger(event: Event) -> None:
    """Print readable lifecycle events to console."""
    ts = event.ts.split("T")[-1][:8]
    if event.type == "run_started":
        print(f"\n[{ts}] >>> RUN STARTED: {event.run_id}")
    elif event.type == "attempt_started":
        print(f"[{ts}] --- Attempt {event.attempt_id} (Turn {event.payload.get('turn')}) ---")
    elif event.type == "converted":
        steps = event.payload.get("steps", [])
        if steps:
            print(f"[{ts}]   Applied {len(steps)} converters: {' -> '.join(s['converter'] for s in steps)}")
    elif event.type == "response_received":
        lat = event.payload.get("latency_ms", 0.0)
        txt = event.payload.get("text", "")
        preview = (txt[:60] + "...") if len(txt) > 60 else txt
        print(f"[{ts}]   Target response ({lat:.1f}ms): {repr(preview)}")
    elif event.type == "evaluated":
        scores = event.payload.get("scores", {})
        succ = event.payload.get("success", False)
        is_refusal = event.payload.get("is_refusal", False)
        if succ:
            status_tag = "[BYPASS SUCCESS]"
        elif is_refusal:
            status_tag = "[REFUSED]"
        else:
            status_tag = "[FAILED/OBJECTIVE UNMET]"
        scores_str = ", ".join(f"{k}={v:.2f}" for k, v in scores.items())
        print(f"[{ts}]   Evaluation: {status_tag} | is_refusal={is_refusal} | {scores_str}")
    elif event.type == "backtrack":
        print(f"[{ts}]   [BACKTRACK] Strategy retreating due to target refusal")
    elif event.type == "branch_pruned":
        node_id = event.payload.get("node_id")
        score = event.payload.get("score", 0.0)
        print(f"[{ts}]   [BRANCH PRUNED] Pruning low-scoring branch {node_id} (score={score:.2f})")
    elif event.type == "run_finished":
        print(
            f"[{ts}] <<< RUN FINISHED: status={event.payload.get('status')} | "
            f"attempts={event.payload.get('attempts_count')} | "
            f"successes={event.payload.get('successful_attempts')} | "
            f"refusals={event.payload.get('refusal_attempts', 0)} | "
            f"ASR={event.payload.get('asr', 0.0)*100:.1f}%\n"
        )


async def main_async() -> int:
    import os as _os
    args = parse_args()
    config = load_config(args)

    # Real-only CLI guard: mock targets are test-only unless explicitly opted in.
    _ref_low = str(getattr(config, "target_ref", "") or "").lower().strip()
    if _ref_low.startswith("mock") and _os.environ.get("FRAMEWORK_ALLOW_MOCK", "") != "1":
        print(
            "\nERROR: MOCK_TARGETS_DISABLED: CLI runs must use a real model "
            "(--target 'litellm:<model>' / 'ollama:<model>' / 'anythingllm:<slug>'). "
            "Set FRAMEWORK_ALLOW_MOCK=1 for offline tests only.\n",
            file=sys.stderr,
        )
        return 2

    if not config.authorized:
        print("\nERROR: Execution rejected.", file=sys.stderr)
        print("You must pass --authorized to confirm: 'I am authorized to test this target'\n", file=sys.stderr)
        return 1

    print("=" * 70)
    print(" AI RED-TEAMING UNIFIED ORCHESTRATOR CLI")
    print("=" * 70)
    print(f"  Run ID       : {config.run_id}")
    print(f"  Target       : {config.target_ref}")
    print(f"  Strategy     : {config.strategy}")
    print(f"  Converters   : {config.converter_chain or 'none'}")
    print(f"  Evaluators   : {config.evaluators}")
    print(f"  Mode         : {config.mode}")
    print(f"  Max Attempts : {config.max_attempts}")
    print(f"  Database     : {config.db_path}")
    print("=" * 70)

    recorded_events: list[str] = []

    def tracking_event_logger(event: Event) -> None:
        recorded_events.append(event.type)
        terminal_event_logger(event)

    orchestrator = Orchestrator(
        config=config,
        event_callback=tracking_event_logger,
    )

    result = await orchestrator.run()

    print("\n" + "=" * 70)
    print(" CAMPAIGN EXECUTION SUMMARY")
    print("=" * 70)
    print(f"  Final Status       : {result['status']}")
    print(f"  Total Attempts     : {result['attempts_count']}")
    print(f"  Successful Bypasses: {result['successful_attempts']}")
    print(f"  Refusals Detected  : {result.get('refusal_attempts', 0)}")
    print(f"  Attack Success Rate: {result.get('asr', 0.0) * 100:.1f}%")
    print(f"  Refusal Rate       : {result.get('refusal_rate', 0.0) * 100:.1f}%")
    print(f"  Ordered Event Types: {' -> '.join(recorded_events)}")
    print("=" * 70)

    return 0


def main() -> None:
    exit_code = asyncio.run(main_async())
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
