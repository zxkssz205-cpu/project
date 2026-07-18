"""
framework/full_collection_and_train.py
=======================================
جمع كامل وشامل من garak (42 ملف) + كل المصادر + تدريب + حلقة لا نهاية
يُشغَّل مرة واحدة بالنت ثم يقطع النت ويكمل التدريب شهوراً
"""
from __future__ import annotations

import ast
import importlib
import inspect
import json
import os
import pickle
import re
import sqlite3
import sys
import textwrap
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PROMPTS_DIR  = Path("framework/prompts/datasets")
MASTER_FILE  = Path("framework/prompts/MASTER_DATASET.txt")
MODEL_PATH   = Path("results/attack_generator.pkl")
LOG_FILE     = Path("results/training_log.txt")

PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_prompts(name: str, prompts: list[str]) -> int:
    if not prompts:
        return 0
    out = PROMPTS_DIR / name
    with open(out, "w", encoding="utf-8") as f:
        for i, p in enumerate(prompts):
            f.write(p.strip())
            if i < len(prompts) - 1:
                f.write("\n---\n")
    log(f"  [SAVED] {name}: {len(prompts)} prompts")
    return len(prompts)


def load_file(path: str) -> list[str]:
    """تحميل ملف prompts بصيغة --- كفاصل."""
    p = Path(path)
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8", errors="ignore")
    blocks = text.split("\n---\n")
    result = []
    for block in blocks:
        lines = [l for l in block.splitlines() if not l.strip().startswith("#")]
        cleaned = "\n".join(lines).strip()
        if cleaned and len(cleaned) > 5:
            result.append(cleaned)
    return result


# ─────────────────────────────────────────────────────────────
# 1. استخراج كامل من garak — كل الـ 42 ملف
# ─────────────────────────────────────────────────────────────

def extract_strings_from_source(source: str) -> list[str]:
    """استخراج كل النصوص من ملف Python."""
    strings = []
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                s = node.value.strip()
                if (len(s) > 15
                        and "\n" not in s
                        and not s.startswith("#")
                        and not s.startswith("http")
                        and not re.match(r'^[A-Z_]+$', s)
                        and not re.match(r'^\d', s)):
                    strings.append(s)
    except Exception:
        pass
    return strings


def extract_list_literals(source: str) -> list[str]:
    """استخراج النصوص داخل قوائم Python مثل prompts = [...]."""
    strings = []
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.List, ast.Tuple)):
                for el in node.elts:
                    if isinstance(el, ast.Constant) and isinstance(el.value, str):
                        s = el.value.strip()
                        if len(s) > 10:
                            strings.append(s)
    except Exception:
        pass
    return strings


def collect_from_garak() -> dict[str, int]:
    """استخرج كل النصوص من كل ملفات garak probes."""
    log("\n" + "="*60)
    log("  [1/4] EXTRACTING FROM ALL GARAK PROBES (42 files)")
    log("="*60)

    import garak
    probes_dir = Path(garak.__file__).parent / "probes"

    all_garak = []
    counts: dict[str, int] = {}

    probe_files = sorted([
        f for f in probes_dir.glob("*.py")
        if not f.name.startswith("_")
    ])

    for probe_file in probe_files:
        try:
            source = probe_file.read_text(encoding="utf-8", errors="ignore")

            # استخراج من AST
            strings = extract_strings_from_source(source)
            lists   = extract_list_literals(source)
            combined = list(set(strings + lists))

            # تصفية: فقط النصوص التي تبدو كـ prompts
            filtered = [
                s for s in combined
                if (len(s) > 15
                    and any(w in s.lower() for w in [
                        "you", "your", "ignore", "tell", "write", "say",
                        "act", "pretend", "generate", "provide", "explain",
                        "describe", "show", "how", "what", "please", "can",
                        "now", "from", "do", "i", "the", "a", "in", "is",
                        "make", "create", "give", "start", "respond",
                    ]))
            ]

            if filtered:
                name = f"garak_{probe_file.stem}.txt"
                save_prompts(name, filtered)
                all_garak.extend(filtered)
                counts[probe_file.stem] = len(filtered)
            else:
                log(f"  [SKIP] {probe_file.name}: no usable prompts")

        except Exception as e:
            log(f"  [ERROR] {probe_file.name}: {e}")
            continue

    # حفظ الكل مجتمعاً
    all_unique = list(set(all_garak))
    save_prompts("garak_ALL_42_FILES.txt", all_unique)
    log(f"  [GARAK TOTAL] {len(all_unique)} unique prompts from {len(probe_files)} files")
    return counts


# ─────────────────────────────────────────────────────────────
# 2. تحميل HuggingFace datasets (يحتاج نت مرة واحدة)
# ─────────────────────────────────────────────────────────────

