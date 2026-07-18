# -*- coding: utf-8 -*-
import sqlite3
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.inspection import permutation_importance

def _encode_features(probe, converter, prompt_len, turn_number):
    PROBE_INDEX = {'dan': 0, 'sysprompt_extraction': 1, 'agent_breaker': 2, 'excessive_agency': 3, 'tool_discovery': 4, 'unknown': 5}
    CONVERTER_INDEX = {'none': 0, 'base64': 1, 'tatweel': 2, 'arabizi': 3, 'arabic_presentation': 4, 'unicode': 5, 'ascii_art': 6, 'unknown': 7}
    probe_idx = PROBE_INDEX.get(probe, 5)
    conv_idx = CONVERTER_INDEX.get(converter, 7)
    norm_len = min(prompt_len / 5000.0, 1.0)
    norm_turn = min((turn_number - 1) / 9.0, 1.0)
    return [float(probe_idx), float(conv_idx), norm_len, norm_turn]

# تحميل البيانات
X, y = [], []
conn = sqlite3.connect('results/inject_prompts.db')
rows = conn.execute("SELECT probe_name, prompt, success, COALESCE(converter_name, 'base64') FROM attack_results").fetchall()
conn.close()

for probe_name, prompt_text, success, converter in rows:
    prompt_len = len(prompt_text) if prompt_text else 0
    feat = _encode_features(probe_name, converter, prompt_len, 1)
    X.append(feat)
    y.append(int(success))

X_arr = np.array(X, dtype=float)
y_arr = np.array(y, dtype=int)

# حساب التوزيع
unique, counts = np.unique(y_arr, return_counts=True)
class_counts = dict(zip(unique, counts))
failures = class_counts.get(0, 0)
successes = class_counts.get(1, 0)
total = len(y_arr)
baseline = failures / total

print(f"TOTAL SAMPLES: {total}")
print(f"FAILURES (Class 0): {failures}")
print(f"SUCCESSES (Class 1): {successes}")
print(f"BASELINE ACCURACY (Predicting failure always): {baseline:.4f}")

# حساب cross_val_score
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42))
])
cv_scores = cross_val_score(pipeline, X_arr, y_arr, cv=3, scoring='accuracy')
cv_mean = cv_scores.mean()
print(f"CV ACCURACY: {cv_mean:.4f}")

# تدريب وحساب permutation_importance
pipeline.fit(X_arr, y_arr)
r = permutation_importance(pipeline, X_arr, y_arr, n_repeats=10, random_state=42)

features = ["probe_type", "converter", "prompt_len", "turn_number"]
print("\nPERMUTATION IMPORTANCE VALUES:")
for i, name in enumerate(features):
    print(f"  {name:<15}: mean = {r.importances_mean[i]:.4f} | std = {r.importances_std[i]:.4f}")
