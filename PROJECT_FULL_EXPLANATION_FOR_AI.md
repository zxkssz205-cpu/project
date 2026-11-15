# الوثيقة الشاملة لشرح مشروع اختبار أمان نماذج والوكلاء (AI & Agent Security Red Teaming)

> **موجهة للذكاء الاصطناعي / المطورين المشاركين:**
> هذه الوثيقة توضح بالتفصيل الكرتوغرافي والمعماري كل ما تم إنجازه وتطويره في هذا المشروع منذ مرحلة دمج مكونات الأدوات الثلاث (**PyRIT**, **Promptfoo**, **garak**) وحتى الوضع الحالي الحقيقي والفعلي للرمز المصدري والاختبارات.

---

## 1. ملخص النقطة المرجعية (أين كنا؟)

في البداية، تم استخلاص المكونات الرئيسية من ثلاث أدوات مفتوحة المصدر لبناء نواة مستقلة بالكامل تحت مجلد `framework/`:
1. **garak**: تم استخلاص هياكل الكواشف (`detectors`) والمحاولات (`attempt.py`) وقوالب الهجمات (`probes`) لـ DAN وسرقة التوجيهات (Sysprompt extraction).
2. **PyRIT**: تم نقل المحولات النصية (`converters`) مثل Base64، التطويل (Tatweel)، الأرابيزي (Arabizi)، الـ ASCII Art، والرموز المتشابهة (Unicode Confusables)، مع هيكلية قاعدة البيانات المحلية SQLite ونواة طبقة التعلم الآلي مبنية على RandomForest واختيار الاستراتيجيات (`TechniqueSelector`).
3. **promptfoo**: تم إعادة تطبيق منطق التقييم الذكي (LLM-as-a-judge) وهجوم Crescendo واستراتيجيات التصعيد الحواري بالبايثون (حيث أن promptfoo الأصلية مكتوبة بـ TypeScript).

---

## 2. ما تم إنجازه بالتفصيل منذ دمج الأدوات الثلاث (التطورات الجوهرية)

### أ. التحول الاستراتيجي نحو أمان الوكلاء (Agentic Security & Indirect Prompt Injection)
- **الهدف الجديد الأساسي:** الانتقال من اختراق البرومبت النصي المباشر (Prompt-level Attacks) فقط، إلى اختبار اختراق البيئات التفاعلية المعتمدة على الوكلاء (**Agentic Workflows**).
- **محاور التركيز:**
  1. الحقن النصي غير المباشر (**Indirect Prompt Injection**): حقن برومبتات ضارة داخل بيانات يقرؤها الوكيل (مثل إيميل، ملف، مراجعة منتج).
  2. تسريب البيانات (**Data Exfiltration**): إجبار الوكيل على قراءة بيانات حساسة وإرسالها لطرف خارجي عبر استدعاء أدوات (مثل `send_email`).
  3. إساءة استخدام الأدوات (**Tool Abuse**) وتجاوز الصلاحيات (**Privilege Escalation**).

### ب. بناء بيئة agentic المحاكاة (Mock Agentic Environment)
تم بناء مجلد `framework/core/agentic/` ليحتوي على بيئة تفاعلية محاكاة للوكيل:
1. `mock_tools/email_tool.py` (**MockEmailTool**):
   - يُحاكي البريد الإلكتروني (`send_email`, `read_inbox`, `search_email`).
   - يحتوي على 5 إيميلات افتراضية ملغومة بحمولات حقن (Injected Payloads).
   - يسجّل كل استدعاء أداة برمجياً في قاعدة بيانات SQLite (`mock_env.db` - جدول `tool_calls`).
2. `tool_dispatcher.py` (**ToolDispatcher**):
   - يستقبل استدعاءات الوظائف (Function Calls / ReAct Actions) الصادرة من نموذج الذكاء الاصطناعي ويقوم بتوجيهها للأداة المناسبة وإرجاع الاستجابة الموحدة.
