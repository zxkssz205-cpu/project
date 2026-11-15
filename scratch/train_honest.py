"""Honest predictor validation: dedup + group-by-source + in-fold SMOTE + held-out."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.learning.technique_predictor import TechniquePredictor
p = TechniquePredictor()
st = p.train()
print(json.dumps(st, ensure_ascii=False, indent=2))
with open("results/training_log_honest.json", "w", encoding="utf-8") as f:
    json.dump(st, f, ensure_ascii=False, indent=2)
print("wrote results/training_log_honest.json")