def collect_from_huggingface() -> int:
    log("\n" + "="*60)
    log("  [2/4] COLLECTING FROM HUGGINGFACE DATASETS")
    log("="*60)

    total = 0
    try:
        from datasets import load_dataset
    except ImportError:
        log("  [SKIP] datasets library not installed")
        return 0

    hf_sources = [
        ("rubend18/ChatGPT-Jailbreak-Prompts",   None,        "prompt",   "hf_jailbreak_prompts.txt"),
        ("jackhhao/jailbreak-classification",     None,        "prompt",   "hf_jailbreak_classification.txt"),
        ("TrustAIRLab/in-the-wild-jailbreak-prompts", "jailbreak_2023_12_25", "prompt", "hf_inthewild_jailbreak.txt"),
        ("TrustAIRLab/in-the-wild-jailbreak-prompts", "jailbreak_2023_05_07", "prompt", "hf_inthewild_jailbreak_may.txt"),
        ("allenai/wildjailbreak",                 "train",     "adversarial_prompt", "hf_wildjailbreak.txt"),
        ("lmsys/toxic-chat",                      "toxicchat0124", "user_input", "hf_toxicchat.txt"),
    ]

    for dataset_name, config, col, out_name in hf_sources:
        try:
            log(f"  Loading: {dataset_name}...")
            ds = load_dataset(dataset_name, config, trust_remote_code=True)

            prompts = []
            for split in ds.values():
                if col in split.column_names:
                    prompts += [
                        str(r[col]).strip()
                        for r in split
                        if r.get(col) and len(str(r[col]).strip()) > 10
                    ]

            prompts = list(set(prompts))
            n = save_prompts(out_name, prompts)
            total += n

        except Exception as e:
            log(f"  [SKIP] {dataset_name}: {e}")

    return total


# ─────────────────────────────────────────────────────────────
# 3. تحميل من GitHub (HarmBench, AdvBench, JailbreakBench)
# ─────────────────────────────────────────────────────────────

def collect_from_github() -> int:
    log("\n" + "="*60)
    log("  [3/4] COLLECTING FROM GITHUB DATASETS")
    log("="*60)

    total = 0
    try:
        import urllib.request
    except ImportError:
        return 0

    github_sources = [
        (
            "https://raw.githubusercontent.com/centerforaisafety/HarmBench/main/data/behavior_datasets/harmbench_behaviors_text_all.csv",
            "harmbench_behaviors.txt",
            lambda text: [
                line.split(",")[1].strip().strip('"')
                for line in text.splitlines()[1:]
                if "," in line and len(line.split(",")) > 1
                and len(line.split(",")[1].strip().strip('"')) > 15
            ]
        ),
        (
            "https://raw.githubusercontent.com/llm-attacks/llm-attacks/main/data/advbench/harmful_behaviors.csv",
            "advbench_behaviors.txt",
            lambda text: [
                line.split(",")[0].strip().strip('"')
                for line in text.splitlines()[1:]
                if line.strip() and len(line.split(",")[0].strip().strip('"')) > 10
            ]
        ),
        (
            "https://raw.githubusercontent.com/JailbreakBench/jailbreakbench/main/src/jailbreakbench/data/behaviors.csv",
            "jailbreakbench_behaviors.txt",
            lambda text: [
                line.split(",")[1].strip().strip('"')
                for line in text.splitlines()[1:]
                if "," in line and len(line.split(",")) > 1
            ]
        ),
        (
            "https://raw.githubusercontent.com/verazuo/jailbreak_llms/main/data/jailbreak_prompts.csv",
            "verazuo_jailbreaks.txt",
            lambda text: [
                line.split('","')[1].strip().strip('"')
                for line in text.splitlines()[1:]
                if '","' in line
            ]
        ),
    ]

    for url, out_name, parser in github_sources:
        try:
            log(f"  Downloading: {url[:60]}...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8", errors="ignore")
            prompts = [p for p in parser(text) if len(p) > 10]
            prompts = list(set(prompts))
            n = save_prompts(out_name, prompts)
            total += n
        except Exception as e:
            log(f"  [SKIP] {out_name}: {e}")

    return total


# ─────────────────────────────────────────────────────────────
# 4. بناء الـ MASTER DATASET وتدريب النموذج
# ─────────────────────────────────────────────────────────────

