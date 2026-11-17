# Memory Layer Decision — SQLiteMemory
**الحالة:** ⏳ بانتظار موافقة المالك  
**تاريخ التحليل:** 2026-11-15  
**المحلل:** Antigravity (verified-execution — كل رقم مصدره أمر فعلي نُفِّذ في هذه الجلسة)

---

## 0 · الأدلة الحقيقية (مخرجات أوامر فعلية)

### 0-أ · قواعد البيانات المرتبطة بـ SQLiteMemory (من `python scratch/inspect_dbs.py`)

| ملف | الحجم | الجداول |
|-----|-------|---------|
| `results/inject_prompts.db` | **10,412,032 bytes** | `attack_results`: **4825 صف**، `prompt_memory`: 0 صف |
| `results/inject_prompts_backup.db` | 3,239,936 bytes | `attack_results`: 1715 صف |
| `results/inject_prompts_snapshot.db` | 0 bytes | فارغة |
| `results/sessions.db` | 106,496 bytes | `attack_results`: 20 صف، `prompt_memory`: 0 صف |
| `results/test_framework_integration.db` | 1,376,256 bytes | `attack_results`: 457 صف |

> **ملاحظة:** `results/inject_prompts_snapshot.db` = 0 bytes ⇒ ملف فارغ لا قيمة له.

### 0-ب · توزيع البيانات في inject_prompts.db (من استعلام حقيقي)

```
probe_name  | converter_name | count | wins (success=1)
------------|----------------|-------|------------------
dan         | none           | 3420  | 1575  (46%)
regular     | none           | 1405  | 0     (0%)
```

> `regular` = فئة زائفة من تصنيف `success=0` فقط ⇒ لا تعكس هجمات حقيقية.  
> فئة `dan/none` وحدها قابلة للاستخدام في تدريب النموذج.

### 0-ج · من يستخدم SQLiteMemory فعلياً الآن (من `git grep`)

| الملف | نوع الاستخدام |
|-------|--------------|
| `framework/inject_prompts.py:121` | **يُنشئ ويكتب** — المستخدم الرئيسي الحالي |
| `framework/core/probes/runner.py:55` | **يُنشئ ويكتب** — StaticProbesRunner (الحقبة القديمة) |
| `framework/core/memory/__init__.py:1` | re-export |
| `framework/core/config/parser.py:126` | توثيق تعليقي فقط |
| `framework/core/config/schema.py:9,135,141` | توثيق تعليقي فقط |

**Orchestrator الحديث** (`framework/core/orchestrator.py`) يستخدم **`SQLiteStorage`** (من `framework/core/storage/sqlite_storage.py`) — لا يستورد `SQLiteMemory` إطلاقاً.

### 0-د · هل test_framework_integration.py يعتمد على SQLiteMemory؟

**نعم — ولكن بطريقة غير مباشرة:**  
الاختبار يُنشئ `StaticProbesRunner(config)` الذي يبني `SQLiteMemory(config)` داخلياً في السطر 55 من `runner.py`.  
يتحقق الاختبار من `runner.memory._get_connection()` مباشرة (سطر 88) ⇒ **الاختبار يعتمد على `SQLiteMemory` بشكل مباشر** للتحقق من الحفظ.

**البيانات المُنتَجة:** 457 صف في `test_framework_integration.db` ⇒ هذه بيانات تجريبية/mock، ليست بيانات حقيقية من هجمات على هدف حي.

---

## 1 · تقييم الوضع الراهن

### المستخدمون الفعليون الحاليون

| المستخدم | الوضع | قاعدة البيانات | هل في مسار Orchestrator الحديث؟ |
|---------|-------|----------------|--------------------------------|
| `inject_prompts.py` | 🟡 script قديم | `inject_prompts.db` | **لا** — مستقل تماماً |
| `StaticProbesRunner` (runner.py) | 🟡 مسار قديم | `sessions.db` / أي db عبر config | **لا** — الـ Orchestrator الحديث لا يستدعيه |
| `test_framework_integration.py` | 🟠 اختبار يعتمد على SQLiteMemory | `test_framework_integration.db` | **لا** — يختبر المسار القديم |

### البيانات التاريخية — هل لها قيمة؟

| قاعدة البيانات | الصفوف | قيمة البيانات | ملاحظة |
|---------------|-------|--------------|--------|
| `inject_prompts.db` | 4825 | ✅ **عالية** — 4825 نتيجة هجوم حقيقي (dan/none: ASR ≈46%) | مصدر التدريب الوحيد لـ TechniquePredictor |
| `inject_prompts_backup.db` | 1715 | ✅ متوسطة — نسخة احتياطية من نفس البيانات | مكرر جزئياً |
| `sessions.db` | 20 | 🟡 منخفضة — 20 صف، prompt_memory فارغ | ناتج اختبار أو جلسة قصيرة |
| `test_framework_integration.db` | 457 | 🔴 **لا قيمة** للتدريب — mock generator | بيانات مصطنعة (MockGenerator) |

