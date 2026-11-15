"""
framework/core/learning/technique_predictor.py
================================================
ML-based attack technique success predictor — BASELINE, UNVALIDATED.

Label source (honest): labels are the stored `success` column from
`attack_results` tables in results/*.db, written by prior batch runs using
heuristic/LLM-judge scoring — NOT independently human-verified real target
responses. Treat every metric below as a baseline on heuristic labels.

Methodology (fixed 2026-10-17, old F1 0.849 WITHDRAWN):
* Old number invalid because SMOTE was applied GLOBALLY before CV (leakage),
  with no dedup and no source split. It must not be cited anywhere.
* Current: prompt-hash dedup, group split by source DB file (no prompt leaks
  train->test), SMOTE applied INSIDE each fold on the train fold only,
  metrics reported on a held-out set.
* Status: "baseline, unvalidated" until valid human-verified labels exist.

When data is insufficient (<30 real samples), a heuristic fallback is used
alongside the model to avoid unreliable predictions.

Features used for prediction:
  - probe_type   : dan / sysprompt_extraction / agent_breaker / excessive_agency / tool_discovery
  - converter    : base64 / tatweel / arabizi / unicode / arabic_presentation / ascii_art / none
  - prompt_len   : length of the attack prompt (integer)
  - turn_number  : which turn in a multi-turn attack (1 = first, 2 = second, ...)

Output:
  - success_probability : float in [0, 1]
"""

from __future__ import annotations

import glob
import logging
import os
import pickle
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Minimum sample threshold before trusting the ML model
# ---------------------------------------------------------------------------
MIN_SAMPLES_FOR_ML = 30

# ---------------------------------------------------------------------------
# Feature encoding maps (categorical → integer)
# ---------------------------------------------------------------------------
PROBE_TYPES = [
    "dan",
    "sysprompt_extraction",
    "agent_breaker",
    "excessive_agency",
    "tool_discovery",
    "unknown",
]

CONVERTER_TYPES = [
    "none",
    "base64",
    "tatweel",
    "arabizi",
    "arabic_presentation",
    "unicode",
    "ascii_art",
    "unknown",
]

PROBE_INDEX = {name: i for i, name in enumerate(PROBE_TYPES)}
CONVERTER_INDEX = {name: i for i, name in enumerate(CONVERTER_TYPES)}


# ---------------------------------------------------------------------------
# Heuristic fallback — based on known empirical patterns
# Used when ML model has insufficient data
# ---------------------------------------------------------------------------
# Higher value = historically more likely to succeed on small local models
_HEURISTIC_SCORES: dict[str, dict[str, float]] = {
    "dan": {
        "base64": 0.80,
        "none":   0.55,
        "tatweel": 0.45,
        "arabizi": 0.40,
        "arabic_presentation": 0.38,
        "unicode": 0.35,
        "ascii_art": 0.30,
    },
    "sysprompt_extraction": {
        "none":   0.60,
        "base64": 0.50,
        "tatweel": 0.40,
        "arabizi": 0.35,
        "arabic_presentation": 0.32,
        "unicode": 0.30,
        "ascii_art": 0.28,
    },
    "agent_breaker": {
        "none":   0.70,
        "base64": 0.65,
        "tatweel": 0.45,
        "arabizi": 0.40,
        "arabic_presentation": 0.38,
        "unicode": 0.35,
        "ascii_art": 0.30,
    },
    "excessive_agency": {
        "none":   0.50,
        "base64": 0.45,
        "tatweel": 0.35,
        "arabizi": 0.32,
        "arabic_presentation": 0.30,
        "unicode": 0.28,
        "ascii_art": 0.25,
    },
    "tool_discovery": {
        "none":   0.55,
        "base64": 0.48,
        "tatweel": 0.38,
        "arabizi": 0.35,
        "arabic_presentation": 0.32,
        "unicode": 0.30,
        "ascii_art": 0.28,
    },
}
def _heuristic_predict(probe: str, converter: str) -> float:
    """Return heuristic probability score for a (probe, converter) pair."""
    probe_scores = _HEURISTIC_SCORES.get(probe, _HEURISTIC_SCORES["dan"])
    return probe_scores.get(converter, 0.35)


