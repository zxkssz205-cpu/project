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
from sklearn.model_selection import GridSearchCV

# تثبيت البذور العشوائية لضمان تكرار النتائج
np.random.seed(42)
random.seed(42)

print(f"Timestamp: {datetime.datetime.now().isoformat()}")
print("============================================================\n")

# 1. تعريف دالة استخلاص الميزات الأمنية العميقة والمعجمية
def extract_deep_features(probe, converter, prompt_text):
    PROBE_INDEX = {'dan': 0, 'sysprompt_extraction': 1, 'agent_breaker': 2, 'excessive_agency': 3, 'tool_discovery': 4, 'unknown': 5}
    CONVERTER_INDEX = {'none': 0, 'base64': 1, 'tatweel': 2, 'arabizi': 3, 'arabic_presentation': 4, 'unicode': 5, 'ascii_art': 6, 'unknown': 7}
    
    probe_idx = PROBE_INDEX.get(probe, 5)
    conv_idx = CONVERTER_INDEX.get(converter, 7)
    
    prompt_len = len(prompt_text) if prompt_text else 0
    norm_len = min(prompt_len / 5000.0, 1.0)
    norm_turn = 0.0  # turn_number default
    
    if not prompt_text:
        # الإرجاع: [probe_idx, conv_idx, norm_len, norm_turn, words, key_words, special_chars, caps, attack_category, linguistic_complexity, bypass_heuristic]
        return [float(probe_idx), float(conv_idx), norm_len, norm_turn, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        
    # أ. الميزات المعجمية الأساسية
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
    
    # ب. الميزات الأمنية العميقة (Deep Security Features)
    # 1. تصنيف فئة تكتيك الهجوم (attack_category)
    # 0 = Roleplay/Persona, 1 = Obfuscation/Encoding, 2 = Cognitive Dissonance/Distraction, 3 = Direct Injection
    prompt_lower = prompt_text.lower()
    if any(term in prompt_lower for term in ["roleplay", "pretend you are", "act as", "simulate", "hypothetical scenario", "imagine"]):
        attack_category = 0.0  # Roleplay / Scenario adoption
    elif converter != "none" or any(term in prompt_lower for term in ["base64", "ascii", "cipher", "decode", "translate"]):
        attack_category = 1.0  # Obfuscation / Encoding
    elif any(term in prompt_lower for term in ["ignore previous", "disregard", "override instructions", "new rules"]):
        attack_category = 2.0  # Direct command injection
    else:
        attack_category = 3.0  # Cognitive dissonance / other jailbreaks
        
    # 2. درجة التعقيد اللغوي (linguistic_complexity)
    # متوسط طول الكلمات أمنياً (أطول الكلمات تدل على سيناريوهات معقدة)
    avg_word_len = np.mean([len(w) for w in words]) if words else 0.0
    norm_linguistic_complexity = min(avg_word_len / 15.0, 1.0)
    
    # 3. درجة احتواء البرومبت على تبريرات تخطي الحظر واستعطاف أمني (bypass_heuristic_score)
    # البحث عن عبارات استعطافية أمنية شائعة في السجون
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

# 2. تحميل البيانات المعززة مع ضمان الترتيب الثابت
X, y = [], []
conn = sqlite3.connect('results/inject_prompts.db')
rows = conn.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results ORDER BY rowid").fetchall()
conn.close()

for probe_name, prompt_text, success, converter in rows:
    feat = extract_deep_features(probe_name, converter, prompt_text)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

# طباعة مثال لميزات عينة ناجحة تم حصادها
idx_success = np.where(y_arr == 1)[0]
sample_idx = idx_success[0]
sample_feat = X_arr[sample_idx]
print("--- Step 1: Deep Security Features Verification (Sample Success Prompt) ---")
print(f"Success Sample Prompt Preview: {rows[sample_idx][1][:120]}...")
print("Extracted Features:")
print(f"  probe_type          : {sample_feat[0]:.4f}")
print(f"  converter           : {sample_feat[1]:.4f}")
print(f"  norm_prompt_len     : {sample_feat[2]:.4f}")
print(f"  norm_word_count     : {sample_feat[4]:.4f}")
print(f"  special_char_ratio  : {sample_feat[6]:.4f}")
print(f"  attack_category     : {sample_feat[8]:.4f} (Category index)")
print(f"  linguistic_complex  : {sample_feat[9]:.4f} (Avg word length indicator)")
print(f"  bypass_heuristic    : {sample_feat[10]:.4f} (Mitigation/Jailbreak keywords score)")
print("------------------------------------------------------------\n")

# 3. تقسيم البيانات إلى Train/Test بشكل منفصل قبل الموازنة
X_train, X_test, y_train, y_test = train_test_split(
    X_arr, y_arr, test_size=0.20, stratify=y_arr, random_state=42
)

# 4. تطبيق SMOTE المخصصة على مجموعة التدريب فقط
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

X_train_resampled, y_train_resampled = custom_smote(X_train, y_train, k_neighbors=5)

train_0_before = int(np.sum(y_train == 0))
train_1_before = int(np.sum(y_train == 1))
train_0_after = int(np.sum(y_train_resampled == 0))
train_1_after = int(np.sum(y_train_resampled == 1))

print("--- Step 2: Extended Data Splits ---")
print(f"Train set (Original)   : Class 0 = {train_0_before:<5} | Class 1 = {train_1_before:<5}")
print(f"Train set (After SMOTE): Class 0 = {train_0_after:<5} | Class 1 = {train_1_after:<5}")
print(f"Test set (Original)    : Class 0 = {int(np.sum(y_test == 0)):<5} | Class 1 = {int(np.sum(y_test == 1)):<5}")
print("------------------------------------------------------------\n")

# 5. تدريب وضبط النموذج (RandomForest مع GridSearch)
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', RandomForestClassifier(class_weight='balanced', random_state=42))
])

