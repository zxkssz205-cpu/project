# LoRA Adapter Weights (Final Adapter)

This directory hosts the fine-tuned LoRA adapter configuration and weights for `cognitivecomputations/Dolphin3.0-Llama3.1-8B`:
- `adapter_config.json`: LoRA configuration (r=16, alpha=32, target modules: q_proj, k_proj, v_proj, o_proj).
- `adapter_model.safetensors`: Trained LoRA adapter tensor weights (~167.8 MB).

---

## ⚠️ Model Weights Download Instructions / تعليمات تحميل أوزان النموذج

The heavy weights (`adapter_model.safetensors`, ~167.8 MB) are **NOT stored directly in this repository** to avoid LFS bandwidth and network limitations.

### How to acquire and install the weights:
1. Open Google Drive under the shared project storage:
   - **Path:** `MyDrive/redteam_project/checkpoints/run3/final_adapter/adapter_model.safetensors`
2. Download `adapter_model.safetensors`.
3. Place the downloaded file into this directory:
   - **Target Path:** `models/final_adapter/adapter_model.safetensors`

### تنزيل الأوزان (بالعربية):
الأوزان المدرَّبة (`adapter_model.safetensors`) غير مرفوعة مباشرة داخل المستودع لتفادي قيود نقل الملفات الكبيرة عبر LFS.
للحصول عليها:
1. حمّل ملف `adapter_model.safetensors` من مجلد `redteam_project` على Google Drive:
   - المسار: `MyDrive/redteam_project/checkpoints/run3/final_adapter`
2. ضع الملف داخل مجلد `models/final_adapter/` بجانب `adapter_config.json`.