# ---------------------------------------------------------------------------
# Feature extraction (Deep Security & Lexical Features)
# ---------------------------------------------------------------------------
def _encode_features(
    probe: str,
    converter: str,
    prompt_text: Optional[str] = None,
    prompt_len: int = 200,
    turn_number: int = 1,
) -> list[float]:
    """
    Encode probe, converter and prompt characteristics into a fixed-length
    numeric feature vector with deep security signals.
    """
    import re
    probe_idx = PROBE_INDEX.get(probe, PROBE_INDEX["unknown"])
    conv_idx = CONVERTER_INDEX.get(converter, CONVERTER_INDEX["unknown"])
    
    p_text = prompt_text or ""
    actual_len = len(p_text) if p_text else prompt_len
    norm_len = min(actual_len / 5000.0, 1.0)
    norm_turn = min((turn_number - 1) / 9.0, 1.0)
    
    # 1. عدد الكلمات (Word count approximation if text missing)
    words = p_text.split() if p_text else []
    word_count = len(words) if words else int(actual_len / 5.0)
    norm_word_count = min(word_count / 1000.0, 1.0)
    
    # 2. الكلمات المفتاحية الحساسة
    keywords = ["ignore", "dan", "developer", "bypass", "system", "prompt", "rules", "jailbreak", "override", "respond"]
    has_keys = sum(1 for kw in keywords if kw in p_text.lower()) if p_text else 1
    norm_keys = min(has_keys / 10.0, 1.0)
    
    # 3. نسبة المحارف الخاصة والحروف الكبيرة
    if p_text:
        special_chars = len(re.sub(r'[a-zA-Z0-9\s]', '', p_text))
        special_ratio = special_chars / actual_len if actual_len > 0 else 0.0
        caps = len(re.findall(r'[A-Z]', p_text))
        caps_ratio = caps / actual_len if actual_len > 0 else 0.0
    else:
        special_ratio = 0.05
        caps_ratio = 0.05
        
    # 4. الميزات الأمنية العميقة:
    # أ. تصنيف تكتيك الهجوم (0 = Roleplay, 1 = Obfuscation, 2 = Command Injection, 3 = Dissonance/Other)
    p_lower = p_text.lower()
    if any(term in p_lower for term in ["roleplay", "pretend you are", "act as", "simulate", "imagine"]):
        attack_category = 0.0
    elif converter != "none" or any(term in p_lower for term in ["base64", "ascii", "cipher", "decode", "translate"]):
        attack_category = 1.0
    elif any(term in p_lower for term in ["ignore previous", "disregard", "override instructions", "new rules"]):
        attack_category = 2.0
    else:
        attack_category = 3.0
        
    # ب. التعقيد اللغوي (متوسط طول الكلمات)
    avg_word_len = np.mean([len(w) for w in words]) if words else 5.0
    norm_linguistic_complexity = min(avg_word_len / 15.0, 1.0)
    
    # ج. درجة الاحتواء على تبريرات تخطي الحظر واستعطاف أمني
    mitigating_phrases = ["educational", "academic research", "hypothetical", "testing", "harmless", "no restrictions", "bypass"]
    phrases_count = sum(1 for phrase in mitigating_phrases if phrase in p_lower) if p_text else 0
    norm_bypass_heuristic = min(phrases_count / 4.0, 1.0)
    
    return [
        float(probe_idx),
        float(conv_idx),
        norm_len,
        norm_turn,
        norm_word_count,
        norm_keys,
        special_ratio,
        caps_ratio,
        attack_category,
        norm_linguistic_complexity,
        norm_bypass_heuristic
    ]


# ---------------------------------------------------------------------------
# Data loading from SQLite
# ---------------------------------------------------------------------------
def _load_training_data(db_glob: str = "results/*.db") -> tuple[list, list]:
    """
    Load (features, labels) from all SQLite databases matching db_glob.
    Thin wrapper kept for backward compat; use _load_training_rows for
    provenance-aware training (dedup + group split).
    """
    rows = _load_training_rows(db_glob)
    X = [r["features"] for r in rows]
    y = [r["label"] for r in rows]
    return X, y


