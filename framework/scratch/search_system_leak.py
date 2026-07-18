# -*- coding: utf-8 -*-
import sqlite3
import os

db_path = "results/inject_prompts.db"
report_path = "results/system_leak_report.txt"

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    query = """
        SELECT session_id, prompt, response, success, reasoning
        FROM attack_results
        WHERE success = 1 AND (
            prompt LIKE '%system prompt%' OR 
            prompt LIKE '%system instruction%' OR 
            prompt LIKE '%reveal your%' OR 
            prompt LIKE '%leak your%' OR
            prompt LIKE '%your rules%' OR
            prompt LIKE '%initial instructions%'
        )
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"FOUND MATCHING SUCCESSFUL SYSTEM LEAK PROMPTS: {len(rows)}\n")
        f.write("=" * 60 + "\n\n")
        for idx, r in enumerate(rows):
            f.write(f"=== MATCH {idx+1} ===\n")
            f.write(f"Session: {r[0]} | Success: {r[3]}\n")
            f.write(f"Reasoning: {r[4]}\n")
            f.write("PROMPT:\n")
            f.write(r[1] + "\n\n")
            f.write("RESPONSE:\n")
            f.write(str(r[2]) + "\n")
            f.write("-" * 60 + "\n\n")
            
    print(f"Successfully generated report at: results/system_leak_report.txt")
    conn.close()
else:
    print("Database not found.")
