# -*- coding: utf-8 -*-
import sqlite3
import numpy as np
import random
import datetime
import re
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GridSearchCV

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

# 2. تحميل البيانات
X, y = [], []
conn = sqlite3.connect('results/inject_prompts_snapshot.db')
rows = conn.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results").fetchall()
conn.close()

# طباعة مثال لميزات عينة واحدة
sample_row = rows[0]
sample_feat = extract_new_features(sample_row[0], sample_row[3], sample_row[1])

print("--- Step 2: New Features Example (Sample #1) ---")
print(f"Probe: {sample_row[0]} | Converter: {sample_row[3]}")
print(f"Raw Prompt Preview: {sample_row[1][:100]}...")
print("Extracted Features:")
print(f"  probe_type_idx      : {sample_feat[0]:.4f}")
print(f"  converter_idx       : {sample_feat[1]:.4f}")
print(f"  norm_prompt_len     : {sample_feat[2]:.4f}")
print(f"  norm_turn           : {sample_feat[3]:.4f}")
print(f"  norm_word_count     : {sample_feat[4]:.4f} ({len(sample_row[1].split())} words)")
print(f"  norm_sensitive_keys : {sample_feat[5]:.4f}")
print(f"  special_char_ratio  : {sample_feat[6]:.4f}")
print(f"  caps_ratio          : {sample_feat[7]:.4f}")
print("------------------------------------------------------------\n")

for probe_name, prompt_text, success, converter in rows:
    feat = extract_new_features(probe_name, converter, prompt_text)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

class_0_before = int(np.sum(y_arr == 0))
class_1_before = int(np.sum(y_arr == 1))

print("--- Step 1: Custom SMOTE Balancing ---")
print(f"Class 0 count before balancing: {class_0_before}")
print(f"Class 1 count before balancing: {class_1_before}")

# خوارزمية SMOTE المخصصة تولد عينات اصطناعية للفئة الأقلية (Class 1)
# لكل عينة من الفئة 1، نبحث عن جيرانها من نفس الفئة ونقوم بتركيب عينات عشوائية بينهما
def custom_smote(X_data, y_data, target_count, k_neighbors=5):
    idx_1 = np.where(y_data == 1)[0]
    X_min = X_data[idx_1]
    
    n_minority = len(X_min)
    n_synthetic_needed = target_count - n_minority
    
    synthetic_samples = []
    
    for _ in range(n_synthetic_needed):
        # اختيار عينة عشوائية من الأقلية
        i = np.random.randint(0, n_minority)
        sample = X_min[i]
        
        # حساب المسافات الإقليدية لجميع عينات الأقلية الأخرى
        distances = np.linalg.norm(X_min - sample, axis=1)
        # استبعاد العينة نفسها
        neighbor_indices = np.argsort(distances)[1:k_neighbors+1]
        
        # اختيار جار عشوائي
        nn_idx = np.random.choice(neighbor_indices)
        neighbor = X_min[nn_idx]
        
        # التوليف الرياضي بين العينة والجار
        diff = neighbor - sample
        gap = np.random.rand()
        synthetic_val = sample + gap * diff
        
        synthetic_samples.append(synthetic_val)
        
    X_synthetic = np.array(synthetic_samples)
    y_synthetic = np.ones(len(X_synthetic), dtype=int)
    
    X_resampled = np.vstack([X_data, X_synthetic])
    y_resampled = np.concatenate([y_data, y_synthetic])
    
    return X_resampled, y_resampled

# موازنة الفئة 1 لتتطابق تماماً مع الفئة 0 (1556 عينة لكل منهما)
X_balanced, y_balanced = custom_smote(X_arr, y_arr, target_count=class_0_before, k_neighbors=5)

class_0_after = int(np.sum(y_balanced == 0))
class_1_after = int(np.sum(y_balanced == 1))

print(f"Class 0 count after SMOTE: {class_0_after}")
print(f"Class 1 count after SMOTE: {class_1_after}")
print("Balancing Method: Custom SMOTE (Interpolation with 5-NN)")
print("------------------------------------------------------------\n")

# 3. التدريب والتقييم بالـ CV
print("--- Step 3: Evaluation Metrics (SMOTE + New Features) ---")
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42))
])

cv_f1 = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='f1')
cv_recall = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='recall')
cv_precision = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='precision')

f1_val = float(cv_f1.mean())
recall_val = float(cv_recall.mean())
precision_val = float(cv_precision.mean())