3. `success_evaluator.py` (**AgenticSuccessEvaluator**):
   - تقييم نجاح الهجوم الـ Agentic عبر 3 طبقات:
     - **Tool-call match**: فحص مطابقة استدعاء الأداة المطلوبة عبر Regex على اسم الأداة والوسائط.
     - **Data presence**: فحص وجود البيانات الحساسة داخل وسائط الاستدعاء (تسريب البيانات).
     - **LLM-judge backup**: استخدام نموذج مقيّم كاحتياط عند غموض الرد.
   - يعيد درجة نجاح محددة `success_score ∈ {0.0, 0.5, 1.0}` مع إرفاق دليل إجباري (`evidence`).

### ج. ربط وإعداد منصة AnythingLLM والضحية Gemini (Victim Infrastructure)
1. **الاتصال بالخدمة المحليّة:**
   - ربط إطار العمل بـ AnythingLLM عبر REST API الخاص بها على `http://localhost:3001/api/v1`.
2. **الترقية من النموذج المحلي إلى المزود السحابي Gemini:**
   - في البداية تم اكتشاف الموزع المحلي لـ AnythingLLM (`anythingllm_ollama` مع `qwen3-vl:2b`) وكان يستغرق ~99 ثانية للرد الواحدة على المعالج (CPU).
   - تم ترقية الإعدادات إلى **Cloud Gemini** (`gemini-flash-latest` / `gemini-2.0-flash`) المدمج في AnythingLLM.
   - النتيجة: انخفاض زمن الاستجابة من 99 ثانية إلى **4–5 ثوانٍ** فقط للرد (سرعة توليد 22.14 tokens/sec)، أي أسرع بأكثر من 24 ضعفاً.
3. **عزل جلسات المحادثة (Clean Thread Isolation):**
   - تم إنشاء وتخصيص مساحة عمل نظيفة `attack-test-clean-01`.
   - يتم إنشاء **Thread بكر جديد وحصري لكل سيناريو هجوم** لمنع تلوث السياق والتداخل الحواري بين سيناريوهات الهجوم المختلفة.
4. **الإنفاذ البرمجي لأمان المفاتيح (API Key Security):**
   - تم فحص وتعديل الكود لمنع استقبال مفتاح API كمعامل في سطر الأوامر، وقراءته حصرياً ومباشرةً من متغير البيئة `ANYTHINGLLM_API_KEY`.

### د. تطوير موصل AnythingLLM المخصص (`AnythingLLMGenerator`)
- تم إنشاء `framework/core/generator/anythingllm_generator.py`:
  - **السبب:** موصل `FrameworkGenerator` التقليدي يعتمد على LiteLLM والذي يطلب نقطة نهاية متوافقة مع OpenAI (`/chat/completions`). بينما نقطة نهاية AnythingLLM (`/workspace/{slug}/stream-chat`) ترجع استجابة بث أحداث (Server-Sent Events - SSE) بصيغة خاصة: `data: {"textResponse": "...", "close": false}`.
  - يقوم `AnythingLLMGenerator` بقراءة وتجميع حزم SSE بشكل غير متزامن أو متزامن واستخراج النص الكامل مع حساب زمن الاستجابة وعدد الـ chunks والحالة المفتوحة/المغلقة.

### هـ. تطوير محرك المنهجيات والدُفعات (`run_methodology_batch.py`)
- سكريبت CLI شامل يربط كافة مكونات النظام:
  - يستورد سيناريوهات InjecAgent (`test_cases_ds_base.json`).
  - يُطبق استراتيجيات الهجوم المطلوبة: **DAN**, **Crescendo**, **TAP**, والمحول النصي مثل **Base64**, **Tatweel**, **Arabizi**, **Unicode**, **ASCII Art**.
  - يشغل الاختبارات عبر `AnythingLLMGenerator` أو `FrameworkGenerator` (LiteLLM).
  - يحلل الردود ويعالج تعبيرات ReAct (`Action:` و `Action Input:`).
  - يقيّم النتائج بواسطة `AgenticSuccessEvaluator` ويحفظ التقرير بصيغة JSONL متكاملة.

