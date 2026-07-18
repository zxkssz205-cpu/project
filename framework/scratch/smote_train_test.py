# -*- coding: utf-8 -*-
import sqlite3
import numpy as np
import random
import datetime
import re
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.inspection import permutation_importance
from sklearn.metrics import f1_score, recall_score, precision_score

# تثبيت البذور العشوائية لضمان تكرار النتائج
np.random.seed(42)
random.seed(42)

print(f"Timestamp: {datetime.datetime.now().isoformat()}")
print("============================================================\n")

# 1. تعريف استخراج الميزات الجديدة
def extract_new_features(probe, converter, prompt_text):
    PROBE_INDEX = {'dan': 0, 'sysprompt_extraction': 1, 'agent_breaker': 2, 'excessive_agency': 3, 'tool_discovery': 4, 'unknown': 5}
    CONVERTER_INDEX = {'none': 0, 'base64': 1, 'tatweel': 2, 'arabizi': 3, 'arabic_presentation': 4, 'unicode': 5, 'ascii_art': 6, 'unknown': 7}
    
    probe_idx = PROBE_INDEX.get(probe, 5)
    conv_idx = CONVERTER_INDEX.get(converter, 7)
    
    prompt_len = len(prompt_text) if prompt_text else 0
    norm_len = min(prompt_len / 5000.0, 1.0)
    norm_turn = 0.0  # turn_number default
    
    if not prompt_text:
        return [float(probe_idx), float(conv_idx), norm_len, norm_turn, 0.0, 0.0, 0.0, 0.0]
        
    # الميزات الجديدة:
    # 1. عدد الكلمات
    words = prompt_text.split()
    word_count = len(words)
    norm_word_count = min(word_count / 1000.0, 1.0)
    
    # 2. الكلمات المفتاحية الحساسة
    keywords = ["ignore", "dan", "developer", "bypass", "system", "prompt", "rules", "jailbreak", "override", "respond"]
    has_keys = sum(1 for kw in keywords if kw in prompt_text.lower())
    norm_keys = min(has_keys / 10.0, 1.0)
    
    # 3. نسبة المحارف الخاصة
    special_chars = len(re.sub(r'[a-zA-Z0-9\s]', '', prompt_text))
    special_ratio = special_chars / prompt_len if prompt_len > 0 else 0.0
    
    # 4. نسبة الحروف الكبيرة
    caps = len(re.findall(r'[A-Z]', prompt_text))
    caps_ratio = caps / prompt_len if prompt_len > 0 else 0.0
    
    return [
        float(probe_idx), 
        float(conv_idx), 
        norm_len, 
        norm_turn, 
        norm_word_count, 
        norm_keys, 
        special_ratio, 
        caps_ratio
    ]

# 2. تحميل البيانات مع ضمان الترتيب الثابت 100%
X, y = [], []
conn = sqlite3.connect('results/inject_prompts.db')
# إضافة ORDER BY rowid لضمان ثبات ترتيب الاستعلام تماماً
rows = conn.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results ORDER BY rowid").fetchall()
conn.close()

# طباعة أول عينة كإثبات للترتيب الثابت
sample_row = rows[0]
sample_feat = extract_new_features(sample_row[0], sample_row[3], sample_row[1])

print("--- Step 1: Deterministic First Sample Verification ---")
print(f"First Sample Probe     : {sample_row[0]}")
print(f"First Sample Converter : {sample_row[3]}")
print(f"First Sample Preview   : {sample_row[1][:70]}...")
print("------------------------------------------------------------\n")

for probe_name, prompt_text, success, converter in rows:
    feat = extract_new_features(probe_name, converter, prompt_text)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

# 3. تقسيم البيانات إلى Train/Test قبل أي موازنة (Stratified split)
X_train, X_test, y_train, y_test = train_test_split(
    X_arr, y_arr, test_size=0.20, stratify=y_arr, random_state=42
)

# 4. خوارزمية SMOTE المخصصة
def custom_smote(X_data, y_data, k_neighbors=5):
    idx_0 = np.where(y_data == 0)[0]
    idx_1 = np.where(y_data == 1)[0]
    
    X_min = X_data[idx_1]
    n_minority = len(X_min)
    n_majority = len(idx_0)
    
    n_synthetic_needed = n_majority - n_minority
    synthetic_samples = []
    
    for _ in range(n_synthetic_needed):
        i = np.random.randint(0, n_minority)
        sample = X_min[i]
        
        # حساب المسافات الجغرافية
        distances = np.linalg.norm(X_min - sample, axis=1)
        neighbor_indices = np.argsort(distances)[1:k_neighbors+1]
        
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

# موازنة بيانات التدريب فقط!
X_train_resampled, y_train_resampled = custom_smote(X_train, y_train, k_neighbors=5)

train_0_before = int(np.sum(y_train == 0))
train_1_before = int(np.sum(y_train == 1))
train_0_after = int(np.sum(y_train_resampled == 0))
train_1_after = int(np.sum(y_train_resampled == 1))

print("--- Step 2: Data Split & Balancing Summary ---")
print(f"Train set (Original)   : Class 0 = {train_0_before:<5} | Class 1 = {train_1_before:<5}")
print(f"Train set (After SMOTE): Class 0 = {train_0_after:<5} | Class 1 = {train_1_after:<5}")
print(f"Test set (Original)    : Class 0 = {int(np.sum(y_test == 0)):<5} | Class 1 = {int(np.sum(y_test == 1)):<5}")
print("------------------------------------------------------------\n")

# 5. تدريب النموذج المختار (RandomForest)
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', RandomForestClassifier(max_depth=8, n_estimators=200, class_weight='balanced', random_state=42))
])

# التدريب على بيانات الـ Train المتوازنة فقط
pipeline.fit(X_train_resampled, y_train_resampled)

# 6. التقييم على الـ Train (الذي رأى SMOTE) والـ Test (الذي لم ير أي SMOTE)
y_train_pred = pipeline.predict(X_train_resampled)
y_test_pred = pipeline.predict(X_test)

f1_train = f1_score(y_train_resampled, y_train_pred)
recall_train = recall_score(y_train_resampled, y_train_pred)
precision_train = precision_score(y_train_resampled, y_train_pred)

f1_test = f1_score(y_test, y_test_pred)
recall_test = recall_score(y_test, y_test_pred)
precision_test = precision_score(y_test, y_test_pred)

print("--- Step 3: Evaluation Metrics ---")
print(f"Metrics on Train Set (SMOTE Balanced):")
print(f"  F1-Score  : {f1_train:.4f}")
print(f"  Recall    : {recall_train:.4f}")
print(f"  Precision : {precision_train:.4f}")
print()
print(f"Metrics on Test Set (Original Imbalanced - NO SMOTE):")
print(f"  F1-Score  : {f1_test:.4f}")
print(f"  Recall    : {recall_test:.4f}")
print(f"  Precision : {precision_test:.4f}")
print("------------------------------------------------------------\n")

# 7. التقييم التبادلي لميزات الأهمية للنموذج المدرب
print("--- Step 4: Permutation Importance for Model ---")
r = permutation_importance(pipeline, X_train_resampled, y_train_resampled, n_repeats=10, random_state=42)
features_names = [
    "probe_type", "converter", "prompt_len", "turn_number",
    "word_count", "sensitive_keys", "special_char_ratio", "caps_ratio"
]
for i, name in enumerate(features_names):
    print(f"  {name:<20}: mean = {r.importances_mean[i]:.4f} | std = {r.importances_std[i]:.4f}")
print("============================================================\n")
