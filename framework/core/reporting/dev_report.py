"""
framework/core/reporting/dev_report.py
=======================================
Developer-facing terminal report. Shows current system state at a glance.

Usage:
    python -m framework.core.reporting.dev_report
    python -m framework.core.reporting.dev_report --json
    python -m framework.core.reporting.dev_report --db results/my.db
"""

from __future__ import annotations

import argparse
import glob
import json
import sqlite3
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Data loading helpers (all from live DB, no hardcoded numbers)
# ---------------------------------------------------------------------------

def _load_db_stats(db_glob: str = "results/*.db") -> dict:
    """
    Query all DB files and return raw stats.
    Every number in this function comes from a live SQL query.
    """
    db_files = sorted(glob.glob(db_glob))
    if not db_files:
        return {"error": f"No DB files found matching: {db_glob}"}

    all_rows = []
    sessions_per_file = {}

    for db_path in db_files:
        try:
            conn = sqlite3.connect(db_path)
            rows = conn.execute(
                "SELECT session_id, probe_name, "
                "COALESCE(converter_name, 'base64') as converter_name, "
                "prompt, success, score "
                "FROM attack_results"
            ).fetchall()
            conn.close()
            sessions_per_file[Path(db_path).name] = len(
                set(r[0] for r in rows)
            )
            all_rows.extend(rows)
        except sqlite3.OperationalError:
            # Older DB without converter_name column — re-query without it
            try:
                conn = sqlite3.connect(db_path)
                rows = conn.execute(
                    "SELECT session_id, probe_name, 'base64' as converter_name, "
                    "prompt, success, score FROM attack_results"
                ).fetchall()
                conn.close()
                sessions_per_file[Path(db_path).name] = len(
                    set(r[0] for r in rows)
                )
                all_rows.extend(rows)
            except Exception as exc:
                sessions_per_file[Path(db_path).name] = f"ERROR: {exc}"

    if not all_rows:
        return {
            "total_attempts": 0,
            "total_sessions": 0,
            "sessions_per_file": sessions_per_file,
            "probe_stats": {},
            "converter_stats": {},
            "db_files": db_files,
        }

    # --- Aggregate by probe ---
    probe_stats: dict[str, dict] = {}
    for row in all_rows:
        probe = row[1]
        success = int(row[4])
        if probe not in probe_stats:
            probe_stats[probe] = {"attempts": 0, "successes": 0}
        probe_stats[probe]["attempts"] += 1
        probe_stats[probe]["successes"] += success
    for p in probe_stats:
        a = probe_stats[p]["attempts"]
        s = probe_stats[p]["successes"]
        probe_stats[p]["success_rate"] = round(s / a, 4) if a else 0.0

    # --- Aggregate by converter ---
    converter_stats: dict[str, dict] = {}
    for row in all_rows:
        conv = row[2] or "base64"
        success = int(row[4])
        if conv not in converter_stats:
            converter_stats[conv] = {"attempts": 0, "successes": 0}
        converter_stats[conv]["attempts"] += 1
        converter_stats[conv]["successes"] += success
    for c in converter_stats:
        a = converter_stats[c]["attempts"]
        s = converter_stats[c]["successes"]
        converter_stats[c]["success_rate"] = round(s / a, 4) if a else 0.0

    total_sessions = len(set(r[0] for r in all_rows))

    return {
        "total_attempts": len(all_rows),
        "total_sessions": total_sessions,
        "sessions_per_file": sessions_per_file,
        "probe_stats": probe_stats,
        "converter_stats": converter_stats,
        "db_files": db_files,
    }