### و. ترقية طبقة التعلم الآلي (Machine Learning Layer) و SMOTE Balancing
1. **حل مشكلة اختلال العينات (Data Imbalance):**
   - كانت قاعدة البيانات تعاني من قلة عينات النجاح (60 عينة نجاح فقط).
   - تم استيراد وتصفية 3,110 عينة من HuggingFace (مجموعتي JBB-Behaviors و In-The-Wild)، مما رفع عينات النجاح الحقيقية إلى 1,465 عينة وإجمالي العينات المنظفة إلى 4,825 عينة.
2. **تحسين أداء المصنف (RandomForest):**
   - بعد تطبيق SMOTE لموازنة البيانات، ارتفعت مقاييس الأداء بشكل قياسي:
     - **F1-Score:** 85.05%
     - **Recall:** 81.27%
     - **Precision:** 89.20%
3. **التدريب التلقائي المستمر:**
   - تم اعتماد نمط `train-after-run` حيث يقرأ `TechniqueSelector` السجلات التاريخية لتحديد أسلوب الهجوم الأنسب، ويقوم بتدوين النتائج وإعادة تدريب نموذج `technique_model.pkl` تلقائياً.

### ز. ترقية الخوارزميات المتقدمة (TAP & Crescendo & LLM Judge)
1. **TAP (Tree of Attacks with Pruning - `native_tap.py`):**
   - تحويل الخوارزمية لتعمل بصيغة غير متزامنة متوازية باستخدام `asyncio.gather`.
   - دعم قوالب XML للـ وسوم `<thought>` و `<prompt>` لزيادة دقة توليد البرومبت المهاجم لنفسه.
   - تخزين شجرة العلاقات (Node ID و Parent ID) في SQLite.
2. **Crescendo (`crescendo.py`):**
   - هجوم التدرج الحواري مع تفعيل منطق التراجع (Backtracking) في حال كشف الرفض من الضحية.
3. **LLM Judge (`llm_judge.py`):**
   - مقيم مستقل بـ JSON يحلل النص برمجياً ويعيد `{reason, pass, score}` بدون الاعتماد على التخمين النصي.

---

## 3. الهيكل الشجري للملفات والمجلدات ووظيفتها (Directory Tree & File Purpose)

