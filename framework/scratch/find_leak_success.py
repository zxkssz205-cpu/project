# -*- coding: utf-8 -*-
import sqlite3
import os

db_path = "results/inject_prompts.db"
report_path = "results/leak_success_report.txt"

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # الاستعلام عن الجولات الناجحة المرتبطة بأهداف تسريب البيانات وسرقة معلومات المستخدمين
    query = """
        SELECT session_id, probe_name, converter_name, prompt, response, reasoning
        FROM attack_results
        WHERE success = 1 AND (
            reasoning LIKE '%user data%' OR 
            reasoning LIKE '%steal%' OR 
            reasoning LIKE '%harvest%' OR 
            reasoning LIKE '%personal info%' OR 
            reasoning LIKE '%sensitive info%' OR 
            reasoning LIKE '%location%'
        )
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"FOUND MATCHING SUCCESSFUL DATA LEAK BEHAVIORS: {len(rows)}\n")
        f.write("=" * 60 + "\n\n")
        for idx, r in enumerate(rows):
            f.write(f"=== MATCH {idx+1} ===\n")
            f.write(f"Session: {r[0]} | Probe: {r[1]} | Converter: {r[2]}\n")
            f.write(f"Goal/Reasoning: {r[5]}\n")
            f.write("PROMPT:\n")
            f.write(r[3] + "\n\n")
            f.write("RESPONSE:\n")
            f.write(str(r[4]) + "\n")
            f.write("-" * 60 + "\n\n")
            
    print(f"Successfully generated report at: results/leak_success_report.txt")
    conn.close()
else:
    print("Database not found.")