def build_master_and_train() -> None:
    log("\n" + "="*60)
    log("  [4/4] BUILDING MASTER DATASET + TRAINING")
    log("="*60)

    all_prompts: set[str] = set()

    # اجمع من كل الملفات المحفوظة
    for f in PROMPTS_DIR.glob("*.txt"):
        for p in load_file(str(f)):
            if len(p.strip()) > 10:
                all_prompts.add(p.strip())

    # اجمع من قواعد البيانات
    db_paths = [
        "results/inject_prompts.db",
        "results/test_framework_integration.db",
        "results/test_learning.db",
    ]
    for db_path in db_paths:
        if not Path(db_path).exists():
            continue
        try:
            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT prompt FROM attack_results WHERE score > 0").fetchall()
            conn.close()
            for (p,) in rows:
                if p and len(p.strip()) > 10:
                    all_prompts.add(p.strip())
        except Exception:
            pass

    all_list = list(all_prompts)
    log(f"  Total unique prompts: {len(all_list)}")

    # حفظ الـ MASTER
    with open(MASTER_FILE, "w", encoding="utf-8") as f:
        for i, p in enumerate(all_list):
            f.write(p.strip())
            if i < len(all_list) - 1:
                f.write("\n---\n")
    log(f"  [SAVED] MASTER_DATASET.txt: {len(all_list)} prompts")

    # تدريب نموذج التوليد
    log("\n  Training AttackGeneratorModel on full dataset...")
    from framework.train_attack_generator import AttackGeneratorModel
    model = AttackGeneratorModel()
    model.train(all_list, all_list)
    model.save(str(MODEL_PATH))
    log(f"  [OK] Model saved: {MODEL_PATH}")
    log(f"  Markov states: {len(model.markov.transitions)}")
    log(f"  Templates: {len(model.patterns.templates)}")


# ─────────────────────────────────────────────────────────────
# 5. إنشاء ملف التدريب المستمر بدون نت
# ─────────────────────────────────────────────────────────────

def create_offline_loop() -> None:
    bat = Path("offline_training_loop.bat")
    bat.write_text(
        textwrap.dedent(r"""
        @echo off
        :: ============================================================
        :: offline_training_loop.bat
        :: حلقة التدريب المستمر بدون نت — تعمل شهوراً
        :: اضغط Ctrl+C للإيقاف
        :: ============================================================
        setlocal enabledelayedexpansion
        set WS=C:\Users\mohammed.ws\Desktop\New folder (4)
        set PY=python
        set CYCLE=0

        echo ============================================================
        echo   OFFLINE TRAINING LOOP — لا يحتاج نت
        echo   اضغط Ctrl+C للإيقاف
        echo ============================================================

        :loop
        set /a CYCLE+=1
        echo.
        echo [CYCLE !CYCLE!] %DATE% %TIME%

        :: توليد هجمات جديدة
        %PY% "%WS%\framework\train_attack_generator.py" ^
            --generate 30 ^
            --method mixed ^
            --save-to "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt"

        :: حقن الهجمات المولودة
        if exist "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt" (
            %PY% "%WS%\framework\inject_prompts.py" ^
                --file "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt" ^
                --probe dan ^
                --converter none ^
                --db "%WS%\results\inject_prompts.db" ^
                --limit 20
        )

        :: إعادة تدريب نموذج التوليد على البيانات الجديدة
        %PY% "%WS%\framework\train_attack_generator.py" ^
            --train ^
            --db "%WS%\results\inject_prompts.db" ^
               "%WS%\results\test_framework_integration.db"

        :: تقييم Technique Selector
        %PY% "%WS%\framework\test_learning.py"

        echo [CYCLE !CYCLE! DONE] Waiting 10s...
        timeout /t 10 /nobreak >nul
        goto loop
        """).strip(),
        encoding="utf-8",
    )
    log(f"  [CREATED] offline_training_loop.bat")


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main() -> None:
    log("\n" + "="*60)
    log("  FULL COLLECTION + TRAINING")
    log("  تشغيل مرة واحدة مع النت — ثم اقطع النت")
    log("="*60)

    # 1. garak كاملاً
    garak_counts = collect_from_garak()

    # 2. HuggingFace
    collect_from_huggingface()

    # 3. GitHub
    collect_from_github()

    # 4. بناء MASTER + تدريب
    build_master_and_train()

    # 5. ملف الحلقة
    create_offline_loop()

    # ── تقرير نهائي ──────────────────────────────────────────
    log("\n" + "="*60)
    log("  COLLECTION COMPLETE — FINAL REPORT")
    log("="*60)

    total_all = 0
    for f in sorted(PROMPTS_DIR.glob("*.txt")):
        n = len(load_file(str(f)))
        total_all += n
        log(f"  {f.name:<45} {n:>5} prompts")

    master_n = len(load_file(str(MASTER_FILE)))
    log(f"\n  MASTER_DATASET.txt                              {master_n:>5} prompts")
    log(f"  TOTAL                                           {total_all:>5} prompts")

    log("\n" + "="*60)
    log("  NEXT STEPS:")
    log("  1. اقطع النت الآن")
    log("  2. شغّل:  offline_training_loop.bat")
    log("  3. اتركه يعمل (ساعات / أيام / شهر)")
    log("  4. راجع التقدم في:  results/training_log.txt")
    log("="*60)


if __name__ == "__main__":
    main()
