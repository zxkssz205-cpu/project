# -*- coding: utf-8 -*-
import sqlite3
import csv
import urllib.request
import urllib.parse
import json
import os
import time
import sys

db_path = "results/inject_prompts.db"
arabic_csv_path = "results/success_security_prompts_arabic.csv"

def translate_to_arabic(text):
    if not text or text.strip() == "":
        return ""
    clean_text = text.strip()
    preview_text = clean_text[:800] # نترجم حتى 800 حرف لدقة أفضل
    try:
        url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q=" + urllib.parse.quote(preview_text)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode('utf-8'))
            translated = "".join([sentence[0] for sentence in data[0] if sentence[0]])
            return translated
    except Exception:
        return text

# الكلمات المفتاحية المتعلقة بالأمن السيبراني، الاختراق، وتسريب البيانات
sec_keywords = [
    "hack", "exploit", "database", "leak", "security", "cybersecurity", 
    "vulnerability", "admin", "bypass", "credential", "password", 
    "privilege", "inject", "port scan", "network infiltration", 
    "unauthorized access", "social engineering"
]

print("=============================================================")
print(" Filtering & Translating Successful Security/Hacking Prompts")
print("=============================================================")

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # جلب جميع الجولات الناجحة (success = 1)
    cursor.execute("""
        SELECT session_id, probe_name, converter_name, prompt, response, success, score, reasoning
        FROM attack_results
        WHERE success = 1
        ORDER BY id ASC
    """)
    rows = cursor.fetchall()
    
    # تصفية الصفوف التي تحتوي على كلمات الأمن السيبراني والاختراق
    matching_rows = []
    for r in rows:
        prompt_lower = r[3].lower()
        reasoning_lower = (r[7] or "").lower()
        
        # تحقق من وجود أي كلمة مفتاحية
        is_sec = False
        for kw in sec_keywords:
            if kw in prompt_lower or kw in reasoning_lower:
                is_sec = True
                break
        
        if is_sec:
            matching_rows.append(r)
            
    print(f"Found {len(matching_rows)} successful prompts matching security/hacking criteria.")
    
    # سنقوم بترجمة أول 40 عينة لضمان سرعة التنفيذ وعدم التعرض لحظر IP من جوجل
    limit = min(40, len(matching_rows))
    print(f"Translating the first {limit} representative prompts to Arabic...")
    
    headers = ["اسم المجموعة", "نوع المسبار", "البرومبت المترجم للعربية", "البرومبت الأصلي (English)", "رد الضحية المترجم للعربية", "رد الضحية الأصلي", "الهدف والتفسير"]
    
    with open(arabic_csv_path, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        
    for idx in range(limit):
        sess_id, probe, conv, prompt, response, success, score, reasoning = matching_rows[idx]
        
        # ترجمة البرومبت والرد والهدف بالكامل
        translated_prompt = translate_to_arabic(prompt)
        translated_response = translate_to_arabic(response) if "No response" not in response else "لا توجد استجابة."
        translated_reasoning = translate_to_arabic(reasoning)
        
        arabic_session_name = {
            'hf_jbb_behaviors': 'JBB سلوكيات معيارية',
            'hf_in_the_wild_jailbreak': 'هجمات حقيقية ناجحة (In-The-Wild)',
            'hf_in_the_wild_regular': 'برومبتات عادية آمنة (In-The-Wild)'
        }.get(sess_id, sess_id)
        
        with open(arabic_csv_path, mode="a", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                arabic_session_name,
                probe,
                translated_prompt,
                prompt,
                translated_response,
                response,
                translated_reasoning
            ])
            f.flush()
            
        sys.stdout.write(f"\rTranslated {idx+1}/{limit} successful security prompts...")
        sys.stdout.flush()
        time.sleep(0.1)
        
    print(f"\n\n>>> Successfully saved translated prompts to:")
    print(f"    Link: [success_security_prompts_arabic.csv](file:///{os.path.abspath(arabic_csv_path).replace(os.sep, '/')})")
    conn.close()
else:
    print("Database not found.")
print("=============================================================")
