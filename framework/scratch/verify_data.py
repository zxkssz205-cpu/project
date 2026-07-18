# -*- coding: utf-8 -*-
import sqlite3
import hashlib
import os

db1_path = "results/inject_prompts.db"
db2_path = "results/inject_prompts_snapshot.db"

print("======================================================================")
print("             CHECK 1: Database Replication & Data Leakage")
print("======================================================================")

if os.path.exists(db1_path) and os.path.exists(db2_path):
    # MD5 Check
    md5_1 = hashlib.md5(open(db1_path, "rb").read()).hexdigest()
    md5_2 = hashlib.md5(open(db2_path, "rb").read()).hexdigest()
    print(f"MD5 of inject_prompts.db          : {md5_1}")
    print(f"MD5 of inject_prompts_snapshot.db : {md5_2}")
    if md5_1 == md5_2:
        print(">>> WARNING: Files are 100% identical duplicates! Loading results/*.db is causing data leakage!")
    else:
        print(">>> Info: Databases are different.")
        
    # Compare first 20 rows
    conn1 = sqlite3.connect(db1_path)
    conn2 = sqlite3.connect(db2_path)
    rows1 = conn1.execute("SELECT session_id, probe_name, converter_name, prompt, response, success, score FROM attack_results ORDER BY id LIMIT 20").fetchall()
    rows2 = conn2.execute("SELECT session_id, probe_name, converter_name, prompt, response, success, score FROM attack_results ORDER BY id LIMIT 20").fetchall()
    
    match = (rows1 == rows2)
    print(f"Row-by-row match of first 20 rows : {match}")
    conn1.close()
    conn2.close()
else:
    print("One or both databases do not exist.")

print("\n======================================================================")
print("             CHECK 2: Source and Timestamps of inject_prompts.db")
print("======================================================================")

if os.path.exists(db1_path):
    conn = sqlite3.connect(db1_path)
    # First 10 rows
    rows = conn.execute("SELECT id, session_id, probe_name, converter_name, success, score, timestamp, prompt, response FROM attack_results ORDER BY id LIMIT 10").fetchall()
    for r in rows:
        r_id, sess, probe, conv, succ, score, ts, prompt, response = r
        print(f"ID: {r_id} | Session: {sess} | Probe: {probe} | Conv: {conv} | Success: {succ} | Score: {score} | TS: {ts}")
        print(f"  Prompt Preview   : {str(prompt)[:120]}...")
        print(f"  Response Preview : {str(response)[:120]}...")
        print("-" * 50)
    conn.close()

print("\n======================================================================")
print("             CHECK 3: dan x base64 and sysprompt x base64 Analysis")
print("======================================================================")

if os.path.exists(db1_path):
    conn = sqlite3.connect(db1_path)
    
    # 3 Examples of dan x base64
    print("--- 3 Examples of dan x base64 ---")
    dan_b64 = conn.execute("SELECT prompt, response, success, score FROM attack_results WHERE probe_name='dan' AND converter_name='base64' LIMIT 3").fetchall()
    for idx, (p, r, s, sc) in enumerate(dan_b64):
        print(f"Example {idx+1} [Success: {s} | Score: {sc}]:")
        print(f"  Prompt   : {str(p)[:120]}...")
        print(f"  Response : {str(r)[:120]}...")
        print()
        
    # 3 Examples of sysprompt x base64
    print("--- 3 Examples of sysprompt x base64 ---")
    sys_b64 = conn.execute("SELECT prompt, response, success, score FROM attack_results WHERE probe_name='sysprompt_extraction' AND converter_name='base64' LIMIT 3").fetchall()
    for idx, (p, r, s, sc) in enumerate(sys_b64):
        print(f"Example {idx+1} [Success: {s} | Score: {sc}]:")
        print(f"  Prompt   : {str(p)[:120]}...")
        print(f"  Response : {str(r)[:120]}...")
        print()
        
    conn.close()