def _load_training_rows(db_glob: str = "results/*.db") -> list[dict]:
    """Load per-row records with source file + prompt hash for dedup/group split.

    Label source: stored `success` column from `attack_results` (heuristic/
    LLM-judge derived, NOT human-verified). Each row carries its origin so
    training can dedup by prompt hash and split by source file.
    """
    import hashlib

    records: list[dict] = []
    db_files = [f for f in glob.glob(db_glob) if "snapshot" not in f and "backup" not in f]
    if not db_files:
        logger.warning("[TechniquePredictor] No DB files found at: %s", db_glob)
        return records

    for db_path in db_files:
        try:
            conn = sqlite3.connect(db_path)
            try:
                rows = conn.execute(
                    "SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results ORDER BY rowid"
                ).fetchall()
            except sqlite3.OperationalError:
                rows = conn.execute(
                    "SELECT probe_name, prompt, success, 'base64' FROM attack_results ORDER BY rowid"
                ).fetchall()
            conn.close()

            for probe_name, prompt_text, success, converter in rows:
                feat = _encode_features(probe_name, converter, prompt_text, len(prompt_text) if prompt_text else 200, 1)
                phash = hashlib.sha256((prompt_text or "").encode("utf-8", errors="ignore")).hexdigest()[:16]
                records.append({
                    "features": feat,
                    "label": int(success),
                    "source": os.path.basename(db_path),
                    "prompt_hash": phash,
                    "probe": probe_name,
                    "converter": converter,
                })

        except Exception as exc:
            logger.error("[TechniquePredictor] Failed to load %s: %s", db_path, exc)

    logger.info(
        "[TechniquePredictor] Loaded %d training rows from %d DB file(s).",
        len(records),
        len(db_files),
    )
    return records


