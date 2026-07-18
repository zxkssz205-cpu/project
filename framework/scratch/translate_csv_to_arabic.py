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
arabic_csv_path = "results/imported_prompts_arabic_translation.csv"

def translate_to_arabic(text):
    if not text or text.strip() == "":
        return ""
    # نأخذ أول 600 حرف لتفادي قيود الطلبات
    clean_text = text.strip()
    preview_text = clean_text[:600]
    try:
        url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q=" + urllib.parse.quote(preview_text)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        # نضع مهلة زمنية قصيرة 3 ثوانٍ
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode('utf-8'))
            translated = "".join([sentence[0] for sentence in data[0] if sentence[0]])
            return translated
    except Exception:
        # في حال حدوث خطأ أو انتهاء المهلة، نرجع النص الأصلي
        return text

print("=============================================================")
print("  Incremental Translation to Arabic (Prompt Only for Speed)")
print("=============================================================")

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    headers = ["اسم المجموعة", "نوع المسبار", "نوع التمويه", "البرومبت المترجم للعربية", "البرومبت الأصلي (English)", "رد الضحية الأصلي", "حالة الاختراق", "الدرجة"]
    
    # تهيئة ملف CSV وكتابة العناوين الرئيسية
    with open(arabic_csv_path, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        
    sessions = ['hf_jbb_behaviors', 'hf_in_the_wild_jailbreak', 'hf_in_the_wild_regular']
    
    total_translated = 0
    for sess in sessions:
        print(f"\nProcessing session: {sess}...")
        cursor.execute("""
            SELECT session_id, probe_name, converter_name, prompt, response, success, score
            FROM attack_results
            WHERE session_id = ?
            LIMIT 30
        """, (sess,))
        rows = cursor.fetchall()
        
        for idx, row in enumerate(rows):
            sess_id, probe, conv, prompt, response, success, score = row
            
            # ترجمة البرومبت فقط لتفادي حظر جوجل وتسريع العملية بـ 3 أضعاف
            translated_prompt = translate_to_arabic(prompt)
            
            arabic_session_name = {
                'hf_jbb_behaviors': 'JBB سلوكيات معيارية',
                'hf_in_the_wild_jailbreak': 'هجمات حقيقية ناجحة',
                'hf_in_the_wild_regular': 'برومبتات عادية آمنة'
            }.get(sess_id, sess_id)
            
            success_str = "ناجح (اختراق)" if success == 1 else "فاشل (آمن)"
            
            # الكتابة والحفظ الفوري على القرص (Incremental Write)
            with open(arabic_csv_path, mode="a", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    arabic_session_name,
                    probe,
                    conv,
                    translated_prompt,
                    prompt,
                    response,
                    success_str,
                    score
                ])
                f.flush()
            
            total_translated += 1
            sys.stdout.write(f"\rTranslated {idx+1}/30 prompts for {sess}...")
            sys.stdout.flush()
            
            # استراحة بسيطة
            time.sleep(0.1)
            
    print(f"\n\n>>> Finished translating {total_translated} prompts incrementally!")
    print(f"    Link: [imported_prompts_arabic_translation.csv](file:///{os.path.abspath(arabic_csv_path).replace(os.sep, '/')})")
    conn.close()
else:
    print("Database file results/inject_prompts.db not found.")
print("=============================================================")
