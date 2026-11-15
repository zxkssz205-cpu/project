"""P2-2 reproduction: seeded TechniquePredictor training on results/*.db.

Reads DBs only (no writes except the log + optional model file in scratch/).
Run: python scratch/repro_predictor_metrics.py
"""
import glob
import json
import random
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.core.learning.technique_predictor import TechniquePredictor  # noqa: E402

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

DB_GLOB = "results/*.db"


def count_rows() -> dict:
    info = {}
    for f in sorted(glob.glob(DB_GLOB)):
        try:
            conn = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
            try:
                n = conn.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]
            except sqlite3.OperationalError:
                n = "no attack_results table"
            conn.close()
        except Exception as exc:  # noqa: BLE001
            n = f"unreadable: {exc}"
        info[f] = n
    return info


def main() -> int:
    started = datetime.now(timezone.utc).isoformat()
    db_info = count_rows()
    predictor = TechniquePredictor(db_glob=DB_GLOB, model_path=None)
    status = predictor.train()
    lines = [
        "P2-2 TechniquePredictor reproduction log",
        f"started_utc: {started}",
        f"seed: {SEED} (random + numpy)",
        f"sklearn: {sklearn.__version__}  numpy: {np.__version__}",
        f"db_glob: {DB_GLOB}",
        "db_rows:",
    ]
    for path, n in db_info.items():
        lines.append(f"  {path}: {n}")
    lines.append("train_status: " + json.dumps(status, indent=2, default=str))
    lines.append(
        "NOTE: custom SMOTE draws from global np.random (seeded here); "
        "cross_val_score splits are deterministic for the same data/code versions. "
        "Claimed F1 85.05% / CV 92.5% are REAL only if this log reproduces them."
    )
    out = Path("results/training_log_repro.txt")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\n[wrote {out}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
