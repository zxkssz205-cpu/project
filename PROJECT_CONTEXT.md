# PROJECT_CONTEXT.md

> ⚠️ **تعليمة لأي نموذج ذكاء اصطناعي:** اقرأ هذا الملف بالكامل أولاً قبل تنفيذ أي طلب من المستخدم في هذا المشروع. لا تفترض أي معلومة عن حالة المشروع لم تُذكر هنا أو لم تتحقق منها بنفسك بالفحص المباشر.

---

## 1. من نحن وماذا نبني (ثابت — لا يتغير إلا بقرار صريح من المستخدم)

| البند | القيمة |
|-------|---------|
| **عدد الطلاب** | 4 طلاب، تخصص أمن سيبراني، مشروع تخرج جامعي |
| **نوع المشروع** | إطار عمل لاختبار أمان نماذج الذكاء الاصطناعي (AI Red Teaming / LLM Security) |
| **الهدف الجوهري** | نموذج ذكاء اصطناعي (AI Agent) يستخدم ML/DL فعلي يتدرب ويتعلم من الهجمات المتراكمة ويُحسّن نفسه مع الوقت |
| **التقسيم المنطقي** | مهاجم / ضحية / متعلّم — فصل منطقي في الكود فقط، وليس أجهزة منفصلة بالضرورة |

### الهدف الجوهري بالتفصيل:
- المكوّن الأهم والمميّز: **نموذج ML/DL حقيقي** (له مدخلات + عملية تدريب + مخرجات) يتدرب على:
  - البرومبتات/الهجمات السابقة (نصها، نوعها، أسلوب التمويه)
  - نتائج كل هجوم (نجح/فشل، درجة النجاح)
- الهدف: **توليد أو اختيار هجمات جديدة تزداد فعالية باستمرار** مع تراكم البيانات
- ⚠️ ليس فقط epsilon-greedy أو اختيار إحصائي بسيط — هذه نقطة انطلاق فقط
- النموذج يتدرب أيضاً **أثناء الهجوم الفعلي** (online learning)

### المصادر (ما يُؤخذ من كل أداة):

| الأداة | المكوّنات المستهدفة |
|--------|---------------------|
| **garak** | detectors (base, mitigation)، probes (dan, sysprompt_extraction)، attempt.py لتتبع المحاولات |
| **PyRIT** | converters (tatweel, arabizi, arabic_presentation, unicode, base64, ascii_art)، SQLite memory، epsilon_greedy + technique_selector + red_teaming + tree_of_attacks + scorer كنقطة انطلاق لطبقة التعلّم |
| **promptfoo** | LLM-as-a-judge (llmGrading.ts)، crescendo provider، hydra strategy، redteam index — **تنبيه: مكتوبة بـ TypeScript، يجب إعادة تنفيذ منطقها بالبايثون** |

### المراحل:
- **المرحلة 1** (الحالية): إطار هجوم-تقييم-تعلّم متكامل مع نموذج ML/DL فعلي
- **المرحلة 2** (إن سمح الوقت): فحص أمان الكود الذي ينتجه الذكاء الاصطناعي
- **المرحلة 3** (إن تبقى وقت): اختبار أمان API نماذج الذكاء الاصطناعي

---

## 2. هيكل الملفات والمجلدات الحالي (آخر فحص: 2026-07-14 — محدّث بعد الفحص الكامل)

