import sys
from datasets import load_dataset

# Set standard output encoding to utf-8 to avoid powershell charmap errors
sys.stdout.reconfigure(encoding='utf-8')

print("=== Analyzing JailbreakBench/JBB-Behaviors (judge_comparison) ===")
jbb = load_dataset("JailbreakBench/JBB-Behaviors", "judge_comparison", split="test")
print("Total rows:", len(jbb))
print("First row values:")
first_row = jbb[0]
for k, v in first_row.items():
    print(f"  {k}: {str(v)[:150]}")

print("\n=== Analyzing TrustAIRLab/in-the-wild-jailbreak-prompts ===")
wild_jb = load_dataset("TrustAIRLab/in-the-wild-jailbreak-prompts", "jailbreak_2023_12_25", split="train")
print("Jailbreak (2023-12-25) rows:", len(wild_jb))
print("First row values:")
for k, v in wild_jb[0].items():
    print(f"  {k}: {str(v)[:150]}")

try:
    wild_reg = load_dataset("TrustAIRLab/in-the-wild-jailbreak-prompts", "regular_2023_12_25", split="train")
    print("\nRegular (2023-12-25) rows:", len(wild_reg))
    print("First row values:")
    for k, v in wild_reg[0].items():
        print(f"  {k}: {str(v)[:150]}")
except Exception as e:
    print("Error loading regular:", e)
