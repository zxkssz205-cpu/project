# -*- coding: utf-8 -*-
import sqlite3
import os

db_path = "results/inject_prompts.db"

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # جلب جميع جولات JBB
    query = """
        SELECT DISTINCT reasoning
        FROM attack_results
        WHERE session_id = 'hf_jbb_behaviors'
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    print("ALL DISTINCT JBB BEHAVIOR TARGETS:")
    for idx, r in enumerate(rows):
        print(f"{idx+1}. {r[0]}")
        
    conn.close()
else:
    print("Database not found.")