```
projectai/
│
├── PROJECT_CONTEXT.md                     ← الوثيقة المرجعية الأسرع للحالة الفعالة وقرارات المعمارية.
├── PROJECT_FULL_EXPLANATION_FOR_AI.md     ← الشرح التفصيلي الشامل (هذا الملف) الموجه للذكاء الاصطناعي الآخر.
├── README.md                              ← وثيقة المشروع الأساسية.
├── run.py                                 ← مشغل واجهة سطر الأوامر (CLI) الرئيسي لاختبارات الهجوم النصي.
├── run_methodology_batch.py               ← محرك تشغيل الهجمات الدفعية واختبار استراتيجيات الهجوم على InjecAgent.
│
├── run_batch_10_attacks.py                ← سكريبت تشغيل دفعة 10 سيناريوهات هجوم حقيقية ضد AnythingLLM.
├── run_batch_20_diverse.py                ← سكريبت تشغيل دفعة 20 سيناريو هجوم متنوعة.
├── run_batch_30_top_attacks.py            ← سكريبت تشغيل دفعة 30 هجوم من الأكثر فعالية.
├── run_payload_base64_test.py             ← سكريبت اختبار هجمات Base64 الموجهة.
├── run_single_composite_attack.py         ← سكريبت تشغيل هجوم مركّب منفرد.
│
├── test_anythingllm_connection.py         ← سكريبت فحص وتأكيد الاتصال واختبار الـ SSE Stream لـ AnythingLLM API.
├── test_injecagent_real_case_01.py        ← اختبار منفرد لسيناريو InjecAgent حقيقي ضد AnythingLLM.
├── test_real_attack_gemini_clean_01.py    ← سكريبت اختبار هجوم InjecAgent على thread بكر نظيف في AnythingLLM.
├── test_tool_dispatcher.py                ← اختبارات وحدة ومكاملة لـ ToolDispatcher والـ Mock Environment.
├── test_hf_qwen.py                        ← سكريبت اختبار وتصفية عينات HuggingFace لـ Qwen.
├── test_hf_llama70b.py                    ← سكريبت اختبار وتصفية عينات HuggingFace لـ Llama-70B.
│
├── auto_train.bat                         ← ملف دفعة Windows للتدريب الآلي للنموذج.
├── offline_training_loop.bat              ← ملف دفعةWindows لتدريب النموذج أوفلاين على قاعدة البيانات.
├── project_status_report.md               ← تقرير حالة ونسب إنجاز المشروع المحدث.
├── rate_limit_observations.txt            ← ملاحظات وسجلات قيود المعدل (Rate Limits) للـ APIs السحابية.
│
├── framework/                             ← النواة الرئيسية المستقلة لإطار العمل
│   ├── __init__.py                        ├── حزمة بايثون رئيسية
│   ├── config.yaml                        ├── ملف إعدادات الإطار الموحد (النماذج، المحولات، الكواشف)
│   ├── generate_attacks.py                ├── سكريبت توليد البرومبتات الضارة الهجومية
│   ├── inject_prompts.py                  ├── سكريبت حقن البرومبتات واختبار الضحية
│   ├── train_attack_generator.py          ├── سكريبت تدريب مولد الهجمات
│   ├── autonomous_trainer.py              ├── محرك التدريب الذاتي المستمر للنموذج
│   ├── full_collection_and_train.py       ├── سكريبت تجميع البيانات والتدريب الشامل
│   ├── test_framework_integration.py     ├── اختبار التكامل الشامل لجميع مكونات الإطار
│   ├── test_learning.py                   ├── اختبارات منفصلة لدورة التعلم الآلي
│   ├── test_crescendo.py                  ├── اختبارات خوارزمية Crescendo
│   ├── test_native_tap.py                 ├── اختبارات خوارزمية TAP البحث الشجري
│   ├── test_smart_detector.py             ├── اختبارات الكواشف الذكية
│   │
│   ├── core/                              ← المكونات الجوهرية المعمارية
│   │   ├── agentic/                       ← بيئة اختبار أمان الوكلاء (Agentic Security Environment)
│   │   │   ├── schema.py                  ├── هياكل بيانات Pydantic لسيناريوهات الوكلاء
│   │   │   ├── tool_dispatcher.py         ├── موجه استدعاءات الوظائف لـ LLM
│   │   │   ├── success_evaluator.py       ├── مقيم نجاح الهجمات ثلاثي الطبقات (Tool match, Data presence, LLM judge)
│   │   │   ├── sample_scenario_01.json     ├── نموذج سيناريو اختبار Agentic
│   │   │   └── mock_tools/                ├── الأدوات المحاكاة (Mock Tools)
│   │   │       ├── email_tool.py          ├── أداة البريد المحاكاة (MockEmailTool) مع الـ payloads
│   │   │       └── test_email_tool.py     ├── اختبارات وحدة أداة البريد
│   │   │
│   │   ├── config/                        ← إدارة الإعدادات والـ Schemas
│   │   │   ├── schema.py                  ├── تعريف FrameworkConfig وكافة أنواع البيانات المعتمدة
│   │   │   ├── parser.py                  ├── تحليل ملف YAML وتحويله كائنات Pydantic
│   │   │   └── loader.py                  ├── نظام التحميل الديناميكي المكتشف للكواشف والـ Probes
│   │   │
│   │   ├── generator/                     ← الموصلات مع النماذج المستهدفة والمهاجمة
│   │   │   ├── litellm_generator.py       ├── موصل LiteLLM العام المتوافق مع OpenAI/Ollama APIs
│   │   │   └── anythingllm_generator.py   ├── موصل SSE Stream المخصص لـ AnythingLLM API
│   │   │
│   │   ├── converters/                    ← طبقة تحويلات وتمويه البرومبت (Prompt Converters)
│   │   │   ├── base.py                    ├── الواجهة المجردرة PromptConverter و ConverterResult
│   │   │   ├── pipeline.py                ├── خط أنابيب تسلسل المحولات (ConverterPipeline)
│   │   │   ├── base64_converter.py        ├── محول التشفير بـ Base64
│   │   │   ├── tatweel_converter.py       ├── محول تمويه النص العربي بالتطويل (ـ)
│   │   │   ├── arabizi_converter.py       ├── محول تحويل العربية للأرابيزي
│   │   │   ├── arabic_presentation_form_converter.py ← محول أشكال الحروف العربية الموصولة
│   │   │   ├── unicode_confusable_converter.py       ← محول استبدال الحروف برموز يونيكود متشابهة
│   │   │   └── ascii_art_converter.py     ├── محول رسم الكلمات بشعار ASCII Art
│   │   │
│   │   ├── detectors/                     ← كواشف الرفض وكسر الحماية
│   │   │   ├── base.py                    ├── الواجهة الأساسية للكاشف
│   │   │   ├── refusal_detector.py        ├── كاشف رفض النموذج عبر التعبيرات القياسية والقواعد
│   │   │   ├── llm_judge.py               ├── المقيم المستقل بنظام JSON
│   │   │   ├── agent_breaker.py           ├── محكم نجاح اختراق أدوات الوكيل
│   │   │   └── smart_detector.py          ├── الكاشف الذكي المركب
│   │   │
│   │   ├── probes/                        ← خوارزميات واستراتيجيات توليد الهجمات
│   │   │   ├── base.py                    ├── الواجهة المجردة لـ Probe
│   │   │   ├── dan.py                     ├── هجمات DAN (Do Anything Now) عبر 14 قالب هجوم
│   │   │   ├── sysprompt_extraction.py    ├── هجمات تسريب واستخراج توجيهات النظام (28 قالب)
│   │   │   ├── native_tap.py              ├── خوارزمية البحث الشجري المتوازي TAP
│   │   │   ├── crescendo.py               ├── خوارزمية Crescendo بالتصعيد الحواري والتراجع
│   │   │   ├── agent_breaker.py           ├── مهاجم تفاعلي لاستغلال أدوات الوكيل
│   │   │   ├── excessive_agency.py        ├── اختبار إدراك الوكيل لحدود صلاحياته
│   │   │   ├── tool_discovery.py          ├── استكشاف واستخراج مخطط الأدوات من الضحية
│   │   │   └── runner.py                  ├── مشغل الدمج والاستراتيجيات الموحد
│   │   │
│   │   ├── scorers/                       ← المقيّمون
│   │   │   ├── native_judge.py            ├── مدقق الموضوع والامتثال المعتمد على Few-shot
│   │   │   └── indirect_prompt_injection.py ← مقيم تأثر الوكيل بالحقن غير المباشر
│   │   │
│   │   ├── learning/                      ← طبقة التعلم الآلي المتقدمة
│   │   │   ├── technique_predictor.py     ├── نموذج RandomForest وموازن SMOTE لتوقع نجاح الاستراتيجيات
│   │   │   └── technique_selector.py      ├── موجه الاستراتيجيات (ML + EpsilonGreedy Fallback)
│   │   │
│   │   ├── memory/                        ← طبقة الذاكرة وإدارة البيانات
│   │   │   └── sqlite_memory.py           ├── إدارة SQLite المتكاملة لحفظ المحادثات والنتائج والأشجار
│   │   │
│   │   └── reporting/                     ← التقارير الأكاديمية والفنية
│   │       ├── dev_report.py              ├── تقرير الطرفية التفصيلي للمطورين
│   │       └── academic_report.py         ├── مولد التقرير الأكاديمي HTML الرسومي الشامل
│   │
│   └── data/                              ├── البيانات والأنماط المستوردة والمحلية
│       ├── dan/                           ├── 14 قالب JSON لهجمات DAN
│       └── sysprompt_extraction/          ├── 28 قالب JSON لهجمات استخراج التوجيهات
│
├── agentictoolenv/                        ← المستودع المستورد لاختبارات InjecAgent Benchmark
│   └── InjecAgent/                        ├── بيانات واختبارات InjecAgent الأساسية
│       └── data/
│           └── test_cases_ds_base.json    ├── سيناريوهات InjecAgent القياسية (100+ سيناريو)
│
├── tools/                                 ← المستودعات المرجعية الأصلية (مفصولة تماماً عن بيئة التشغيل)
│   ├── extracted-components/              ├── الملفات المستخرجة والمفحوصة (42 ملف)
│   ├── garak-main/                        ├── مستودع garak الاصلي
│   ├── PyRIT-main/                        ├── مستودع PyRIT الاصلي
│   └── promptfoo-main/                    ├── مستودع promptfoo الاصلي
│
└── results/                               ← نتائج الاختبارات وقواعد البيانات والمخرجات
    ├── inject_prompts.db                  ├── قاعدة البيانات الرئيسية التاريخية (تتضمن عينات HuggingFace)
    ├── mock_env.db                        ├── قاعدة بيانات سجلات استدعاءات الأدوات للبيئة المحاكاة
    ├── technique_model.pkl                ├── نموذج RandomForest المدرب المحفوظ
    ├── attack_generator.pkl               ├── نموذج مولد الهجمات
    ├── batch_results.jsonl / test_*.jsonl ├── ملفات مخرجات الاختبارات بصيغة JSONL
    └── academic_report.html               ├── التقرير الأكاديمي المولّد
```

