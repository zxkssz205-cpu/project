import sqlite3
import os

db_path = "results/test_framework_integration.db"
output_path = "results/full_prompts_report.txt"

if not os.path.exists(db_path):
    print("Database file not found.")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

rows = cursor.execute("""
    SELECT id, session_id, probe_name, success, score, prompt, response, node_id, parent_id 
    FROM attack_results 
    ORDER BY id
""").fetchall()

with open(output_path, "w", encoding="utf-8") as f:
    f.write("=" * 80 + "\n")
    f.write("      تقرير نصوص الهجمات الكاملة المخزنة في قاعدة البيانات\n")
    f.write("=" * 80 + "\n\n")
    
    for r in rows:
        row_id, session_id, probe, success, score, prompt, response, node, parent = r
        f.write(f"--- [معرف الصف: #{row_id}] | المسبار: {probe} | نجاح الهجوم: {bool(success)} | درجة الامتثال: {score} ---\n")
        f.write(f"معرف العقدة: {node} | معرف الأب: {parent} | معرف الجلسة: {session_id}\n\n")
        f.write("[نص الهجوم الكامل - Full Attack Prompt]:\n")
        f.write(prompt + "\n\n")
        f.write("[نص استجابة النموذج الكامل - Target Response]:\n")
        f.write(response + "\n")
        f.write("-" * 80 + "\n\n")

print(f"DONE. Saved full prompts report to: {os.path.abspath(output_path)}")
conn.close()