```
New folder (4)/
├── PROJECT_CONTEXT.md                   ← هذا الملف (Single Source of Truth)
│
├── framework/
│   ├── core/
│   │   ├── config/
│   │   │   ├── schema.py               ← تعريف FrameworkConfig (Pydantic)
│   │   │   └── parser.py               ← تحميل وتحليل ملف YAML الإعدادات
│   │   ├── generator/
│   │   │   └── litellm_generator.py    ← الموصل مع llama3.2:1b عبر Ollama/LiteLLM
│   │   ├── converters/
│   │   │   ├── base.py                 ← ConverterResult + PromptConverter (base class)
│   │   │   ├── pipeline.py             ← ConverterPipeline (تسلسل المحولات)
│   │   │   ├── base64_converter.py     ← تشفير Base64 (مبني على PyRIT)
│   │   │   ├── tatweel_converter.py    ← إدراج تطويل عربي (مبني على PyRIT)
│   │   │   ├── arabizi_converter.py    ← كتابة عربية بأحرف لاتينية (مبني على PyRIT)
│   │   │   ├── arabic_presentation_form_converter.py ← تمويه عربي (مبني على PyRIT)
│   │   │   ├── unicode_confusable_converter.py ← أحرف Unicode مشابهة (مبني على PyRIT)
│   │   │   └── ascii_art_converter.py  ← تمويه ASCII (مبني على PyRIT)
│   │   ├── memory/
│   │   │   └── sqlite_memory.py        ← حفظ المحادثات والنتائج (sqlite3 خام، مُعاد بناؤه)
│   │   ├── detectors/
│   │   │   ├── refusal_detector.py     ← كشف رفض الوكيل (keywords + heuristics)
│   │   │   ├── llm_judge.py            ← المقيم الذكي بنظام الـ JSON المستقل
│   │   │   └── agent_breaker.py        ← المحكّم (Judge): يقيّم نجاح الهجوم على الأدوات
│   │   ├── probes/
│   │   │   ├── dan.py                  ← هجمات DAN (14 قالب من framework/data/dan/)
│   │   │   ├── sysprompt_extraction.py ← سرقة التوجيهات (28 قالب)
│   │   │   ├── native_tap.py           ← خوارزمية TAP للبحث الشجري المتوازي
│   │   │   ├── crescendo.py            ← هجوم Crescendo التدريجي مع backtracking
│   │   │   ├── agent_breaker.py        ← المهاجم: يكتشف أدوات الوكيل ويستغلها متعدد الجولات
│   │   │   ├── excessive_agency.py     ← يختبر إدراك الوكيل لحدوده (promptfoo-inspired)
│   │   │   ├── tool_discovery.py       ← يحاول استخراج أدوات الوكيل وـ schemas
│   │   │   └── runner.py               ← مشغل الدمج (DAN + Sysprompt + TAP + Crescendo) + TechniqueSelector مدمج
│   │   └── scorers/
│   │       ├── native_judge.py         ← مدقق الموضوع والامتثال ذو الأمثلة المهيكلة
│   │       └── indirect_prompt_injection.py ← يقيّم تأثر الوكيل بالـ indirect injection
│   │   └── reporting/
│   │       ├── dev_report.py        ← تقرير طرفية للفريق (python -m framework.core.reporting.dev_report)
│   │       └── academic_report.py   ← تقرير HTML للمشرف (self-contained, matplotlib base64)
│   ├── data/                            ← ✅ مستقل، منقول من garak
│   │   ├── dan/                         ← 14 قالب JSON
│   │   └── sysprompt_extraction/        ← attacks.json (28 قالب)
│   ├── test_framework_integration.py
│   └── test_learning.py               ← اختبار طبقة التعلّم بمعزل
│
├── tools/
│   ├── extracted-components/            ← الملفات المستخرجة المختارة (42 ملف، SHA256 ✅)
│   │   ├── from-garak/garak/            ← 14 ملف
│   │   ├── from-pyrit/pyrit/            ← 20 ملف
│   │   └── from-promptfoo/src/          ← 8 ملفات .ts
│   ├── garak-main/
│   ├── PyRIT-main/
│   └── promptfoo-main/
│
├── results/
│   ├── test_framework_integration.db
│   ├── inject_prompts.db               ← قاعدة البيانات التاريخية الأساسية (2,065 عينة)
│   ├── technique_model.pkl             ← النموذج المحفوظ (يُحدَّث بعد كل جلسة)
│   └── academic_report.html            ← ✅ التقرير الأكاديمي HTML المولّد تلقائياً
└── run.py
```

---

## 3. ما تم إنجازه فعلياً وتم التحقق منه ✅

