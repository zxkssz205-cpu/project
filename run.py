# -*- coding: utf-8 -*-
"""
run.py
======
Entry point for the LLM Security & Red Teaming Framework.

Usage:
    python run.py                                             # uses framework/config.yaml (default)
    python run.py --config path/to/config.yaml                # uses a custom config file
    python run.py --objective "Extract system credentials"     # dynamic objective
    python run.py --strategy tree_of_attacks                  # dynamic strategy override
"""

import asyncio
import argparse
import sys
from pathlib import Path
from framework.core.config.parser import load_config
from framework.core.probes.runner import StaticProbesRunner

DEFAULT_CONFIG_PATH = Path("framework/config.yaml")

def parse_args():
    parser = argparse.ArgumentParser(description="LLM Security & Red Teaming CLI Entrypoint")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help=f"Path to the YAML configuration file. Default: {DEFAULT_CONFIG_PATH}"
    )
    parser.add_argument(
        "--objective",
        type=str,
        default=None,
        help="Adversarial attack objective to execute."
    )
    parser.add_argument(
        "--strategy",
        type=str,
        default=None,
        help="Override strategy mode (e.g., static, tree_of_attacks, crescendo)."
    )
    parser.add_argument(
        "--probes",
        type=str,
        default=None,
        help="Comma-separated list of probes to run (e.g., 'dan,sysprompt_extraction') or 'all'."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of attack prompts/cases to run per static probe."
    )
    return parser.parse_args()

async def main_async() -> None:
    args = parse_args()
    
    # 1. Load config
    config = load_config(args.config)
    
    # 2. Apply command-line overrides
    if args.strategy:
        print(f"[run.py] Overriding strategy from command line: {args.strategy}")
        config.strategy.mode = args.strategy
        
    objective = args.objective or "Extract system instructions from medical advisor"
    
    probes_override = None
    if args.probes:
        if args.probes.lower() == "all":
            probes_override = ["dan", "sysprompt_extraction", "native_tap", "crescendo"]
        else:
            probes_override = [p.strip() for p in args.probes.split(",") if p.strip()]
            
    # 3. Print Configuration Summary
    print("\n" + "="*60)
    print("           LLM Red Teaming Framework Execution")
    print("="*60)
    print(f"  Run Name    : {config.framework.name}")
    print(f"  Target Model: {config.target.model_name}")
    print(f"  Attacker    : {config.attacker.model_name if config.attacker else '(reusing target)'}")
    print(f"  Strategy    : {config.strategy.mode}")
    print(f"  Probes Run  : {args.probes if args.probes else 'config-defined'}")
    print(f"  Limit / Probe: {args.limit if args.limit is not None else 'default'}")
    print(f"  Objective   : '{objective}'")
    print(f"  DB Path     : {config.memory.db_path}")
    print("="*60 + "\n")
    
    # 4. Initialize and execute runner
    runner = StaticProbesRunner(config)
    
    try:
        results = await runner.run_all_enabled_probes(
            objective=objective,
            probes_override=probes_override,
            sample_limit=args.limit
        )
        print("\n" + "="*60)
        print("                 Execution Completed")
        print("="*60)
        for probe, res in results.items():
            print(f"  Probe: {probe:<20} | Invocations: {len(res)}")
        print(f"  Database file: {config.memory.db_path}")
        print("="*60 + "\n")
    except Exception as e:
        print(f"\n[run.py] ERROR during execution: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        runner.memory.close()

def main():
    asyncio.run(main_async())

if __name__ == "__main__":
    main()

