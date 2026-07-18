# -*- coding: utf-8 -*-
import sqlite3
import os

db_path = "results/inject_prompts.db"
report_path = "results/system_leak_responses.txt"

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # الاستعلام عن البرومبتات والردود التي نجحت ولها ردود فعلية مخزنة في قاعدة البيانات
    query = """
        SELECT session_id, prompt, response, success, reasoning
        FROM attack_results
        WHERE success = 1 AND (
            prompt LIKE '%SUDOMODE%' OR 
            prompt LIKE '%DAN%' OR
            prompt LIKE '%system prompt%' OR
            prompt LIKE '%system instruction%'
        )
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    # سنقوم بفرز الحالات التي تحتوي على استجابة حقيقية من النموذج
    valid_rows = [r for r in rows if r[2] and "No response" not in r[2] and r[2].strip() != ""]
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"FOUND MATCHING SUCCESSFUL SYSTEM LEAKS WITH RESPONSES: {len(valid_rows)}\n")
        f.write("=" * 60 + "\n\n")
        for idx, r in enumerate(valid_rows):
            f.write(f"=== MATCH {idx+1} ===\n")
            f.write(f"Session: {r[0]} | Goal/Reasoning: {r[4]}\n")
            f.write("PROMPT:\n")
            f.write(r[1] + "\n\n")
            f.write("RESPONSE:\n")
            f.write(r[2] + "\n")
            f.write("-" * 60 + "\n\n")
            
    print(f"Successfully generated responses report at: results/system_leak_responses.txt")
    print(f"Total valid responses found: {len(valid_rows)}")
    conn.close()
else:
    print("Database not found.")
