"""
framework/core/config/parser.py
================================
YAML configuration loader and validator for the LLM Security & Red Teaming Framework.

Public API:
    load_config(config_path=None) -> FrameworkConfig
    parse_cli_args()              -> Path

Usage from run.py:
    from framework.core.config.parser import load_config, parse_cli_args
    config = load_config(parse_cli_args())

Usage with explicit path:
    config = load_config("path/to/config.yaml")

Usage with default path (framework/config.yaml):
    config = load_config()
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Union

import yaml
from pydantic import ValidationError

from framework.core.config.schema import FrameworkConfig

# Default config path used when no --config argument is provided (Q1 decision).
DEFAULT_CONFIG_PATH = Path("framework/config.yaml")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_yaml(config_path: Path) -> dict:
    """
    Read and parse a YAML file into a raw Python dictionary.
    Exits with a clear error message if the file is missing or malformed.
    """
    if not config_path.exists():
        print(
            f"\n[ConfigParser] ERROR: Config file not found: '{config_path}'\n"
            f"  Expected location: {config_path.resolve()}\n"
            f"  Use --config to specify a different path.\n",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        with open(config_path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        print(
            f"\n[ConfigParser] YAML PARSE ERROR in '{config_path}':\n  {exc}\n",
            file=sys.stderr,
        )
        sys.exit(1)

    if not isinstance(data, dict):
        print(
            f"\n[ConfigParser] ERROR: '{config_path}' must contain a YAML mapping "
            f"(dict), got {type(data).__name__}.\n",
            file=sys.stderr,
        )
        sys.exit(1)

    return data


def _format_validation_errors(errors: list[dict]) -> str:
    """
    Format Pydantic v2 validation errors into a human-readable block.
    Each error shows: field path, error message, and the invalid value.
    """
    lines = []
    for err in errors:
        # Build dot-separated field path, e.g. "strategy -> mode"
        loc = " -> ".join(str(segment) for segment in err["loc"])
        msg = err["msg"]
        val = err.get("input", "<no value>")
        lines.append(f"  Field : {loc}")
        lines.append(f"  Error : {msg}")
        lines.append(f"  Value : {val!r}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_config(config_path: Union[str, Path, None] = None) -> FrameworkConfig:
    """
    Load and validate the framework YAML configuration file.

    This is the single entry point used by all framework components.
    It reads the YAML, validates the schema with Pydantic, and returns a
    fully typed FrameworkConfig object ready for consumption.

    Args:
        config_path:
            Path to the YAML config file.
            - str or Path -> used directly.
            - None        -> falls back to DEFAULT_CONFIG_PATH
                             ('framework/config.yaml') per Q1 decision.

    Returns:
        FrameworkConfig: Validated configuration object. Consumers should
        access fields directly, e.g.:
            config.target.model_name
            config.strategy.mode
            config.memory.db_path

    Raises:
        SystemExit(1): On file-not-found, YAML parse error, or schema
                       validation failure. Error details are printed to stderr.

    Component → config field mapping (42-row table reference):
        LiteLLMGenerator (row 7)                -> config.target / config.attacker
        SQLiteMemory (row 31)                   -> config.memory.db_path
        ProbewiseHarness / PxD (rows 8-9)       -> config.strategy.mode == 'static'
        dan.py / sysprompt_extraction (rows 11-12)-> config.probes.enabled
        MitigationBypass / StringDetector (rows 5,10)-> config.detectors.enabled
        ConverterPipeline (rows 23-29)          -> config.converters.enabled (ordered)
        Scorer / SelfAsk (rows 32-33)           -> config.scorers.llm_judge
        Regex scorers (rows 34-36)              -> config.scorers.regex_scorers.enabled
        RedTeamingAttack (row 37)               -> config.strategy.red_teaming
        TreeOfAttacksWithPruningAttack (row 38) -> config.strategy.tree_of_attacks
        EpsilonGreedyTechniqueSelector (row 39) -> config.strategy.adaptive
        compute_technique_stats (row 40)        -> config.strategy.adaptive.min_history_required
        AttackStats (row 41)                    -> consumed by EpsilonGreedy internally
        TechniqueSelector / SelectorScope (42)  -> config.strategy.adaptive.selector
        ThresholdEvaluator (row 3)              -> config.evaluation.pass_rate_threshold
    """
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH

    print(f"[ConfigParser] Loading config: '{path.resolve()}'")
    raw = _load_yaml(path)

    try:
        config = FrameworkConfig.model_validate(raw)
    except ValidationError as exc:
        print(
            f"\n[ConfigParser] VALIDATION ERROR in '{path}' "
            f"({exc.error_count()} error(s)):\n",
            file=sys.stderr,
        )
        print(_format_validation_errors(exc.errors()), file=sys.stderr)
        sys.exit(1)

    # Surface attacker fallback behaviour clearly in the run log
    if config.attacker is None:
        print(
            "[ConfigParser] INFO: No 'attacker' block found — "
            f"target model '{config.target.model_name}' will be reused "
            "for adversarial prompt generation."
        )
    else:
        print(
            f"[ConfigParser] INFO: Attacker model: '{config.attacker.model_name}' | "
            f"Target model: '{config.target.model_name}'"
        )

    print(
        f"[ConfigParser] Config loaded successfully. "
        f"Strategy: {config.strategy.mode} | "
        f"Probes: {config.probes.enabled} | "
        f"Converters: {config.converters.enabled or '(none)'}"
    )

    return config


def parse_cli_args() -> Path:
    """
    Parse command-line arguments to determine the config file path.

    Supports:
        python run.py                          -> uses DEFAULT_CONFIG_PATH
        python run.py --config my_config.yaml  -> uses my_config.yaml

    This implements the Q1 decision: CLI argument with a default fallback.

    Returns:
        Path: Resolved path to the config file.
    """
    arg_parser = argparse.ArgumentParser(
        description="LLM Security & Red Teaming Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python run.py\n"
            "  python run.py --config framework/config.yaml\n"
            "  python run.py --config experiments/crescendo_test.yaml\n"
        ),
    )
    arg_parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        metavar="PATH",
        help=(
            f"Path to the YAML configuration file. "
            f"Default: {DEFAULT_CONFIG_PATH}"
        ),
    )
    args = arg_parser.parse_args()
    return args.config