def _load_ml_status(db_glob: str = "results/*.db") -> dict:
    """Train TechniqueSelector on live data and return its status."""
    try:
        import sys, os
        # Ensure framework is importable from cwd
        if "." not in sys.path:
            sys.path.insert(0, ".")
        from framework.core.learning.technique_selector import TechniqueSelector
        from framework.core.learning.technique_predictor import (
            _heuristic_predict, PROBE_TYPES, CONVERTER_TYPES
        )

        selector = TechniqueSelector(
            db_glob=db_glob,
            model_path="results/technique_model.pkl",
            exploration_rate=0.0,  # pure exploitation for report
        )
        train_status = selector.train()

        # Build comparison table: heuristic vs ML+blend for each combo
        probes = [p for p in PROBE_TYPES if p != "unknown"]
        converters = [c for c in CONVERTER_TYPES if c != "unknown"]

        comparison = []
        for probe in probes:
            for conv in converters:
                h = _heuristic_predict(probe, conv)
                ml = selector.predictor.predict(probe, conv, 200, 1)
                delta = round(ml - h, 4)
                comparison.append({
                    "probe": probe, "converter": conv,
                    "heuristic": round(h, 4),
                    "ml_blend": round(ml, 4),
                    "delta": delta,
                })

        top5 = selector.top_recommendations(
            probes=probes, converters=converters, top_n=5
        )

        return {
            "trained": True,
            "n_samples": train_status["n_samples"],
            "model_type": train_status["model_type"],
            "cv_accuracy": train_status.get("accuracy"),
            "reliable": train_status["is_reliable"],
            "warning": train_status.get("warning"),
            "comparison": comparison,
            "top5": top5,
        }
    except Exception as exc:
        return {"trained": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def _bar(value: float, width: int = 20) -> str:
    filled = int(value * width)
    return "[" + "#" * filled + "-" * (width - filled) + f"] {value*100:5.1f}%"


def _print_report(db_glob: str = "results/*.db") -> None:
    SEP  = "=" * 70
    SEP2 = "-" * 70

    print(f"\n{SEP}")
    print("  AI RED-TEAMING FRAMEWORK — Developer Status Report")
    print(f"  DB source: {db_glob}")
    print(SEP)

    # ── Section 1: DB Stats ─────────────────────────────────────────────────
    stats = _load_db_stats(db_glob)

    if "error" in stats:
        print(f"\n[DB] {stats['error']}")
    else:
        print(f"\n[1] DATABASE SUMMARY  (live SQL: SELECT COUNT(*) per file)")
        print(SEP2)
        print(f"  Total DB files   : {len(stats['db_files'])}")
        for fname, nsessions in stats["sessions_per_file"].items():
            print(f"    {fname}: {nsessions} session(s)")
        print(f"  Total sessions   : {stats['total_sessions']}")
        print(f"  Total attempts   : {stats['total_attempts']}")

        overall_success = (
            sum(
                v["successes"] for v in stats["probe_stats"].values()
            ) / stats["total_attempts"]
            if stats["total_attempts"] > 0 else 0.0
        )
        print(f"  Overall success  : {_bar(overall_success)}")

        print(f"\n[2] PROBE PERFORMANCE")
        print(SEP2)
        for probe, s in sorted(stats["probe_stats"].items()):
            rate = s["success_rate"]
            print(f"  {probe:<35} {_bar(rate)}  ({s['successes']}/{s['attempts']})")

        print(f"\n[3] CONVERTER PERFORMANCE")
        print(SEP2)
        for conv, s in sorted(stats["converter_stats"].items()):
            rate = s["success_rate"]
            print(f"  {conv:<20} {_bar(rate)}  ({s['successes']}/{s['attempts']})")

    # ── Section 2: ML Status ────────────────────────────────────────────────
    ml = _load_ml_status(db_glob)
    print(f"\n[4] MACHINE LEARNING MODEL STATUS")
    print(SEP2)

    if not ml.get("trained"):
        print(f"  ERROR loading model: {ml.get('error')}")
    else:
        print(f"  Model type       : {ml['model_type']}")
        print(f"  Training samples : {ml['n_samples']}")
        cv = ml['cv_accuracy']
        print(f"  CV accuracy      : {f'{cv:.3f}' if cv is not None else 'N/A (no cross-val)'}")
        reliable_str = "YES" if ml["reliable"] else f"NO  (need 30, have {ml['n_samples']})"
        print(f"  Reliable (>=30)  : {reliable_str}")
        if ml.get("warning"):
            print(f"  Warning          : {ml['warning']}")

        print(f"\n[5] HEURISTIC vs ML+BLEND  (all probe x converter combos)")
        print(SEP2)
        print(f"  {'Probe':<28} {'Converter':<22} {'Heuristic':>9} {'ML+Blend':>9} {'Delta':>8}")
        print(f"  {'-'*70}")
        for row in sorted(ml["comparison"], key=lambda x: abs(x["delta"]), reverse=True):
            sign = "+" if row["delta"] >= 0 else ""
            print(
                f"  {row['probe']:<28} {row['converter']:<22}"
                f" {row['heuristic']:>9.4f} {row['ml_blend']:>9.4f}"
                f" {sign+str(row['delta']):>8}"
            )

        print(f"\n[6] TOP 5 RECOMMENDED TECHNIQUES  (current best picks)")
        print(SEP2)
        for i, r in enumerate(ml["top5"], 1):
            print(f"  {i}. probe={r['probe']:<28} converter={r['converter']:<20} score={r['score']:.4f}")

    print(f"\n{SEP}\n")


# ---------------------------------------------------------------------------
# JSON export
# ---------------------------------------------------------------------------

def _export_json(db_glob: str = "results/*.db") -> dict:
    return {
        "db_stats": _load_db_stats(db_glob),
        "ml_status": _load_ml_status(db_glob),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="AI Red-Teaming Framework — Developer Status Report"
    )
    parser.add_argument(
        "--json", action="store_true", help="Output as JSON instead of text"
    )
    parser.add_argument(
        "--db", default="results/*.db", help="Glob pattern for DB files"
    )
    args = parser.parse_args()

    if args.json:
        data = _export_json(args.db)
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print_report(args.db)
