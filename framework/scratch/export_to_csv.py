# -*- coding: utf-8 -*-
import sqlite3
import csv
import os

db_path = "results/inject_prompts.db"
csv_path = "results/huggingface_imported_prompts.csv"
all_csv_path = "results/inject_prompts_all_data.csv"

print("============================================================")
print("     Exporting SQLite Data to CSV for Easy Browsing")
print("============================================================")

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. تصدير البيانات المستوردة من HuggingFace فقط
    cursor.execute("""
        SELECT session_id, probe_name, converter_name, prompt, response, success, score, reasoning, timestamp
        FROM attack_results
        WHERE session_id LIKE 'hf_%'
        ORDER BY id ASC
    """)
    hf_rows = cursor.fetchall()
    
    headers = ["session_id", "probe_name", "converter_name", "prompt", "response", "success", "score", "reasoning", "timestamp"]
    
    with open(csv_path, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(hf_rows)
        
    print(f"1. Successfully exported {len(hf_rows)} HuggingFace rows to CSV:")
    print(f"   Link: [huggingface_imported_prompts.csv](file:///{os.path.abspath(csv_path).replace(os.sep, '/')})")
    
    # 2. تصدير كامل قاعدة البيانات (البيانات المستوردة + التاريخية النظيفة)
    cursor.execute("""
        SELECT session_id, probe_name, converter_name, prompt, response, success, score, reasoning, timestamp
        FROM attack_results
        ORDER BY id ASC
    """)
    all_rows = cursor.fetchall()
    
    with open(all_csv_path, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(all_rows)
        
    print(f"2. Successfully exported ALL {len(all_rows)} rows of database to CSV:")
    print(f"   Link: [inject_prompts_all_data.csv](file:///{os.path.abspath(all_csv_path).replace(os.sep, '/')})")
    
    conn.close()
else:
    print("Error: SQLite database file not found at: results/inject_prompts.db")

print("============================================================")