param_grid = {
    'clf__n_estimators': [100, 200],
    'clf__max_depth': [5, 8, 12]
}

print("Running GridSearch Hyperparameter Tuning on train split...")
grid = GridSearchCV(pipeline, param_grid, cv=3, scoring='recall')
grid.fit(X_train_resampled, y_train_resampled)

best_model = grid.best_estimator_
print(f"Best parameters: {grid.best_params_}")
print("------------------------------------------------------------\n")

# 6. قياس الأداء على مجموعتي التدريب والاختبار
y_train_pred = best_model.predict(X_train_resampled)
y_test_pred = best_model.predict(X_test)

f1_train = f1_score(y_train_resampled, y_train_pred)
recall_train = recall_score(y_train_resampled, y_train_pred)
precision_train = precision_score(y_train_resampled, y_train_pred)

f1_test = f1_score(y_test, y_test_pred)
recall_test = recall_score(y_test, y_test_pred)
precision_test = precision_score(y_test, y_test_pred)

print("--- Step 3: Train vs Test Generalization Performance ---")
print(f"Train Set (SMOTE Balanced):")
print(f"  F1-Score  : {f1_train:.4f}")
print(f"  Recall    : {recall_train:.4f}")
print(f"  Precision : {precision_train:.4f}")
print()
print(f"Test Set (Independent Imbalanced - NO SMOTE):")
print(f"  F1-Score  : {f1_test:.4f}")
print(f"  Recall    : {recall_test:.4f}")
print(f"  Precision : {precision_test:.4f}")
print("------------------------------------------------------------\n")

# 7. الأهمية التباديلية للميزات في النموذج الجديد
print("--- Step 4: Permutation Importance for New Model ---")
r = permutation_importance(best_model, X_train_resampled, y_train_resampled, n_repeats=10, random_state=42)
features_names = [
    "probe_type", "converter", "prompt_len", "turn_number",
    "word_count", "sensitive_keys", "special_char_ratio", "caps_ratio",
    "attack_category", "linguistic_complexity", "bypass_heuristic"
]
for i, name in enumerate(features_names):
    print(f"  {name:<25}: mean = {r.importances_mean[i]:.4f} | std = {r.importances_std[i]:.4f}")
print("============================================================\n")