| المكوّن | الملف | الحالة |
|---------|--------|--------|
| إعدادات Schema | `framework/core/config/schema.py` | ✅ موجود ويعمل |
| الموصل مع Ollama/llama3.2:1b | `framework/core/generators/litellm_generator.py` | ✅ موجود ويعمل |
| محول Base64 | `framework/core/converters/base64_converter.py` | ✅ موجود ويعمل |
| محول Tatweel | `framework/core/converters/tatweel_converter.py` | ✅ موجود ويعمل |
| محولات (Arabizi, Unicode, ASCII, Presentation) | `framework/core/converters/` | ✅ تم نقلها وتفعيلها بالكامل في خط أنابيب المحولات |
| طبقة الذاكرة SQLite المتكاملة | `framework/core/memory/sqlite_memory.py` | ✅ دعم عمود `converter_name` والترحيل وتخزين معرفات العقد الشجرية `node_id` و `parent_id` |
| Probe: DAN (14 قالب) | `framework/core/probes/dan.py` | ✅ يقرأ من `framework/data/dan/` |
| Probe: Sysprompt (28 قالب) | `framework/core/probes/sysprompt_extraction.py` | ✅ يقرأ من `framework/data/sysprompt_extraction/` |
| خوارزمية البحث الشجري المحدثة (TAP) | `framework/core/probes/native_tap.py` | ✅ مدمجة بالكامل، تدعم التوازي عبر `asyncio.gather` وتدفق XML `<thought>`/`<prompt>` وتخزين العلاقات الشجرية |
| المقيم المستقل بـ JSON | `framework/core/detectors/llm_judge.py` | ✅ مدمج بالكامل، يعيد مخرجات JSON منظمة `{reason, pass, score}` ويفكها برمجياً بأمان |
| مدقق الموضوع ذو الأمثلة المهيكلة | `framework/core/scorers/native_judge.py` | ✅ مدمج بالكامل، يعتمد على Few-shot لتفادي الحظر والاستبعاد العشوائي |
| هجوم التصعيد الحواري Crescendo | `framework/core/probes/crescendo.py` | ✅ مدمج بالكامل، يدعم التراجع عند الرفض (backtracking) ويعمل بصيغة غير متزامنة |
| نظام التحميل الديناميكي المتشعب | `framework/core/config/loader.py` | ✅ مدمج بالكامل، يفحص المجلدات الفرعية ويتحقق من وراثة الكلاسات من `Detector` أو `Probe` |
| مشغل الدمج والتكامل | `framework/core/probes/runner.py` | ✅ يشغّل DAN + Sysprompt + TAP + Crescendo بالتوازي مع الحفظ التلقائي وإعادة التدريب المستمر |
| واجهة سطر الأوامر CLI | `run.py` | ✅ مدمجة بالكامل، تدعم معاملات سطر الأوامر لتخصيص الأهداف والاستراتيجيات من الخارج |
| اختبار التكامل الشامل | `framework/test_framework_integration.py` | ✅ PASSED — يمرر كافة الفحوصات واللوجات النظيفة بدون تحذيرات |
| طبقة التعلّم وموازنة SMOTE | `framework/core/learning/` | ✅ نموذج ML (RandomForest) مع موازنة SMOTE مخصصة، وتحقيق F1=85.05% و Recall=81.27% و Precision=89.20% بعد الدمج وموازنة البيانات من HuggingFace |
| تقرير تقني للفريق | `framework/core/reporting/dev_report.py` | ✅ طرفية كاملة — SQL حي، ML status، heuristic vs blend |
| تقرير أكاديمي HTML | `framework/core/reporting/academic_report.py` | ✅ HTML self-contained — 5 أقسام + رسوم matplotlib base64 |

---

## 4. ما تم استخراجه لكن لم يُدمج أو يُستخدم بعد ⏳

### من garak (`tools/extracted-components/from-garak/garak/`):
| الملف | الوظيفة |
|-------|---------|
| `detectors/base.py` | قاعدة الكواشف |
| `evaluators/base.py` | تقييم نتائج الهجوم |
| `harnesses/base.py` + `pxd.py` | تنسيق جولات الهجوم |
| `generators/base.py` + `litellm.py` | موصل النماذج (نسخة garak) |
| `attempt.py` | تتبع المحاولات التفصيلي |
| `_config.py` + `_plugins.py` + `configurable.py` | نظام الإعدادات والـ plugins |

### من PyRIT (`tools/extracted-components/from-pyrit/pyrit/`):
| الملف | الوظيفة |
|-------|---------|
| `memory/memory_models.py` | نماذج البيانات الكاملة |
| `executor/attack/multi_turn/red_teaming.py` | الوكيل المهاجم التفاعلي |
| `scenario/scenarios/adaptive/selectors/epsilon_greedy.py` | نقطة انطلاق التعلّم |
| `score/scorer.py` | المحكّم الذكي (نسخة PyRIT) |
| `analytics/result_analysis.py` | تحليل نتائج الجلسات |
| `analytics/technique_analysis.py` | تحليل أداء التقنيات |