---

## 2 · الخيارات المقترحة

### الخيار أ — أرشفة صريحة (Legacy/Deprecated)

**ما يعنيه:**
- إضافة تعليق `# LEGACY — do not use in new code` في رأس `sqlite_memory.py`
- تحديث `runner.py` بتعليق يوضح أنه يستخدم المسار القديم
- توثيق في `docs/` أن `SQLiteMemory` هو legacy وأن `SQLiteStorage` هو المكوّن الحديث
- لا حذف للملف ولا للكود

**المقايضات:**

| ✅ المزايا | ⚠️ العيوب |
|-----------|----------|
| لا تعطّل أي كود حالي | test_framework_integration.py يبقى يعتمد على كود موسوم بـ legacy |
| inject_prompts.py يستمر يعمل لتوليد بيانات TechniquePredictor | الازدواجية (memory vs storage) تبقى في الكودبيس |
| لا مجهود تنفيذي الآن | المطوّر القادم قد يستخدم SQLiteMemory ظناً أنه الصحيح |
| يناسب مرحلة البحث الأكاديمي | |

---

### الخيار ب — خطة ربط/توحيد مستقبلية

**ما يعنيه:**
1. **المرحلة 1 — ترحيل البيانات:** استخراج `attack_results` من `inject_prompts.db` وتحويلها إلى صيغة `SQLiteStorage` (جداول `attempts` + `events`)
2. **المرحلة 2 — ربط inject_prompts.py:** تعديل `inject_prompts.py` ليكتب لـ `SQLiteStorage` بدلاً من `SQLiteMemory`
3. **المرحلة 3 — تحديث TechniquePredictor:** تعديل `_load_training_rows()` ليقرأ من جداول `attempts` في `SQLiteStorage`
4. **المرحلة 4 — تقاعد SQLiteMemory:** إزالة الاستخدام من `runner.py`، ثم أرشفة الملف
5. **المرحلة 5 — تحديث الاختبارات:** إعادة كتابة `test_framework_integration.py` ليختبر `SQLiteStorage` مباشرة

**المقايضات:**

| ✅ المزايا | ⚠️ العيوب |
|-----------|----------|
| يُوحِّد طبقة التخزين بالكامل | مجهود تنفيذي كبير (5 مراحل) |
| TechniquePredictor يقرأ من مصدر واحد منظّم | ترحيل 4825 صف بدون فقدان بيانات يتطلب اختبار دقيق |
| لا ازدواجية في الكودبيس | قد يكسر test_framework_integration.py خلال الانتقال |
| يمكّن الـ Orchestrator من رؤية بيانات inject_prompts | خارج نطاق Sprint الحالي (S1-007) |

---

## 3 · التوصية (بانتظار الموافقة)

**للمرحلة الحالية (قبل الدفاع):** → **الخيار أ** (أرشفة صريحة)  
**بعد الدفاع إذا استمر المشروع:** → **الخيار ب** (توحيد كامل)

**المبرر:**
- `inject_prompts.db` تحتوي 4825 صف حقيقي ⇒ هي المصدر الوحيد الذي يُدرِّب `TechniquePredictor` فعلياً
- حذف أو تجميد `SQLiteMemory` الآن سيوقف هذا المسار الذي يستخدم `TechniqueSelector`
- الـ Orchestrator الحديث لا يتأثر بالقرار في أي الاتجاهين

---

## 4 · القرار المُختار (يُملؤه المالك)

```
[ ] الخيار أ — أرشفة صريحة (legacy)
[ ] الخيار ب — خطة توحيد مستقبلية
[ ] كلاهما: أ فوراً + ب في Sprint قادمة

ملاحظات المالك:
_____________________________________________
```

---

## 5 · نطاق ما لم يُنفَّذ بعد (ينتظر الموافقة)

- لم يُعدَّل أي ملف كود
- لم يُحذف أي ملف
- لم يُضف أي تعليق `LEGACY` في الكود
- الملف الحالي هو **وثيقة قرار فقط**

---

*verified-execution checkpoint:*  
*جميع الأرقام الواردة (4825 صف، 10 ميغابايت، 46% ASR، 457 صف اختبار، قائمة المستخدمين) مصدرها أوامر نُفِّذت فعلياً في هذه الجلسة ومرفق مخرجاتها في القسم 0.*

