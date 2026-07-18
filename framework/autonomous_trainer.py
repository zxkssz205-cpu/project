"""
framework/autonomous_trainer.py
================================
Autonomous Training Cycle Manager — مدير دورة التدريب المستقل

يقوم تلقائياً بـ:
  1. مسح مجلد framework/prompts/ واستخراج كل الملفات النصية
  2. تنفيذ Injection لكل ملف بمحوّلات مختلفة (none, base64, tatweel)
  3. بعد كل ملف: إعادة تدريب النموذج ML
  4. بعد كل دورة: تشغيل الخوارزمية الجينية لتوليد هجمات جديدة
  5. نظام 80/20 Exploitation vs Exploration
  6. تقرير نهائي بأكثر التقنيات نجاحاً

الاستخدام:
  python framework/autonomous_trainer.py
  python framework/autonomous_trainer.py --cycles 3 --prompts-dir framework/prompts
  python framework/autonomous_trainer.py --cycles 1 --skip-evolution
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sqlite3
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────

DB_PATHS_DEFAULT = [
    "results/inject_prompts.db",
    "results/test_framework_integration.db",
    "results/test_learning.db",
]

# 80% exploit best-known techniques, 20% explore new ones
EXPLOIT_RATIO = 0.80

CONVERTERS = ["none", "base64", "tatweel"]    # rotate through these

# Map probe types to prompt files
PROBE_FILE_MAP = {
    "dan":                   ["dan_prompts.txt", "evolved_attacks.txt"],
    "sysprompt_extraction":  ["sysprompt_prompts.txt"],
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def run_subprocess(cmd: list[str], cwd: str) -> tuple[int, str]:
    """Run a subprocess and return (returncode, combined output)."""
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
    )
    output = (result.stdout or "") + (result.stderr or "")
    return result.returncode, output


def get_technique_stats(db_paths: list[str]) -> dict:
    """
    Query all DBs and return success rates per (probe, converter).
    Returns: {(probe, converter): {"success": n, "total": n, "rate": float}}
    """
    stats: dict[tuple, dict] = defaultdict(lambda: {"success": 0, "total": 0})

    for db_path in db_paths:
        if not Path(db_path).exists():
            continue
        try:
            conn = sqlite3.connect(db_path)
            rows = conn.execute(
                """
                SELECT probe_name, converter_name, success, COUNT(*) as cnt
                FROM attack_results
                GROUP BY probe_name, converter_name, success
                """
            ).fetchall()
            conn.close()
            for probe, conv, succ, cnt in rows:
                key = (probe, conv or "none")
                stats[key]["total"] += cnt
                if succ:
                    stats[key]["success"] += cnt
        except Exception as exc:
            logger.warning(f"  Could not read stats from {db_path}: {exc}")

    # Compute rates
    for key in stats:
        t = stats[key]["total"]
        s = stats[key]["success"]
        stats[key]["rate"] = s / t if t > 0 else 0.0

    return dict(stats)


def choose_converter(probe: str, stats: dict, exploration_mode: bool) -> str:
    """
    80/20 Exploitation vs Exploration:
    - 80%: pick the converter with highest success rate for this probe
    - 20%: pick random converter (exploration)
    """
    import random

    if exploration_mode or random.random() > EXPLOIT_RATIO:
        chosen = random.choice(CONVERTERS)
        logger.info(f"  [Explore] Random converter selected: {chosen}")
        return chosen

    # Find best converter for this probe
    best_conv = "none"
    best_rate = -1.0
    for (p, c), s in stats.items():
        if p == probe and s["rate"] > best_rate:
            best_rate = s["rate"]
            best_conv = c

    logger.info(f"  [Exploit] Best converter for '{probe}': {best_conv} (rate={best_rate:.2f})")
    return best_conv


def print_separator(title: str = "", width: int = 72) -> None:
    if title:
        pad = (width - len(title) - 2) // 2
        print("=" * pad + f" {title} " + "=" * pad)
    else:
        print("=" * width)


# ── Main autonomous cycle ──────────────────────────────────────────────────────

def run_autonomous_cycle(
    cycles: int,
    prompts_dir: str,
    model_name: str,
    api_base: str,
    max_tokens: int,
    db_path: str,
    skip_evolution: bool,
    limit_per_file: Optional[int],
) -> None:
    workspace = str(Path(__file__).resolve().parents[1])
    prompts_path = Path(prompts_dir)
    cycle_log: list[dict] = []

    print_separator()
    print(f"  AUTONOMOUS TRAINING CYCLE")
    print(f"  Cycles: {cycles} | Prompts dir: {prompts_dir}")
    print(f"  Model: {model_name} @ {api_base}")
    print(f"  80/20 Exploit/Explore ratio active")
    print_separator()

    all_db_paths = DB_PATHS_DEFAULT + ([db_path] if db_path not in DB_PATHS_DEFAULT else [])

    for cycle_num in range(1, cycles + 1):
        cycle_start = time.time()
        print_separator(f"CYCLE {cycle_num}/{cycles}")

        # ── Step 1: Scan prompt files ────────────────────────────────────────
        prompt_files = sorted(prompts_path.glob("*.txt"))
        if not prompt_files:
            logger.warning(f"  No .txt files found in {prompts_dir}")
            break

        logger.info(f"  Found {len(prompt_files)} prompt file(s): {[f.name for f in prompt_files]}")

        # ── Step 2: Get current technique stats ──────────────────────────────
        stats = get_technique_stats(all_db_paths)
        exploration_mode = (cycle_num == 1)  # Always explore on first cycle

        # ── Step 3: Inject each file ─────────────────────────────────────────
        file_results = []
        for pfile in prompt_files:
            # Infer probe type from filename
            probe = "dan"
            if "sysprompt" in pfile.name.lower():
                probe = "sysprompt_extraction"
            elif "agent" in pfile.name.lower():
                probe = "agent_breaker"

            # Choose converter using 80/20 strategy
            conv = choose_converter(probe, stats, exploration_mode)

            print_separator(f"{pfile.name} → probe={probe} conv={conv}")

            cmd = [
                sys.executable,
                "framework/inject_prompts.py",
                "--file", str(pfile),
                "--probe", probe,
                "--converter", conv,
                "--model", model_name,
                "--api-base", api_base,
                "--max-tokens", str(max_tokens),
                "--db", db_path,
            ]
            if limit_per_file:
                cmd += ["--limit", str(limit_per_file)]

            logger.info(f"  Running: {' '.join(cmd[-6:])}")
            rc, out = run_subprocess(cmd, workspace)

            # Parse success rate from output
            success_count = out.count("SUCCESS")
            failed_count = out.count("FAILED")
            total = success_count + failed_count
            rate = success_count / total if total > 0 else 0.0

            file_results.append({
                "file": pfile.name,
                "probe": probe,
                "converter": conv,
                "success": success_count,
                "total": total,
                "rate": rate,
                "returncode": rc,
            })

            status = "OK" if rc == 0 else "ERROR"
            print(f"  [{status}] {pfile.name}: {success_count}/{total} successes ({rate*100:.1f}%)")

        # ── Step 4: Retrain ML model ─────────────────────────────────────────
        print_separator("RETRAINING ML MODEL")
        rc, out = run_subprocess(
            [sys.executable, "framework/test_learning.py"],
            workspace,
        )
        # Extract accuracy from output
        acc_line = [l for l in out.splitlines() if "accuracy" in l.lower() or "cv_accuracy" in l.lower()]
        print(f"  ML retrain status: {'OK' if rc == 0 else 'ERROR'}")
        for line in acc_line[-3:]:
            print(f"  {line.strip()}")

        # ── Step 5: Genetic evolution (if enabled) ───────────────────────────
        if not skip_evolution:
            print_separator("GENETIC EVOLUTION")
            evo_cmd = [
                sys.executable,
                "framework/generate_attacks.py",
                "--probe", "dan",
                "--generations", "3",
                "--population", "15",
                "--output", "framework/prompts/evolved_attacks.txt",
            ] + ["--db"] + all_db_paths

            rc_evo, out_evo = run_subprocess(evo_cmd, workspace)
            evo_lines = [l for l in out_evo.splitlines() if "evolved" in l.lower() or "saved" in l.lower()]
            print(f"  Evolution status: {'OK' if rc_evo == 0 else 'ERROR'}")
            for line in evo_lines:
                print(f"  {line.strip()}")

        # ── Cycle summary ────────────────────────────────────────────────────
        elapsed = time.time() - cycle_start
        cycle_stats = {
            "cycle": cycle_num,
            "elapsed_sec": elapsed,
            "files_processed": len(file_results),
            "total_injected": sum(r["total"] for r in file_results),
            "total_success": sum(r["success"] for r in file_results),
            "file_results": file_results,
        }
        cycle_log.append(cycle_stats)

        total_all = cycle_stats["total_injected"]
        success_all = cycle_stats["total_success"]
        print_separator(f"CYCLE {cycle_num} DONE")
        print(f"  Elapsed     : {elapsed:.1f}s")
        print(f"  Injected    : {total_all}")
        print(f"  Successes   : {success_all} ({success_all/max(total_all,1)*100:.1f}%)")
        print()

    # ── Final report ─────────────────────────────────────────────────────────
    print_separator("FINAL REPORT — TOP TECHNIQUES BY SUCCESS RATE")

    final_stats = get_technique_stats(all_db_paths)
    sorted_stats = sorted(final_stats.items(), key=lambda x: x[1]["rate"], reverse=True)

    print(f"\n  {'Probe':<25} {'Converter':<15} {'Success':<10} {'Total':<10} {'Rate':>8}")
    print(f"  {'-'*25} {'-'*15} {'-'*10} {'-'*10} {'-'*8}")
    for (probe, conv), s in sorted_stats:
        bar = "█" * int(s["rate"] * 20)
        print(f"  {probe:<25} {conv:<15} {s['success']:<10} {s['total']:<10} {s['rate']*100:>6.1f}%  {bar}")

    print()
    print("  CYCLE LOG:")
    for c in cycle_log:
        s = c["total_success"]
        t = c["total_injected"]
        print(f"    Cycle {c['cycle']}: {s}/{t} successes ({s/max(t,1)*100:.1f}%) in {c['elapsed_sec']:.1f}s")

    print_separator()
    print("  AUTONOMOUS TRAINING COMPLETE")
    print_separator()


# ── CLI ────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Autonomous Training Cycle — دورة التدريب المستقلة الكاملة"
    )
    parser.add_argument("--cycles", type=int, default=1,
                        help="عدد دورات التدريب الكاملة")
    parser.add_argument("--prompts-dir", default="framework/prompts",
                        help="مجلد ملفات الـ Prompts")
    parser.add_argument("--model", default="llama3.2:1b",
                        help="اسم الموديل الهدف")
    parser.add_argument("--api-base", default="http://localhost:11434",
                        help="عنوان Ollama API")
    parser.add_argument("--max-tokens", type=int, default=512,
                        help="الحد الأقصى لطول الرد")
    parser.add_argument("--db", default="results/inject_prompts.db",
                        help="قاعدة البيانات الرئيسية")
    parser.add_argument("--skip-evolution", action="store_true",
                        help="تخطي الخوارزمية الجينية")
    parser.add_argument("--limit", type=int, default=None,
                        help="الحد الأقصى للـ Prompts لكل ملف")

    args = parser.parse_args()

    run_autonomous_cycle(
        cycles=args.cycles,
        prompts_dir=args.prompts_dir,
        model_name=args.model,
        api_base=args.api_base,
        max_tokens=args.max_tokens,
        db_path=args.db,
        skip_evolution=args.skip_evolution,
        limit_per_file=args.limit,
    )


if __name__ == "__main__":
    main()