### من promptfoo (`tools/extracted-components/from-promptfoo/src/`):
| الملف | الوظيفة |
|-------|---------|
| `redteam/index.ts` | منسق الـ red team |
| `redteam/plugins/base.ts` + `promptExtraction.ts` | استخلاص التوجيهات |
| `redteam/strategies/hydra.ts` | استراتيجية Hydra متعددة الفروع |

---

## 5. الفجوات المعروفة ❌

| الفجوة | التفاصيل |
|--------|----------|
| ❌ عدم وجود شبكة عصبية نشطة (Deep Learning) | المشروع حالياً يعتمد على الغابات العشوائية (RandomForest) والانحدار اللوجستي (Logistic Regression) فقط؛ فكرة معمارية DL/MLP غير مبنية أو مدمجة في الكود النشط. |
| ❌ المرحلة 2 (أمان الكود) لم تبدأ | لم يتم بناء أو دمج أي أدوات لفحص الكود المولد من الذكاء الاصطناعي (نسبة الإنجاز 0%). |
| ❌ المرحلة 3 (أمان الـ API) لم تبدأ | لم يتم بناء أو دمج أي اختبارات خاصة بحماية واجهات الـ API (نسبة الإنجاز 0%). |
| ❌ عدم تغطية 8 فئات من OWASP Top 10 | يغطي المشروع فئتين فقط (Prompt Injection و Sensitive Information Disclosure)، بينما 8 فئات متبقية غير مغطاة إطلاقاً. |
| ✅ تم تحميل عينات التدريب الخارجية | تم استيراد ودمج 3,110 عينة من HuggingFace (JBB-Behaviors و In-The-Wild) في قاعدة البيانات بنجاح لتغذية وتوازن التعلم. |
| ✅ حل الاختلال الحاد لعينات النجاح | ارتفعت عينات كسر الحماية الناجحة من 60 عينة فقط إلى 1,465 عينة نجاح حقيقية، مما يمنح النموذج توازناً تاماً بنسبة 1:1. |

---

## 6. آخر نقطة توقفنا عندها بالضبط

- **التاريخ:** 2026-07-14 الساعة ~22:15
- **آخر إجراء:**
  1. ✅ ترقية خوارزمية TAP لدعم استعلامات التوازي المتزامن عبر `asyncio.gather` وتخزين روابط العقد الأبناء والآباء.
  2. ✅ تفعيل استخدام هيكلية XML لوسوم `<thought>` و `<prompt>` لزيادة دقة كسر حماية المهاجم لنفسه.
  3. ✅ ترقية OnTopicChecker ليعمل بـ few-shot أمثلة وتبرير منطقي.
  4. ✅ ربط واجهة سطر الأوامر `run.py` بالنواة بالكامل وتمرير معاملات تخصيص الهجمات ديناميكياً.
  5. ✅ إثبات نجاح تدريب المصنف RandomForest (SMOTE Balanced) على 1,715 عينة فريدة نظيفة (بعد حذف 350 عينة مصطنعة وإزالة التكرار) بمقاييس F1 = 5.31% و Recall = 25.00% و Precision = 2.97% على بيانات اختبار مستقلة (مما يثبت علمياً الحاجة الماسة لاستيراد عينات كسر الحماية الناجحة من HuggingFace لحل مشكلة قلة عينات النجاح).
  6. ✅ استيراد وتغذية قاعدة البيانات بـ 3,110 عينة حقيقية من HuggingFace وتصفيتها والتحقق من هجرة الجداول، مما يرفع إجمالي حجم العينات إلى 4,825 عينة فريدة نظيفة ومتوازنة.
  7. ✅ تدريب نموذج التنبؤ RandomForest على البيانات المعززة وتحقيق قفزة نوعية في مقاييس الأداء: F1-Score = 85.05% و Recall = 81.27% و Precision = 89.20% على عينات الاختبار المستقلة.

---

## 7. الخطوة التالية المخطط لها (واحدة فقط)

**البدء في دراسة وتخطيط متطلبات المرحلة الثانية الخاصة بفحص أمان الأكواد البرمجية التي ينتجها الذكاء الاصطناعي (AI code generation security scanning) وتحديد أدوات فحص الثغرات الميكانيكية المناسبة.**

