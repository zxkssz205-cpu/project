"""
framework/core/learning/technique_selector.py
==============================================
Selects the best (probe, converter) attack combination using TechniquePredictor.

Strategy:
  - With probability `exploration_rate`: pick a random combination (exploration).
  - Otherwise: pick the highest-scoring combination from TechniquePredictor (exploitation).

This replaces the pure epsilon-greedy random selection from PyRIT's
extracted-components/from-pyrit/.../epsilon_greedy.py while keeping the same
exploration/exploitation trade-off philosophy.

The original epsilon_greedy.py is kept as a fallback and is imported below
as EpsilonGreedyFallback — it activates automatically if TechniquePredictor
fails or has no model trained.
"""

from __future__ import annotations

import logging
import random
from typing import Optional

from framework.core.learning.technique_predictor import (
    CONVERTER_TYPES,
    PROBE_TYPES,
    TechniquePredictor,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Epsilon-Greedy Fallback (pure random, no ML)
# Mirrors the logic from extracted-components/from-pyrit/.../epsilon_greedy.py
# ---------------------------------------------------------------------------
class EpsilonGreedyFallback:
    """
    Simple epsilon-greedy selector without ML.
    Keeps a running success-rate estimate per (probe, converter) arm
    and selects greedily with epsilon-probability random exploration.
    """

    def __init__(self, exploration_rate: float = 0.20) -> None:
        self.exploration_rate = exploration_rate
        self._counts: dict[str, int] = {}
        self._wins: dict[str, int] = {}

    def _key(self, probe: str, converter: str) -> str:
        return f"{probe}|{converter}"

    def select(
        self,
        probes: list[str],
        converters: list[str],
    ) -> tuple[str, str]:
        """Pick a (probe, converter) pair using epsilon-greedy."""
        if random.random() < self.exploration_rate:
            return random.choice(probes), random.choice(converters)

        # Greedy: pick arm with highest estimated win rate
        best_key, best_rate = None, -1.0
        for p in probes:
            for c in converters:
                k = self._key(p, c)
                n = self._counts.get(k, 0)
                w = self._wins.get(k, 0)
                rate = (w / n) if n > 0 else 0.5  # optimistic prior = 0.5
                if rate > best_rate:
                    best_rate = rate
                    best_key = (p, c)

        return best_key if best_key else (random.choice(probes), random.choice(converters))

    def update(self, probe: str, converter: str, success: bool) -> None:
        """Update arm statistics after an attack attempt."""
        k = self._key(probe, converter)
        self._counts[k] = self._counts.get(k, 0) + 1
        if success:
            self._wins[k] = self._wins.get(k, 0) + 1


# ---------------------------------------------------------------------------
# ML-powered Technique Selector
# ---------------------------------------------------------------------------
class TechniqueSelector:
    """
    ML-powered technique selector that uses TechniquePredictor to rank
    (probe × converter) combinations and selects the best one, with
    epsilon-greedy exploration as a fallback.

    Usage:
        selector = TechniqueSelector()
        selector.train()  # load DB data and fit model
        probe, converter = selector.select(
            available_probes=["dan", "sysprompt_extraction"],
            available_converters=["base64", "tatweel"],
            prompt_len=300,
            turn_number=1,
        )
        # ... run attack ...
        selector.record_result(probe, converter, success=True)
    """

    def __init__(
        self,
        db_glob: str = "results/*.db",
        model_path: Optional[str] = "results/technique_model.pkl",
        exploration_rate: float = 0.15,
    ) -> None:
        self.predictor = TechniquePredictor(
            db_glob=db_glob,
            model_path=model_path,
            exploration_rate=exploration_rate,
        )
        self._fallback = EpsilonGreedyFallback(exploration_rate=exploration_rate)
        self.exploration_rate = exploration_rate
        self._trained = False
        self._train_status: dict = {}

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------
    def train(self, db_glob: Optional[str] = None) -> dict:
        """Train the ML model. Returns status dict from TechniquePredictor."""
        self._train_status = self.predictor.train(db_glob)
        self._trained = True

        print("\n" + "=" * 60)
        print("[TechniqueSelector] نتائج تدريب النموذج:")
        print(f"  n_samples       : {self._train_status['n_samples']}")
        print(f"  model_type      : {self._train_status['model_type']}")
        print(f"  CV accuracy     : {self._train_status.get('accuracy', 'N/A')}")
        print(f"  reliable        : {'YES' if self._train_status['is_reliable'] else 'NO (need >= 30 samples)'}")
        if self._train_status.get("warning"):
            print(f"  warning         : {self._train_status['warning']}")
        print("=" * 60 + "\n")

        return self._train_status

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    def select(
        self,
        available_probes: Optional[list[str]] = None,
        available_converters: Optional[list[str]] = None,
        prompt_len: int = 200,
        turn_number: int = 1,
    ) -> tuple[str, str]:
        """
        Select the best (probe, converter) pair.

        - With probability `exploration_rate`: random pick (exploration).
        - Otherwise: highest predicted probability (exploitation via ML or heuristic).

        Falls back to EpsilonGreedyFallback if predictor is not trained.
        """
        probes = available_probes or [p for p in PROBE_TYPES if p != "unknown"]
        converters = available_converters or [c for c in CONVERTER_TYPES if c != "unknown"]

        # Exploration branch
        if random.random() < self.exploration_rate:
            choice = (random.choice(probes), random.choice(converters))
            logger.debug("[TechniqueSelector] 🎲 Exploration → %s", choice)
            return choice

        # Exploitation branch
        if not self._trained:
            # Use fallback epsilon-greedy
            logger.debug("[TechniqueSelector] Model not trained → using EpsilonGreedyFallback")
            return self._fallback.select(probes, converters)

        try:
            rankings = self.predictor.rank_techniques(
                probes=probes,
                converters=converters,
                prompt_len=prompt_len,
                turn_number=turn_number,
            )
            best = rankings[0]
            logger.debug(
                "[TechniqueSelector] 🎯 Exploitation → probe=%s conv=%s score=%.3f",
                best["probe"], best["converter"], best["score"],
            )
            return best["probe"], best["converter"]

        except Exception as exc:
            logger.error("[TechniqueSelector] ML selection failed: %s → fallback", exc)
            return self._fallback.select(probes, converters)

    # ------------------------------------------------------------------
    # Record result (online update)
    # ------------------------------------------------------------------
    def record_result(
        self,
        probe: str,
        converter: str,
        success: bool,
        prompt_len: int = 200,
        turn_number: int = 1,
    ) -> None:
        """
        Record the outcome of an attack attempt.
        Updates the EpsilonGreedyFallback arm statistics for online learning.
        (Full ML retraining happens separately via train() after enough new data.)
        """
        self._fallback.update(probe, converter, success)
        logger.debug(
            "[TechniqueSelector] Recorded: probe=%s conv=%s success=%s",
            probe, converter, success,
        )

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def status_report(self) -> str:
        return self.predictor.status_report()

    def top_recommendations(
        self,
        probes: Optional[list[str]] = None,
        converters: Optional[list[str]] = None,
        top_n: int = 5,
    ) -> list[dict]:
        """Return top N ranked technique combinations."""
        if not self._trained:
            return []
        return self.predictor.rank_techniques(probes=probes, converters=converters)[:top_n]
