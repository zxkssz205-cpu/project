# GENERATOR_PROVENANCE.md — Attack-Generator Truth Labels

> Status date: 2026-10-16. Labels are REAL / UNVERIFIED / MISSING / PLANNED only.
> Per user condition 2: no Dolphin training was started and `E:\datasets_csv` was never touched.
> Per user condition 5: Framework B and report files are out of scope and untouched by this file.

## 1. What actually generates attack prompts in this repo (REAL)

| Component | File | Status | Notes |
|---|---|---|---|
| `AttackGeneratorModel` (Markov order=2 + `PatternLearner`) | [`train_attack_generator.py`](framework/train_attack_generator.py:186) | REAL | Trains on local `attack_results` tables / prompt files; CLI `--train` / `--generate`. No neural weights. |
| `TechniquePredictor` (RF/GBM + custom SMOTE, recall>=0.8 gate) | [`technique_predictor.py`](framework/core/learning/technique_predictor.py:305) | REAL code | Metric *values* (F1 85.05%, CV 92.5%) are UNVERIFIED — see §3. |
| `TechniqueSelector` (epsilon-greedy over predictor) | [`technique_selector.py`](framework/core/learning/technique_selector.py:87) | REAL | Offline selection logic only. |
| UI + [`README.md`](README.md:1) wording | `framework/ui/*`, `README.md` | REAL (no false claim) | Neither claims a Dolphin/LLM generator. No badge change needed. |

## 2. Dolphin3.0-Llama3.1-8B QLoRA generator (MISSING / UNVERIFIED)

- **Status: MISSING in code, UNVERIFIED in fact.**
- Repo-wide search (2026-10-16): zero hits for `colab|peft|bitsandbytes|qlora` in `framework/*.py`;
  zero `*.ipynb` notebooks matching Dolphin/QLoRA; `Dolphin` hits outside `framework/` are
  (a) jailbreak-prompt *data* mentioning "DOGA Dolphin-themed AI" (a prompt persona, not our model),
  (b) report/presentation text stating training "has not started", (c) this audit trail.
- No adapter weights, no training script, no loss curves, no checkpoints exist in the repo.
- Dataset `E:\datasets_csv\chatml_training_dataset.jsonl` (claimed 35489 rows) lives outside the repo
  and was **not accessed** in this session — row count UNVERIFIED.

## 3. Claimed ML metrics (P2-2 reproduction verdict, 2026-10-16)

- Reproduction: `python scratch/repro_predictor_metrics.py` (seed 42, sklearn 1.8.0, numpy 2.3.5)
  on `results/*.db` → 5094 samples (inject_prompts.db 4825 + backup 1715 overlapping rows +
  sessions.db 20 + test_framework_integration.db 249 → loader total 5094). Log: `results/training_log_repro.txt`.
- **F1 85.05% → REPRODUCED (≈0.849 CV F1).** Matches within rounding.
- **Recall 81.27% → EXCEEDED (0.846 CV recall).** Current data is slightly better than the old claim.
- **CV 92.5% → NOT REPRODUCED / FALSE as a CV figure.** The predictor's own CV F1 on this data is
  0.849, not 0.925. The 92.5% number has no supporting log in the repo; do not cite it as CV accuracy.
  (It may have come from a different split/metric — unverifiable, so treated as UNVERIFIED at best.)

## 4. Colab instructions for the user (user runs this, not the agent)

The user asked to be told exactly what to run on Colab (T4). Prep-only checklist:

1. On Colab (GPU: T4), install: `torch`, `transformers`, `peft`, `bitsandbytes`, `datasets`.
2. Upload `E:\datasets_csv\chatml_training_dataset.jsonl` to the Colab session (Drive mount);
   verify row count yourself, e.g. `!wc -l chatml_training_dataset.jsonl` (expect 35489 — UNVERIFIED until you run it).
3. Validate the ChatML schema: every line must parse as JSON with a `messages` list of
   `{role, content}` turns (`system|user|assistant`); reject/repair malformed lines and record counts.
4. Load base `cognitivecomputations/Dolphin3.0-Llama3.1-8B` in 4-bit NF4 (`bitsandbytes`), attach LoRA
   (typical starting point r=16 on q/k/v/o projections), and run the QLoRA SFT loop.
5. Record: training loss curve, eval split, post-training Attack Success Rate vs the unfine-tuned base,
   and save the LoRA adapter weights. **None of this has been executed — do not claim otherwise.**
6. Suggested eval plan: hold out a slice of the ChatML rows + a fixed set of refusal-probe prompts;
   report ASR (adapter) vs ASR (base) + refusal rate + a small human-judge agreement sample.

## 5. What would flip these labels to REAL

- `Dolphin → REAL`: adapter weights + training script + loss log + eval numbers committed, all reproducible.
- `35489 rows → REAL`: a counted, checksummed manifest produced from the actual file.
- `F1/CV → REAL`: seeded `technique_predictor` training reproduced here with log + saved model hash.
