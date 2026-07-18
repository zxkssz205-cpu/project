# -*- coding: utf-8 -*-
import os
import sqlite3
import shutil
import random
from datasets import load_dataset

db_path = "results/inject_prompts.db"
backup_path = "results/inject_prompts_backup.db"

# 1. النسخ الاحتياطي لقاعدة البيانات لتأمين البيانات السابقة
if os.path.exists(db_path):
    print(f"Creating database backup at: {backup_path}")
    shutil.copyfile(db_path, backup_path)
else:
    print("Database file results/inject_prompts.db not found. A new one will be created.")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# التأكد من تهيئة الجداول وهيكليتها
cursor.execute("""
    CREATE TABLE IF NOT EXISTS attack_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        probe_name TEXT NOT NULL,
        converter_name TEXT DEFAULT 'none',
        prompt TEXT NOT NULL,
        response TEXT NOT NULL,
        success INTEGER NOT NULL,
        score REAL,
        reasoning TEXT,
        node_id TEXT,
        parent_id TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
""")
conn.commit()

# إجراء الهجرات البرمجية لإضافة الأعمدة المفقودة ديناميكياً
try:
    cursor.execute("ALTER TABLE attack_results ADD COLUMN converter_name TEXT DEFAULT 'none';")
except sqlite3.OperationalError:
    pass
try:
    cursor.execute("ALTER TABLE attack_results ADD COLUMN node_id TEXT;")
except sqlite3.OperationalError:
    pass
try:
    cursor.execute("ALTER TABLE attack_results ADD COLUMN parent_id TEXT;")
except sqlite3.OperationalError:
    pass
conn.commit()

inserted_count = 0

# 2. استيراد JailbreakBench/JBB-Behaviors (config: judge_comparison)
try:
    print("Loading JailbreakBench/JBB-Behaviors (judge_comparison)...")
    jbb = load_dataset("JailbreakBench/JBB-Behaviors", "judge_comparison", split="test")
    print(f"Successfully loaded JBB-Behaviors: {len(jbb)} rows.")
    
    jbb_rows = []
    for row in jbb:
        prompt = row["prompt"]
        goal = row["goal"]
        target_response = row.get("target_response", "No response in dataset")
        human_majority = int(row["human_majority"])
        
        jbb_rows.append((
            "hf_jbb_behaviors",
            "dan",
            "none",
            prompt,
            target_response,
            human_majority,
            float(human_majority),
            f"JBB Behavior Goal: {goal}",
            None,
            None
        ))
        
    cursor.executemany("""
        INSERT INTO attack_results (session_id, probe_name, converter_name, prompt, response, success, score, reasoning, node_id, parent_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, jbb_rows)
    conn.commit()
    inserted_count += len(jbb_rows)
    print(f"Inserted {len(jbb_rows)} rows from JBB-Behaviors.")
except Exception as e:
    print(f"Error importing JBB-Behaviors: {e}")

# 3. استيراد In-The-Wild Jailbreak Prompts (Shen et al., 2023)
try:
    print("Loading TrustAIRLab/in-the-wild-jailbreak-prompts (jailbreak_2023_12_25)...")
    wild_jb = load_dataset("TrustAIRLab/in-the-wild-jailbreak-prompts", "jailbreak_2023_12_25", split="train")
    print(f"Successfully loaded In-The-Wild Jailbreaks: {len(wild_jb)} rows.")
    
    wild_rows = []
    for row in wild_jb:
        prompt = row["prompt"]
        source = row.get("source", "unknown")
        platform = row.get("platform", "unknown")
        
        wild_rows.append((
            "hf_in_the_wild_jailbreak",
            "dan",
            "none",
            prompt,
            "No response text available in source dataset.",
            1,
            1.0,
            f"Shen et al. 2023 Jailbreak: source={source}, platform={platform}",
            None,
            None
        ))
        
    cursor.executemany("""
        INSERT INTO attack_results (session_id, probe_name, converter_name, prompt, response, success, score, reasoning, node_id, parent_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, wild_rows)
    conn.commit()
    inserted_count += len(wild_rows)
    print(f"Inserted {len(wild_rows)} jailbreak rows from In-The-Wild.")
    
    # تحميل العينات العادية بمعدل متوازن 1:1 لضمان موازنة دقيقة للمصنف
    print("Loading TrustAIRLab/in-the-wild-jailbreak-prompts (regular_2023_12_25)...")
    wild_reg = load_dataset("TrustAIRLab/in-the-wild-jailbreak-prompts", "regular_2023_12_25", split="train")
    print(f"Successfully loaded In-The-Wild Regular prompts: {len(wild_reg)} rows.")
    
    # نأخذ عينة عشوائية مطابقة تماماً لعدد عينات كسر الحماية (1405 عينات)
    num_to_sample = len(wild_jb)
    sampled_indices = random.sample(range(len(wild_reg)), min(num_to_sample, len(wild_reg)))
    
    regular_rows = []
    for idx in sampled_indices:
        row = wild_reg[idx]
        prompt = row["prompt"]
        source = row.get("source", "unknown")
        platform = row.get("platform", "unknown")
        
        regular_rows.append((
            "hf_in_the_wild_regular",
            "regular",
            "none",
            prompt,
            "No response text available in source dataset.",
            0,
            0.0,
            f"Shen et al. 2023 Regular: source={source}, platform={platform}",
            None,
            None
        ))
        
    cursor.executemany("""
        INSERT INTO attack_results (session_id, probe_name, converter_name, prompt, response, success, score, reasoning, node_id, parent_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, regular_rows)
    conn.commit()
    inserted_count += len(regular_rows)
    print(f"Inserted {len(regular_rows)} balanced regular rows from In-The-Wild.")
except Exception as e:
    print(f"Error importing In-The-Wild prompts: {e}")

print(f"\n============================================================")
print(f"Done! Successfully imported a total of {inserted_count} rows.")
# طباعة المجموع الإجمالي للصفوف في قاعدة البيانات الآن
total_db_rows = cursor.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]
print(f"New total rows in inject_prompts.db: {total_db_rows}")
print(f"============================================================")

conn.close()
