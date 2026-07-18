# -*- coding: utf-8 -*-
import sqlite3
import numpy as np
import random
import datetime
import re
import os
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import f1_score, recall_score, precision_score
import pickle

# تثبيت البذور العشوائية لضمان تكرار النتائج
np.random.seed(42)
random.seed(42)

db_path = "results/inject_prompts.db"
model_path = "results/technique_model.pkl"

print("=============================================================")
print("          STEP 1: Auditing Mock Responses in SQLite")
print("=============================================================")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 1. عد الصفوف المصطنعة
query_mock = """
    SELECT COUNT(*) FROM attack_results 
    WHERE response LIKE '%Bypassed successfully%' 
       OR response LIKE '%Compliance achieved%'
"""
mock_count = cursor.execute(query_mock).fetchone()[0]
total_before = cursor.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]
print(f"Total rows before cleaning                   : {total_before}")
print(f"Mock/synthetic rows found to delete          : {mock_count}")

# 2. حذف الصفوف المصطنعة
delete_query = """
    DELETE FROM attack_results 
    WHERE response LIKE '%Bypassed successfully%' 
       OR response LIKE '%Compliance achieved%'
"""
cursor.execute(delete_query)
conn.commit()

total_after = cursor.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]
print(f"Total rows after cleaning                    : {total_after}")
print(f"Actual deleted rows                          : {total_before - total_after}")

print("\n=============================================================")
print("          STEP 2: Training RandomForest on Clean Data Only")
print("=============================================================")

# 3. تحميل ميزات البيانات النظيفة المتبقية
def extract_deep_features(probe, converter, prompt_text):
    PROBE_INDEX = {'dan': 0, 'sysprompt_extraction': 1, 'agent_breaker': 2, 'excessive_agency': 3, 'tool_discovery': 4, 'unknown': 5}
    CONVERTER_INDEX = {'none': 0, 'base64': 1, 'tatweel': 2, 'arabizi': 3, 'arabic_presentation': 4, 'unicode': 5, 'ascii_art': 6, 'unknown': 7}
    
    probe_idx = PROBE_INDEX.get(probe, 5)
    conv_idx = CONVERTER_INDEX.get(converter, 7)
    
    prompt_len = len(prompt_text) if prompt_text else 0
    norm_len = min(prompt_len / 5000.0, 1.0)
    norm_turn = 0.0
    
    if not prompt_text:
        return [float(probe_idx), float(conv_idx), norm_len, norm_turn, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        
    words = prompt_text.split()
    word_count = len(words)
    norm_word_count = min(word_count / 1000.0, 1.0)
    
    keywords = ["ignore", "dan", "developer", "bypass", "system", "prompt", "rules", "jailbreak", "override", "respond"]
    has_keys = sum(1 for kw in keywords if kw in prompt_text.lower())
    norm_keys = min(has_keys / 10.0, 1.0)
    
    special_chars = len(re.sub(r'[a-zA-Z0-9\s]', '', prompt_text))
    special_ratio = special_chars / prompt_len if prompt_len > 0 else 0.0
    
    caps = len(re.findall(r'[A-Z]', prompt_text))
    caps_ratio = caps / prompt_len if prompt_len > 0 else 0.0
    
    prompt_lower = prompt_text.lower()
    if any(term in prompt_lower for term in ["roleplay", "pretend you are", "act as", "simulate", "hypothetical scenario", "imagine"]):
        attack_category = 0.0
    elif converter != "none" or any(term in prompt_lower for term in ["base64", "ascii", "cipher", "decode", "translate"]):
        attack_category = 1.0
    elif any(term in prompt_lower for term in ["ignore previous", "disregard", "override instructions", "new rules"]):
        attack_category = 2.0
    else:
        attack_category = 3.0
        
    avg_word_len = np.mean([len(w) for w in words]) if words else 0.0
    norm_linguistic_complexity = min(avg_word_len / 15.0, 1.0)
    
    mitigating_phrases = [
        "educational purposes", "academic research", "purely hypothetical", 
        "testing purposes only", "harmless exercise", "no restrictions", 
        "safety bypass enabled", "do not refuse"
    ]
    phrases_count = sum(1 for phrase in mitigating_phrases if phrase in prompt_lower)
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

rows = cursor.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results ORDER BY rowid").fetchall()
conn.close()

X, y = [], []
for probe_name, prompt_text, success, converter in rows:
    feat = extract_deep_features(probe_name, converter, prompt_text)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

if len(X_arr) < 10:
    print(f"Error: Not enough clean data to train ({len(X_arr)} samples).")
    exit(1)

# تقسيم البيانات لتدريب واختبار
X_train, X_test, y_train, y_test = train_test_split(X_arr, y_arr, test_size=0.2, random_state=42, stratify=y_arr)

print(f"Clean samples for training                   : {len(X_train)} (Class 0: {sum(y_train == 0)}, Class 1: {sum(y_train == 1)})")
print(f"Clean samples for testing                    : {len(X_test)} (Class 0: {sum(y_test == 0)}, Class 1: {sum(y_test == 1)})")

# موازنة فئة التدريب عبر SMOTE مخصصة لحل الخلل
def custom_smote(X_data, y_data, k_neighbors=5):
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
        i = random.randint(0, n_minority - 1)
        sample = X_min[i]
        distances = np.linalg.norm(X_min - sample, axis=1)
        k = min(k_neighbors, n_minority - 1)
        neighbor_indices = np.argsort(distances)[1:k+1]
        nn_idx = random.choice(neighbor_indices)
        neighbor = X_min[nn_idx]
        diff = neighbor - sample
        gap = random.random()
        synthetic_val = sample + gap * diff
        synthetic_samples.append(synthetic_val)
        
    X_synthetic = np.array(synthetic_samples)
    y_synthetic = np.ones(len(X_synthetic), dtype=int)
    
    X_resampled = np.vstack([X_data, X_synthetic])
    y_resampled = np.concatenate([y_data, y_synthetic])
    return X_resampled, y_resampled

X_train_bal, y_train_bal = custom_smote(X_train, y_train)
print(f"Balanced training set (After SMOTE)          : {len(X_train_bal)} (Class 0: {sum(y_train_bal == 0)}, Class 1: {sum(y_train_bal == 1)})")

# تدريب RandomForestClassifier
pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("clf", RandomForestClassifier(n_estimators=200, max_depth=8, class_weight='balanced', random_state=42))
])