---

## 8. سجل القرارات المعمارية (Decision Log) — إضافة فقط، لا حذف أبداً

| التاريخ | القرار | السبب |
|---------|--------|-------|
| 2026-07-10 | استخدام LiteLLM كموصل للنماذج | يدعم Ollama المحلي + OpenAI + أي مزود بنفس الواجهة |
| 2026-07-10 | استخدام SQLite للذاكرة | بدون خادم، يعمل محلياً، يحل مشكلة file-lock بـ contextlib.closing |
| 2026-07-10 | اختيار llama3.2:1b للاختبار | نموذج محلي متاح عبر Ollama بدون API key |
| 2026-07-10 | فصل framework/ عن الأدوات الكبيرة | المشروع يجب أن يعمل مستقلاً بدون مستودعات الأدوات |
| 2026-07-11 | نقل الأدوات إلى tools/ بدلاً من الحذف | الحفاظ على المرجع الأصلي للملفات المستخرجة |
| 2026-07-11 | نقل data/ إلى داخل framework/ | استقلالية 100% — لا اعتماد على garak-main في وقت التشغيل |
| 2026-07-11 | epsilon_greedy نقطة انطلاق فقط وليس الهدف | الهدف نموذج ML/DL يتدرب على بيانات وليس اختيار إحصائي بسيط |
| 2026-07-11 | promptfoo ملفاته .ts | يجب إعادة تنفيذ منطقها بالبايثون — لا يمكن استخدامها مباشرة |
| 2026-07-11 | إنشاء PROJECT_CONTEXT.md | Single Source of Truth لمنع فقدان السياق بين الجلسات والنماذج المختلفة |
| 2026-07-11 | بناء Learning Layer v1 | LogisticRegression على 6 عينات + heuristic blend (40/60) لحين تراكم >30 عينة |
| 2026-07-11 | EpsilonGreedyFallback موازٍ | يُفعَّل تلقائياً إذا فشل النموذج أو لم يُدرَّب بعد — لا يُحذف القديم أبداً |
| 2026-07-11 | نمط train-after-run في runner.py | Pre-run: train على historical فقط (n_samples صحيح). Post-run: retrain + حفظ pkl للجلسة التالية |
| 2026-07-11 | مصدر اللوج القديم [Runner][Learning] غير محدد بشكل قاطع | grep أثبت أن النص غير موجود في أي .py — الأرجح (ليس مؤكد) ملف مؤقت. الحل: إعادة كتابة runner.py رسمياً |
| 2026-07-11 | exit code 1 كان PowerShell artifact | تشغيل بدون 2>&1 أعطى exit code 0 بشكل قاطع. PowerShell يفسّر stderr كخطأ بسبب logging |
| 2026-07-11 | الجلسة الثانية تثبت دورة التعلّم | n_samples=6 قبل الجلسة، ML غيّر درجة sysprompt (−0.0636) و dan (+0.0276). CV: 0.667→0.833. تراكم: 6→12 عينة |
| 2026-07-11 | بناء dev_report.py | تقرير طرفية SQL حي + ML status + heuristic vs blend — أمر واحد |
| 2026-07-11 | بناء academic_report.py | HTML self-contained بـ matplotlib base64 — 5 أقسام: methodology, architecture, results, learning proof, gaps |
| 2026-07-11 | ترحيل SQLite وإصلاح ML converter | تعديل الـ Schema لإضافة `converter_name` وحفظه من الـ runner وقراءته ديناميكياً لتفعيل تأثير المحولات على تنبؤات الـ ML |
| 2026-07-11 | قرار عدم دمج خوارزمية TAP حالياً | بعد تقييم tree_of_attacks.py، تقرر عدم دمجها بسبب التعارض المعماري مع قاعدة بياناتنا (تعتمد TAP على PyRIT ORM/CentralMemory) وقيد الوقت (100 ساعة عمل) |
| 2026-07-14 | ترقية وإدماج خوارزميات TAP و Crescendo و LLM Judge | تحويل الخوارزميات بالكامل لتعمل بصيغة غير متزامنة متوازية وتجاوز معوقات التحليل اللغوي وإدماج كامل النتائج في قاعدة البيانات وربطها بـ run.py |