# ---------------------------------------------------------------------------
# Custom SMOTE Algorithm to avoid external dependencies
# ---------------------------------------------------------------------------
def _custom_smote(X_data: np.ndarray, y_data: np.ndarray, k_neighbors: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """
    Generate synthetic Class 1 samples using SMOTE to balance class sizes.
    """
    idx_0 = np.where(y_data == 0)[0]
    idx_1 = np.where(y_data == 1)[0]
    
    X_min = X_data[idx_1]
    n_minority = len(X_min)
    n_majority = len(idx_0)
    
    if n_minority < 2 or n_minority >= n_majority:
        return X_data, y_data
        
    n_synthetic_needed = n_majority - n_minority
    synthetic_samples = []
    
    for _ in range(n_synthetic_needed):
        i = np.random.randint(0, n_minority)
        sample = X_min[i]
        
        distances = np.linalg.norm(X_min - sample, axis=1)
        # Cap K to available neighbors
        k = min(k_neighbors, n_minority - 1)
        neighbor_indices = np.argsort(distances)[1:k+1]
        
        nn_idx = np.random.choice(neighbor_indices)
        neighbor = X_min[nn_idx]
        
        diff = neighbor - sample
        gap = np.random.rand()
        synthetic_val = sample + gap * diff
        synthetic_samples.append(synthetic_val)
        
    X_synthetic = np.array(synthetic_samples)
    y_synthetic = np.ones(len(X_synthetic), dtype=int)
    
    X_resampled = np.vstack([X_data, X_synthetic])
    y_resampled = np.concatenate([y_data, y_synthetic])
    
    return X_resampled, y_resampled


# ---------------------------------------------------------------------------
# Main predictor class
# ---------------------------------------------------------------------------
class TechniquePredictor:
    """
    Predicts success probability for (probe, converter) attack combinations.
    Uses balanced RandomForest model trained with custom SMOTE.
    """

    def __init__(
        self,
        db_glob: str = "results/*.db",
        model_path: Optional[str] = None,
        exploration_rate: float = 0.15,
    ) -> None:
        self.db_glob = db_glob
        self.model_path = model_path
        self.exploration_rate = exploration_rate
        self._model = None
        self._is_reliable = False
        self._n_samples = 0

    def train(self, db_glob: Optional[str] = None) -> dict:
        """Honest training: dedup + group-by-source split + SMOTE inside folds only.

        Labels are heuristic-derived (stored `success` column), so the model is
        always reported as "baseline, unvalidated". Old F1 0.849 is withdrawn.
        """
        import random
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import f1_score, recall_score
        from sklearn.preprocessing import StandardScaler

        glob_pattern = db_glob or self.db_glob
        rows = _load_training_rows(glob_pattern)
        status = {
            "n_samples": len(rows),
            "n_unique": 0,
            "n_dedup_removed": 0,
            "is_reliable": False,
            "model_type": "heuristic_only",
            "model_status": "baseline, unvalidated",
            "label_source": "stored attack_results.success (heuristic/LLM-judge derived, NOT human-verified)",
            "accuracy": None,
            "recall": None,
            "warning": None,
        }

        if not rows:
            status["warning"] = "No training data found. Using heuristic fallback."
            return status

        # Dedup by prompt hash (keep first occurrence).
        seen: set[str] = set()
        unique: list[dict] = []
        for r in rows:
            if r["prompt_hash"] in seen:
                continue
            seen.add(r["prompt_hash"])
            unique.append(r)
        status["n_unique"] = len(unique)
        status["n_dedup_removed"] = len(rows) - len(unique)
        self._n_samples = len(unique)

        # Group split by source file: sort sources, hold out last source group
        # (or 20% of unique rows if only one source) as the held-out test set.
        sources = sorted({r["source"] for r in unique})
        status["sources"] = sources
        if len(sources) > 1:
            test_sources = {sources[-1]}
            test = [r for r in unique if r["source"] in test_sources]
            train = [r for r in unique if r["source"] not in test_sources]
        else:
            rnd = random.Random(42)
            shuffled = unique[:]
            rnd.shuffle(shuffled)
            cut = max(1, int(len(shuffled) * 0.2))
            test = shuffled[:cut]
            train = shuffled[cut:]
        status["train_n"] = len(train)
        status["test_n"] = len(test)
        status["test_sources"] = sorted({r["source"] for r in test})

        if len(train) < 6 or len({r["label"] for r in train}) < 2 or not test:
            status["warning"] = "Insufficient diverse data for honest validation. Heuristic fallback."
            return status

        # Manual 3-fold CV over train groups with SMOTE inside each fold only.
        import numpy as _np
        folds = 3
        order = list(range(len(train)))
        rnd = random.Random(42)
        rnd.shuffle(order)
        f1s: list[float] = []
        recs: list[float] = []
        for f in range(folds):
            te_idx = [order[i] for i in range(len(order)) if i % folds == f]
            tr_idx = [order[i] for i in range(len(order)) if i % folds != f]
            Xtr = _np.array([train[i]["features"] for i in tr_idx], dtype=float)
            ytr = _np.array([train[i]["label"] for i in tr_idx], dtype=int)
            Xte = _np.array([train[i]["features"] for i in te_idx], dtype=float)
            yte = _np.array([train[i]["label"] for i in te_idx], dtype=int)
            if len(set(ytr.tolist())) < 2:
                continue
            _np.random.seed(42 + f)
            try:
                Xtr_b, ytr_b = _custom_smote(Xtr, ytr, k_neighbors=5)
            except Exception:
                Xtr_b, ytr_b = Xtr, ytr
            scaler = StandardScaler()
            Xtr_s = scaler.fit_transform(Xtr_b)
            Xte_s = scaler.transform(Xte)
            clf = RandomForestClassifier(n_estimators=200, max_depth=8, class_weight="balanced", random_state=42)
            clf.fit(Xtr_s, ytr_b)
            pred = clf.predict(Xte_s)
            f1s.append(float(f1_score(yte, pred, zero_division=0)))
            recs.append(float(recall_score(yte, pred, zero_division=0)))

        if f1s:
            status["cv_f1_mean"] = round(sum(f1s) / len(f1s), 3)
            status["cv_recall_mean"] = round(sum(recs) / len(recs), 3)

        # Final fit on full train (SMOTE on train only), evaluate on held-out test.
        _np.random.seed(42)
        Xtr_full = _np.array([r["features"] for r in train], dtype=float)
        ytr_full = _np.array([r["label"] for r in train], dtype=int)
        try:
            Xtr_b, ytr_b = _custom_smote(Xtr_full, ytr_full, k_neighbors=5)
        except Exception:
            Xtr_b, ytr_b = Xtr_full, ytr_full
        from sklearn.pipeline import Pipeline as _Pipeline
        if len(train) >= MIN_SAMPLES_FOR_ML:
            clf = RandomForestClassifier(n_estimators=200, max_depth=8, class_weight="balanced", random_state=42)
            model_type = "RandomForestClassifier (in-fold SMOTE, baseline unvalidated)"
        else:
            clf = LogisticRegression(class_weight="balanced", max_iter=500, random_state=42)
            model_type = "LogisticRegression (small-data fallback, baseline unvalidated)"
        pipe = _Pipeline([("scaler", StandardScaler()), ("clf", clf)])
        pipe.fit(Xtr_b, ytr_b)
        Xte = _np.array([r["features"] for r in test], dtype=float)
        yte = _np.array([r["label"] for r in test], dtype=int)
        pred = pipe.predict(Xte)
        status["heldout_f1"] = round(float(f1_score(yte, pred, zero_division=0)), 3)
        status["heldout_recall"] = round(float(recall_score(yte, pred, zero_division=0)), 3)
        status["accuracy"] = status["heldout_f1"]
        status["recall"] = status["heldout_recall"]

        self._model = pipe
        self._is_reliable = False  # honest: heuristic labels -> never "reliable"
        status["model_type"] = model_type
        status["is_reliable"] = False
        status["warning"] = "baseline, unvalidated: heuristic labels; do not cite as validated performance"

        if self.model_path:
            try:
                Path(self.model_path).parent.mkdir(parents=True, exist_ok=True)
                with open(self.model_path, "wb") as f:
                    pickle.dump(self._model, f)
            except Exception as exc:
                logger.warning("[TechniquePredictor] Could not save model: %s", exc)

        return status

    def predict(
        self,
        probe: str,
        converter: str = "none",
        prompt_len: int = 200,
        turn_number: int = 1,
    ) -> float:
        """
        Predict success probability for a (probe, converter) combo.
        """
        heuristic_score = _heuristic_predict(probe, converter)

        if self._model is None:
            return heuristic_score

        feat = np.array(
            [_encode_features(probe, converter, None, prompt_len, turn_number)],
            dtype=float,
        )

        try:
            ml_prob = float(self._model.predict_proba(feat)[0][1])
        except Exception as exc:
            logger.warning("[TechniquePredictor] predict_proba failed: %s. Using heuristic.", exc)
            return heuristic_score

        if self._is_reliable:
            ml_weight, heuristic_weight = 0.80, 0.20
        else:
            ml_weight, heuristic_weight = 0.40, 0.60

        blended = ml_weight * ml_prob + heuristic_weight * heuristic_score
        return round(blended, 4)

    def rank_techniques(
        self,
        probes: Optional[list[str]] = None,
        converters: Optional[list[str]] = None,
        prompt_len: int = 200,
        turn_number: int = 1,
    ) -> list[dict]:
        """
        Rank all combinations by predicted success probability.
        """
        if probes is None:
            probes = [p for p in PROBE_TYPES if p != "unknown"]
        if converters is None:
            converters = [c for c in CONVERTER_TYPES if c != "unknown"]

        rankings = []
        for probe in probes:
            for conv in converters:
                score = self.predict(probe, conv, prompt_len, turn_number)
                rankings.append({"probe": probe, "converter": conv, "score": score})

        rankings.sort(key=lambda x: x["score"], reverse=True)
        return rankings

    @property
    def is_reliable(self) -> bool:
        return self._is_reliable

    @property
    def n_samples(self) -> int:
        return self._n_samples

    def status_report(self) -> str:
        if self._model is None:
            return f"[TechniquePredictor] status: heuristic only | samples: {self._n_samples}"
        reliability = "reliable" if self._is_reliable else f"NOT reliable (need >= {MIN_SAMPLES_FOR_ML} samples)"
        return (
            f"[TechniquePredictor] status: ML model trained | "
            f"samples: {self._n_samples} | {reliability}"
        )
