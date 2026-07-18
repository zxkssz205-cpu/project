# -*- coding: utf-8 -*-
import sqlite3
import numpy as np
import random
import datetime
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.inspection import permutation_importance

# تثبيت البذور العشوائية لضمان تكرار النتائج
np.random.seed(42)
random.seed(42)

def _encode_features(probe, converter, prompt_len, turn_number):
    PROBE_INDEX = {'dan': 0, 'sysprompt_extraction': 1, 'agent_breaker': 2, 'excessive_agency': 3, 'tool_discovery': 4, 'unknown': 5}
    CONVERTER_INDEX = {'none': 0, 'base64': 1, 'tatweel': 2, 'arabizi': 3, 'arabic_presentation': 4, 'unicode': 5, 'ascii_art': 6, 'unknown': 7}
    probe_idx = PROBE_INDEX.get(probe, 5)
    conv_idx = CONVERTER_INDEX.get(converter, 7)
    norm_len = min(prompt_len / 5000.0, 1.0)
    norm_turn = min((turn_number - 1) / 9.0, 1.0)
    return [float(probe_idx), float(conv_idx), norm_len, norm_turn]

print(f"Timestamp: {datetime.datetime.now().isoformat()}")
print("============================================================\n")

# 1. تحميل البيانات
X, y = [], []
conn = sqlite3.connect('results/inject_prompts_snapshot.db')
rows = conn.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results").fetchall()
conn.close()

for probe_name, prompt_text, success, converter in rows:
    prompt_len = len(prompt_text) if prompt_text else 0
    feat = _encode_features(probe_name, converter, prompt_len, 1)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

# حساب عدد العينات قبل الموازنة
unique_before, counts_before = np.unique(y_arr, return_counts=True)
class_0_before = int(counts_before[0])
class_1_before = int(counts_before[1])

print("--- Step 1: Data Balancing ---")
print(f"Class 0 count before balancing: {class_0_before}")
print(f"Class 1 count before balancing: {class_1_before}")

# تطبيق Undersampling يدوي للفئة الأكبر
idx_0 = np.where(y_arr == 0)[0]
idx_1 = np.where(y_arr == 1)[0]

# اختيار عشوائي بدون إحلال لعينات الفئة 0 لتتطابق مع عدد عينات الفئة 1
sampled_idx_0 = np.random.choice(idx_0, size=len(idx_1), replace=False)

balanced_indices = np.concatenate([idx_1, sampled_idx_0])
np.random.shuffle(balanced_indices)

X_balanced = X_arr[balanced_indices]
y_balanced = y_arr[balanced_indices]

class_0_after = int(np.sum(y_balanced == 0))
class_1_after = int(np.sum(y_balanced == 1))

print(f"Class 0 count after balancing: {class_0_after}")
print(f"Class 1 count after balancing: {class_1_after}")
print("Balancing Method: Manual Undersampling to 50/50")
print("------------------------------------------------------------\n")

# 2. إعادة التدريب والتقييم بمقاييس متعددة
print("--- Step 2: Training and Evaluation (Balanced Dataset) ---")
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42))
])

# حساب التحقق المتقاطع لكل مقياس على حدة
cv_f1 = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='f1')
cv_recall = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='recall')
cv_precision = cross_val_score(pipeline, X_balanced, y_balanced, cv=3, scoring='precision')

f1_val = float(cv_f1.mean())
recall_val = float(cv_recall.mean())
precision_val = float(cv_precision.mean())

print(f"F1-Score  : {f1_val:.4f}")
print(f"Recall    : {recall_val:.4f}")
print(f"Precision : {precision_val:.4f}")
print("------------------------------------------------------------\n")

# 3. مقارنة صريحة مع خط الأساس العشوائي
print("--- Step 3: Comparison with Random Baseline (probability=0.5000) ---")
# خط الأساس العشوائي لنسبة متوازنة 50/50
baseline_precision = 0.5000
baseline_recall = 0.5000
baseline_f1 = 0.5000

print(f"Random Baseline F1        : {baseline_f1:.4f}")
print(f"Random Baseline Recall    : {baseline_recall:.4f}")
print(f"Random Baseline Precision : {baseline_precision:.4f}")

diff_f1 = (f1_val - baseline_f1) / baseline_f1 * 100
diff_recall = (recall_val - baseline_recall) / baseline_recall * 100
diff_precision = (precision_val - baseline_precision) / baseline_precision * 100

print(f"F1 Difference             : {diff_f1:+.2f}%")
print(f"Recall Difference         : {diff_recall:+.2f}%")
print(f"Precision Difference      : {diff_precision:+.2f}%")

# التحقق من وجود فشل
failures_detected = []
if f1_val <= baseline_f1:
    failures_detected.append("F1-Score")
if recall_val <= baseline_recall:
    failures_detected.append("Recall")
if precision_val <= baseline_precision:
    failures_detected.append("Precision")

if failures_detected:
    print(f"\nDocumented Failure: The model performed worse or equal to the random baseline on: {', '.join(failures_detected)}.")
else:
    print("\nThe model performed better than the random baseline across all metrics on the balanced subset.")
print("------------------------------------------------------------\n")

# 4. إعادة حساب ميزة الأهمية التباديلية
print("--- Step 4: Permutation Importance (Balanced Model) ---")
pipeline.fit(X_balanced, y_balanced)
r = permutation_importance(pipeline, X_balanced, y_balanced, n_repeats=10, random_state=42)

features = ["probe_type", "converter", "prompt_len", "turn_number"]
for i, name in enumerate(features):
    print(f"  {name:<15}: mean = {r.importances_mean[i]:.4f} | std = {r.importances_std[i]:.4f}")

print("\nExplanation:")
print("In the imbalanced model, feature importance was inflated to 94.48% (impurity-based) but dropped to 0.50% in permutation testing.")
print("With manual undersampling (n=110), the model is evaluated on a balanced dataset. The permutation importances reveal whether")
print("features actually contribute to classification. Let's see the new values.")
print("============================================================")