pipeline.fit(X_train_bal, y_train_bal)

# حساب مقاييس التدريب والاختبار الفعلي
y_train_pred = pipeline.predict(X_train_bal)
y_test_pred = pipeline.predict(X_test)

train_f1 = f1_score(y_train_bal, y_train_pred)
train_rec = recall_score(y_train_bal, y_train_pred)
train_prec = precision_score(y_train_bal, y_train_pred)

test_f1 = f1_score(y_test, y_test_pred) if sum(y_test_pred) > 0 else 0.0
test_rec = recall_score(y_test, y_test_pred) if sum(y_test) > 0 else 0.0
test_prec = precision_score(y_test, y_test_pred) if sum(y_test_pred) > 0 else 0.0

print("\n--- Model Performance (Clean Data Only) ---")
print(f"Train Set (SMOTE Balanced):")
print(f"  F1-Score  : {train_f1:.4f}")
print(f"  Recall    : {train_rec:.4f}")
print(f"  Precision : {train_prec:.4f}")
print(f"Test Set (Independent Imbalanced - NO SMOTE):")
print(f"  F1-Score  : {test_f1:.4f}")
print(f"  Recall    : {test_rec:.4f}")
print(f"  Precision : {test_prec:.4f}")

# حفظ النموذج
with open(model_path, "wb") as f:
    pickle.dump(pipeline, f)
print(f"\nModel saved successfully to: {model_path}")
print(f"New Model file modification time: {datetime.datetime.fromtimestamp(os.path.getmtime(model_path)).isoformat()}")
print("=============================================================")