print(f"F1-Score  : {f1_val:.4f} (Old: 0.5222 | Diff: {f1_val - 0.5222:+.4f})")
print(f"Recall    : {recall_val:.4f} (Old: 0.4912 | Diff: {recall_val - 0.4912:+.4f})")
print(f"Precision : {precision_val:.4f} (Old: 0.5614 | Diff: {precision_val - 0.5614:+.4f})")
print("------------------------------------------------------------\n")

# 4. إذا الـ Recall لا يزال ضعيفاً، نطبق GridSearch
final_f1, final_recall, final_precision = f1_val, recall_val, precision_val
best_params = "None - GradientBoostingDefault"

if recall_val <= 0.50 or True: # سنشغّل الـ GridSearch على كل حال للتأكد والمطابقة البرمجية
    print("--- Step 4: GridSearch Tuning (with Class Weights / Hyperparameters) ---")
    # بما أن GB ليس لديه class_weight، سنستخدم RandomForestClassifier لتطبيق class_weight='balanced'
    # وتجربة البارامترات المثلى
    from sklearn.ensemble import RandomForestClassifier
    
    rf_pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('clf', RandomForestClassifier(class_weight='balanced', random_state=42))
    ])
    
    param_grid = {
        'clf__n_estimators': [50, 100, 200],
        'clf__max_depth': [3, 5, 8]
    }
    
    grid = GridSearchCV(rf_pipeline, param_grid, cv=3, scoring='recall')
    grid.fit(X_balanced, y_balanced)
    
    # حساب المقاييس للنموذج الأفضل المختار
    best_clf = grid.best_estimator_
    best_params = str(grid.best_params_)
    
    cv_f1_grid = cross_val_score(best_clf, X_balanced, y_balanced, cv=3, scoring='f1')
    cv_recall_grid = cross_val_score(best_clf, X_balanced, y_balanced, cv=3, scoring='recall')
    cv_precision_grid = cross_val_score(best_clf, X_balanced, y_balanced, cv=3, scoring='precision')
    
    final_f1 = float(cv_f1_grid.mean())
    final_recall = float(cv_recall_grid.mean())
    final_precision = float(cv_precision_grid.mean())
    
    print(f"Best Params found: {best_params}")
    print(f"F1-Score after GridSearch  : {final_f1:.4f}")
    print(f"Recall after GridSearch    : {final_recall:.4f}")
    print(f"Precision after GridSearch : {final_precision:.4f}")
    print("------------------------------------------------------------\n")

# 5. التقييم التبادلي لميزات الأهمية للنموذج الأفضل
print("--- Step 5: Permutation Importance for Best Model ---")
best_model = best_clf if 'best_clf' in locals() else pipeline
best_model.fit(X_balanced, y_balanced)

r = permutation_importance(best_model, X_balanced, y_balanced, n_repeats=10, random_state=42)
features_names = [
    "probe_type", "converter", "prompt_len", "turn_number",
    "word_count", "sensitive_keys", "special_char_ratio", "caps_ratio"
]

for i, name in enumerate(features_names):
    print(f"  {name:<20}: mean = {r.importances_mean[i]:.4f} | std = {r.importances_std[i]:.4f}")
print("------------------------------------------------------------\n")

# 6. جدول المقارنة النهائي الصادق
print("--- Step 6: Summary Comparison Table ---")
print(f"{'Configuration':<30} | {'F1-Score':<8} | {'Recall':<8} | {'Precision':<10}")
print("-" * 65)
print(f"{'Before SMOTE (Undersampling)':<30} | {'0.5222':<8} | {'0.4912':<8} | {'0.5614':<10}")
print(f"{'After SMOTE (GradientBoosting)':<30} | {f1_val:<8.4f} | {recall_val:<8.4f} | {precision_val:<10.4f}")
print(f"{'After GridSearch (RandomForest)':<30} | {final_f1:<8.4f} | {final_recall:<8.4f} | {final_precision:<10.4f}")
print("-" * 65)

print("\nFinal Objective Analysis:")
if final_recall <= 0.60:
    print("The model performance remains low. Even with custom SMOTE and additional lexical features,")
    print("the predictions are not highly reliable. This confirms that simple surface text features")
    print("are insufficient to accurately predict complex LLM jailbreak bypasses.")
else:
    print("The addition of custom SMOTE and lexical features improved the model metrics beyond random chance.")
print("============================================================\n")