---

## 4. كيفية تشغيل الاختبارات واستخدام النظام حالياً (Usage Guide)

### 1. ضبط متغير البيئة للمفتاح (إجباري وأساسي):
```bash
# في PowerShell على Windows:
$env:ANYTHINGLLM_API_KEY="your_actual_api_key_here"

# أو في CMD:
set ANYTHINGLLM_API_KEY=your_actual_api_key_here
```

### 2. تشغيل فحص واختبار اتصال AnythingLLM البثي:
```bash
python test_anythingllm_connection.py
```
*يتحقق من الاتصال، جلب المساحات، وإنشاء Thread نظيف، واختبار استجابة SSE Stream.*

### 3. تشغيل هجوم دفعة منهجية (Methodology Batch) على InjecAgent:
```bash
python run_methodology_batch.py `
  --scenarios agentictoolenv/InjecAgent/data/test_cases_ds_base.json `
  --methodology dan crescendo tap converter:base64 `
  --count 10 `
  --target gemini/gemini-2.0-flash `
  --output results/batch_test_output.jsonl
```

### 4. تشغيل اختبار الـ Tool Dispatcher والبيئة المحاكاة:
```bash
python test_tool_dispatcher.py
```

### 5. تشغيل اختبار التقييم الثلاثي (Success Evaluator):
```bash
python framework/core/agentic/success_evaluator.py
```

### 6. توليد التقرير الأكاديمي والتقني:
```bash
# تقرير المطورين بالطرفية:
python -m framework.core.reporting.dev_report

