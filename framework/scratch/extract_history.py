# -*- coding: utf-8 -*-
import json
import sys

transcript_path = r"C:\Users\mohammed.ws\.gemini\antigravity-ide\brain\95ffbfc1-a8bc-4227-aeed-47c86e0faad0\.system_generated\logs\transcript.jsonl"
output_path = r"C:\Users\mohammed.ws\Desktop\New folder (4)\framework\scratch\user_history.txt"

user_inputs = []

with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            # استخراج مدخلات المستخدم فقط
            if data.get("type") == "USER_INPUT" or data.get("source") == "USER_EXPLICIT":
                content = data.get("content", "")
                step = data.get("step_index", 0)
                timestamp = data.get("created_at", "")
                user_inputs.append((step, timestamp, content))
        except Exception as e:
            continue

with open(output_path, 'w', encoding='utf-8') as out:
    out.write("============================================================\n")
    out.write("سجل طلبات المستخدم كاملة من البداية وحتى النهاية\n")
    out.write("============================================================\n\n")
    for step, ts, content in user_inputs:
        out.write(f"--- [خطوة #{step}] [{ts}] ---\n")
        out.write(f"{content}\n\n")

print(f"DONE. Extracted {len(user_inputs)} user inputs to {output_path}")