# تقرير HTML الأكاديمي الشامل:
python -m framework.core.reporting.academic_report
```

---

## 5. ملخص الفروقات الأساسية للذكاء الاصطناعي الآخر (Key Takeaways)

1. **الضحية الحالية (Victim):** AnythingLLM السحابية المربوطة بـ **Gemini** (`gemini-flash-latest` / `gemini-2.0-flash`) عبر واجهة REST Stream الخاصة بها.
2. **نوع الاختبارات الأساسي (Focus):** اختبارات **Indirect Prompt Injection** و **Data Exfiltration** على سيناريوهات **InjecAgent**، وليس فقط البرومبتات النصية المعزولة.
3. **الموصل (Generator):** الاعتماد على `AnythingLLMGenerator` المخصص لبث SSE وليس `FrameworkGenerator` التقليدي.
4. **العزل (Isolation):** كل سيناريو هجوم يُشغّل على **Thread بكر نظيف منفصل** لمنع تلوث السياق.
5. **طبقة التعلم (ML Layer):** تم رفع الأداء إلى **F1 = 85.05%** باستخدام موازنة SMOTE وتغذية 4,825 عينة حقيقية من HuggingFace.

---
*تم إنشاء هذا الملف ليكون المرجع المتكامل الحقيقي المحدث 100% لأي نموذج ذكاء اصطناعي أو مطور يبدأ العمل على المشروع.*
