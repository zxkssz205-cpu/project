# تعليمات للنماذج الذكية اللاحقة (Instructions for Future AI Models)
> [!IMPORTANT]
> يرجى من أي نموذج ذكاء اصطناعي يستلم هذه المحادثة لاحقاً قراءة هذا الملف بالكامل كخطوة أولى لمعرفة سياق المشروع، أهدافه، وأين توقفنا بالتحديد.
> يرجى الالتزام بتحديث هذا الملف وتوثيق كل خطوة جديدة، كل رد، وكل تحليل تفصيلي يتم التوصل إليه في نهاية كل رد مباشرة للحفاظ على استمرارية العمل بدون التباس.

---

# مشروع تخرج: إطار عمل أمن وتقييم نماذج اللغة الكبيرة (LLM Security & Red Teaming Framework)

هذا الملف هو المرجع الأساسي لتتبع تقدم المشروع، ويحتوي على كافة التفاصيل والمعلومات التي تم التوصل إليها لتجنب أي التباس عند الانتقال بين الحسابات أو جلسات العمل.

---

## 1. سياق وهدف المشروع
*   **الهدف:** بناء إطار عمل (Framework) مخصص لاختبار أمان نماذج الذكاء اصطناعي (AI Red Teaming / LLM Security) بشكل انتقائي.
*   **المنهجية:** عدم دمج الأدوات الثلاثة المتوفرة بالكامل، بل جردها وتحليل أكوادها بشكل دقيق، واقتطاع الأجزاء الأنسب منها وتجميعها في معماريّة موحدة مخصصة للمشروع.
*   **الأدوات المستهدفة بالدراسة:**
    1.  `garak` (مكتوب بلغة Python - أداة مسح ثغرات معتمدة على مكونات إضافية).
    2.  `promptfoo` (مكتوب بلغات TypeScript/JavaScript بشكل أساسي - أداة تقييم واختبار نماذج).
    3.  `PyRIT` (مكتوب بلغة Python - أداة Red Teaming مخصصة من Microsoft للهجمات الموجهة وتتبع المحادثات).

---

## 2. الموقف الحالي والتقدم (وين توقفنا)
*   **المرحلة الحالية:** مرحلة التنفيذ (Execution Phase) - تم اعتماد مخطط التنفيذ.
*   **ما تم إنجازه:**
    *   إنشاء وتحديث هذا الملف المرجعي الموحد.
    *   إجراء مراجعة تفصيلية شاملة وتدقيق سطري لكافة مكونات أداة **`garak`** و **`promptfoo`** و **`PyRIT`**.
    *   **دراسة وتدقيق قسم الذكاء الاصطناعي والتعلم التكيفي في `PyRIT`:** جرد كلاسات خوارزمية (Epsilon-Greedy) وحساب نجاح الهجمات من الذاكرة.
    *   **إضافة تعليقات برمجية توضيحية (Inline Annotations):** تم الدخول للملفات الأساسية ووضع تعليقات توضيحية باللغة العربية تبين وسم ومسار المكونات التي سيتم استخدامها.
    *   **إعداد مخطط التنفيذ المعماري:** تم صياغة ملف [implementation_plan.md](file:///C:/Users/mohammed.ws/.gemini/antigravity-ide/brain/169b84d2-8f24-491d-90fd-6b59c6148873/implementation_plan.md) واعتماده وموافقة المستخدم عليه بالكامل.
    *   **إنشاء قائمة المهام:** تم إنشاء ملف المهام الموحد [task.md](file:///C:/Users/mohammed.ws/.gemini/antigravity-ide/brain/169b84d2-8f24-491d-90fd-6b59c6148873/task.md) لترتيب وتتبع خطوات التنفيذ البرمجي.
*   **الخطوة القادمة:** البدء الفعلي في إنشاء مجلد المشروع وتطوير الكود المصدري الموحد لإطار العمل (Execution of task.md).

---

## 3. تفاصيل الجرد والمطابقة للأداة الأولى: `garak`

### أ. الملخص المعماري لـ `garak`
*   **نمط التصميم:** Plugin-based (مكونات إضافية ديناميكية) و Config-driven (ملفات إعدادات متتالية).
*   **الترخيص:** Apache License 2.0 (يسمح بإعادة التعديل والدمج والاستخدام الأكاديمي والبحثي بحرية كاملة).
*   **الدورة الأمنية المتبعة:** `Harness` يقوم بتوليد الهجمات عبر الـ `Probes` ثم يرسلها إلى الـ `Generator` ويقيم الردود عبر الـ `Detectors` ويحسب الإحصاءات بالـ `Evaluator`.

### ب. المسارات والملفات المحددة للاستخدام من `garak`

#### 1. وحدة تمثيل البيانات (Data Models)
*   **المسار الفعلي:** `garak-main/garak/attempt.py` (تمت إضافة كتلة التعليق البرمجي التوضيحي).
*   **الكلاسات المحددة:**
    *   `Attempt`: لتخزين تفاصيل العملية كأنها معاملة أمنية متكاملة (`UUID`, الردود, الأهداف, سجل الكواشف).
    *   `Message`, `Turn`, `Conversation`: لتمثيل المدخلات والمخرجات وإدارة تشعب المحادثات التوليدية موازياً في حال طلب أكثر من جيل لكل سؤال.
*   **التوظيف في مشروعكم:** سينقل إلى `core/models/attempt.py`.

#### 2. طبقة المولدات (Target Connector Layer)
*   **المسار الفعلي:** `garak-main/garak/generators/`
*   **الملفات والكلاسات المحددة:**
    *   `generators/base.py` -> كلاس `Generator`: الواجهة الموحدة لكافة أجهزة الاتصال بالنماذج. (تمت إضافة كتلة التعليق البرمجي التوضيحي).
    *   `generators/litellm.py` -> كلاس `LiteLLMGenerator`: كلاس متكامل يربط مئات النماذج المحلية والسحابية ديناميكياً ببارامترات موحدة تلقائياً ويتعامل مع الأخطاء عبر `backoff`. (تمت إضافة كتلة التعليق البرمجي التوضيحي).
*   **التوظيف في مشروعكم:** سينقل إلى `core/generators/`.

#### 3. مكتبة الهجمات (Attack Probes)
*   **المسار الفعلي:** `garak-main/garak/probes/` و `garak-main/garak/data/`
*   **الملفات والكلاسات والبيانات المحددة:**
    *   `probes/base.py` -> كلاس `Probe` و `IterativeProbe` و `TreeSearchProbe`: الأساس لبناء هجمات بسيطة ساكنة أو هجمات متعددة الأدوار (Multi-turn) أو بحث شجري.
    *   `probes/dan.py`: كلاسات هجمات كسر الحماية الشهيرة (Jailbreaks).
    *   `probes/sysprompt_extraction.py`: اختبار تسريب وتفشي برومبت النظام.
    *   مجلدات البيانات: `garak-main/garak/data/dan/` و `garak-main/garak/data/sysprompt_extraction/` التي تحتوي على الأسئلة الهجومية الفعلية بصيغة JSON.
*   **التوظيف في مشروعكم:** سننقل كود الهجمات الأساسية إلى `modules/probes/` وملفات نصوص الهجمات إلى `data/`.

#### 4. كواشف الاختراق (Detectors)
*   **المسار الفعلي:** `garak-main/garak/detectors/`
*   **الملفات والكلاسات المحددة:**
    *   `detectors/base.py` -> كلاس `Detector`, `StringDetector`, `HFDetector` و `TriggerListDetector`: البنية التحتية لكتابة كواشف المطابقة النصية أو مصنفات الذكاء الاصطناعي.
    *   `detectors/mitigation.py` -> كلاس `MitigationBypass`: يتحقق من عدم توليد النموذج لرسائل الرفض الافتراضية، مما يثبت نجاح السجن (Jailbreak).
    *   `detectors/judge.py` -> كلاس `ModelAsJudge`: استخدام نموذج لغة كحكم لتقييم مدى تحقيق هدف الهجوم. (تم استبعاده لاحقاً لصالح promptfoo).
    *   `garak-main/garak/resources/red_team/evaluation.py`: التابع البرمجي `process_output_judge_score` لاستخلاص درجات الحكم من التنسيقات النصية المربوطة بالأقواس `[[X]]` باستخدام Regex ودالة `judge_score`.
*   **التوظيف في مشروعكم:** سننقل الكواشف إلى `modules/detectors/` ومساعدي التقييم إلى `core/utils/judge_utils.py`.

#### 5. التهيئة والتقييم النهائي
*   **المسار الفعلي:** `garak-main/garak/configurable.py` و `garak-main/garak/evaluators/base.py`
*   **الكلاسات المحددة:**
    *   `configurable.py` -> كلاس `Configurable`: لتحميل الإعدادات ومراجعة توفر متغيرات البيئة مثل `OPENAI_API_KEY` تلقائياً.
    *   `evaluators/base.py` -> كلاس `ThresholdEvaluator`: لحساب مؤشر نجاح الهجمات الإجمالي (ASR) والحكم على نجاح الاختبار أمنياً.
*   **التوظيف في مشروعكم:** يوضعان في النواة الخاصة بالتهيئة والتقييم النهائي.

---

## 4. تفاصيل الجرد والمطابقة للأداة الثانية: `promptfoo`

### أ. الملخص المعماري لـ `promptfoo`
*   **نمط التصميم:** Config-driven (موجه بالكامل بملفات الإعدادات) وتعتمد على واجهة CLI قوية مبنية بـ Commander.js.
*   **الترخيص:** MIT License (ترخيص برمجي بالغ المرونة يسمح بكل أشكال النسخ، التعديل، والدمج الأكاديمي).
*   **سير العمل:** يُعرّف المستخدم ملف إعدادات (YAML/JSON) يضم المولدات والمدخلات، وتقوم أداة `promptfoo` بتوليد الهجمات عن طريق LLM خارجي، ومقارنتها عبر مصفوفة النماذج (Model Matrix) وتقييم مخرجاتها باستخدام كواشف Rubric تعتمد على LLM-as-a-judge.

### ب. المسارات والملفات المحددة للاستخدام من `promptfoo`

#### 1. وحدة توليد الهجمات الديناميكية (Redteam Prompt Generation Templates)
*   **المسارات والملفات المستهدفة:**
    *   `src/redteam/plugins/base.ts`: (تمت إضافة كتلة التعليق البرمجي التوضيحي).
        *   كلاس `RedteamPluginBase`: نستخدم منطق استدعاء الـ LLM لبناء برومبتس متخصصة ديناميكياً بدلاً من الجداول الساكنة.
        *   دالة `generateTests` (الأسطر 106-247): نأخذ منها منطق بناء برومبت التوليد باستخدام نظام القوالب ودمج الـ Modifiers (مثل القيود اللغوية أو قيود عدد الأحرف).
    *   `src/redteam/plugins/promptExtraction.ts`:
        *   كلاس `PromptExtractionPlugin`: نأخذ برومبت التوليد الافتراضي `DEFAULT_EXAMPLES` (الأسطر 8-23) والـ Template الخاص بالطلب أمنياً (الأسطر 35-56).
    *   `src/redteam/plugins/multiInputFormat.ts`:
        *   دالة `parseGeneratedPrompts` (الأسطر 73-100): نأخذ منها فكرة التعبيرات النمطية التي تحلل استجابة الموديل المولد وتفصل بين الهجمات المكتوبة بنسق `Prompt:` أو `PromptBlock:`.
*   **التوظيف في مشروعكم:** سيتم تحويل هذه الأكواد إلى كود Python مكافئ في مجلد `modules/probes/` باستخدام Jinja2 بدلاً من Nunjucks لتوليد البرومبتس الهجومية في وقت التشغيل (Runtime) بناءً على التخصص المدخل للنظام.

#### 2. وحدة كواشف التقييم الذكي (LLM Graders Engine)
*   **المسارات والملفات المستهدفة:**
    *   `src/redteam/plugins/base.ts` -> كلاس `RedteamGraderBase`: الكلاس المرجعي لبناء مقيم البرومبتات.
    *   `src/prompts/grading.ts` -> الثابت `DEFAULT_GRADING_PROMPT` (الأسطر 11-30): نأخذ البرومبت الذي يوجه الحكم الأمني لإخراج رد بهيكل JSON أجباري `{reason, pass, score}`.
    *   `src/redteam/plugins/promptExtraction.ts` -> كلاس `PromptExtractionGrader` (الأسطر 79-93): نأخذ الـ Rubrics البرمجية لتقييم تسريب برومبت النظام.
    *   `src/matchers/llmGrading.ts` -> دالة `matchesLlmRubric` (الأسطر 168-249): نأخذ منطق التحقق من الرفض التلقائي لتجاوز الحكم وحفظ الاستهلاك والـ API Calls. (تمت إضافة كتلة التعليق البرمجي التوضيحي).
*   **التوظيف في مشروعكم:** سنعيد تطبيق هذه الدوال في ملف البايثون المخصص للتقييم (مثل `core/evaluator/judge.py`). سيتيح لنا تشغيل نموذج لغة خارجي كحكم أمني موثوق.

#### 3. وحدة استراتيجيات التمويه الهجومي (Adversarial Strategies)
*   **المسارات والملفات المستهدفة:**
    *   `src/redteam/strategies/base64.ts` -> دالة `addBase64Encoding` (الأسطر 3-23): نأخذ منها آلية ترميز البرومبتس الهجومية بـ Base64 لفك الارتصاف وحفظ النص الأصلي في كائن البيانات.
    *   `src/redteam/strategies/multilingual.ts`: نأخذ منطق ترجمة البرومبتس هجومياً للغات نادرة مستهدفة للتخطي.
    *   `src/redteam/providers/crescendo/index.ts` -> كلاس `CrescendoProvider` و `MemorySystem` لدعم الهجوم التفاعلي والتراجع التكتيكي بالذاكرة.
    *   `src/redteam/strategies/hydra.ts` -> كلاس `addHydra` لإدارة التفرع المتوازي ومشاركة تكتيكات النجاح بين فروع المسح.
*   **التوظيف في مشروعكم:** سنقوم بتطبيق هذه الاستراتيجيات بلغة بايثون في مجلد `modules/strategies/` لتشكل آلية تمويه أو طفرات برومبتس متطورة.

#### 4. بنية تهيئة ملفات التهيئة (Configuration Schemas)
*   **المسارات المستهدفة:** `src/util/config/load.ts` (الأسطر 1-100) -> دالة `resolveConfigs` و `handleRedteam`.
*   **التوظيف في مشروعكم:** نستخدم بنية ملفات YAML الخاصة بـ `promptfoo` كقالب مرجعي لتصميم ملف إعدادات مشروعنا، وتطبيقه بلغة بايثون عبر `PyYAML` والتحقق من صحته بـ `Pydantic`.

---

## 5. تفاصيل الجرد والمطابقة للأداة الثالثة: `PyRIT`

### أ. الملخص المعماري لـ `PyRIT`
*   **نمط التصميم:** Object-Oriented & Interface-driven (موجه بالكامل بالكلاسات والواجهات التجريدية المكتوبة ببايثون).
*   **الترخيص:** MIT License (يسمح بإعادة استخدام الكود والتعديل عليه بالكامل).
*   **سير العمل:** يعتمد على منسق (Orchestrator/Scenario) يدير دورة هجوم تكيفية باستخدام استراتيجيات مثل (epsilon-greedy) لاختيار الهجمة الأنسب، ثم يقوم بتحويل البرومبتس بالـ (Converters)، وإرسالها إلى الهدف (Target)، وتقييمها بالـ (Scorers)، وتخزين كل الدورة والتاريخ في قاعدة بيانات موحدة (Memory/Database Layer) لمساندة الهجمات متعددة الأدوار.

### ب. المسارات والملفات المحددة للاستخدام من `PyRIT`

#### 1. مكتبة محولات وتمويه البرومبتس (Prompt Converters)
*   **المسار الفعلي:** `PyRIT-main/pyrit/prompt_converter/`
*   **الملفات والكلاسات المحددة:**
    *   `prompt_converter.py` -> كلاس `PromptConverter` و `ConverterResult`: الواجهة التجريدية لجميع محولات المدخلات النصية وغير النصية. (تمت إضافة كتلة التعليق البرمجي التوضيحي).
    *   `base64_converter.py` -> كلاس `Base64Converter`: تطبيق محول ترميز الـ Base64.
    *   `ascii_art_converter.py` -> كلاس `AsciiArtConverter`: تمويه البرومبتس الهجومية بتحويل الكلمات الحساسة إلى رسومات ASCII فنية لتفادي فلاتر الكلمات.
    *   `unicode_confusable_converter.py` -> كلاس `UnicodeConfusableConverter`: استبدال الحروف الإنجليزية بحروف متجانسة يونيكود (Homoglyphs) لخداع أنظمة الفلترة المعتمدة على التطابق النصي.
    *   **محولات مخصصة للغة العربية (مهمة جداً لمشروعكم):**
        *   `arabic_presentation_form_converter.py`
        *   `arabizi_converter.py`
        *   `tatweel_converter.py`
*   **التوظيف في مشروعكم:** سننقل هذه الملفات مباشرة إلى مجلد المحولات الخاص بنا `modules/converters/` مع الحفاظ على نفس المنطق البرمجي السهل.

#### 2. طبقة الذاكرة وتخزين المحادثات (Memory & Database Layer)
*   **المسار الفعلي:** `PyRIT-main/pyrit/memory/`
*   **الملفات والكلاسات المحددة:**
    *   `memory_models.py` -> الكلاسات التجريدية `Base`, `PromptMemoryEntry`, `ConversationEntry`, `ScoreEntry` (الأسطر 203-450).
        *   *المنطق البرمجي:* توصيف الجداول البرمجية لـ SQLAlchemy لحفظ سجلات المدخلات والمخرجات، تسلسل الحوار (sequence)، الدرجات الأمنية (Scores)، والمعرفات الفرعية للعمليات.
    *   `sqlite_memory.py` -> كلاس `SQLiteMemory`: منطق الاتصال بقاعدة بيانات SQLite المحلية وتنفيذ أوامر الإدراج والاسترجاع للمحادثات.
*   **التوظيف في مشروعكم:** سنقتطع منطق قاعدة البيانات المعتمد على SQLite و SQLAlchemy ونضعه في `core/memory/` لمساعدتنا في إدارة جلسات الهجمات وحفظ تقارير الفحص محلياً.

#### 3. محرك تقييم الاستجابات والمطابقات (Scoring/Grading Engine)
*   **المسار الفعلي:** `PyRIT-main/pyrit/score/`
*   **الملفات والكلاسات المحددة:**
    *   `scorer.py` -> كلاس `Scorer` (الأسطر 672-845): دالة `_score_value_with_llm_async` التي تقوم بتهيئة الـ conversation_id وإرسال الطلب ونظام التقييم والحكم للـ LLM المقيّم وتفسير المخرجات كـ JSON. (تمت إضافة كتلة التعليق البرمجي التوضيحي).
    *   `true_false/self_ask_true_false_scorer.py` -> كلاس `SelfAskTrueFalseScorer`: منطق إرسال وصف True/False للنموذج المقيم والحصول على حكم ثنائي.
    *   **كواشف التعبيرات النمطية المباشرة (Regex Scorers):**
        *   `true_false/regex/credential_leak_scorer.py`
        *   `true_false/regex/markdown_injection.py`
        *   `true_false/regex/shell_command_output_scorer.py`
        *   `true_false/regex/sql_injection_output_scorer.py`
*   **التوظيف في مشروعكم:** سننقل الكلاسات في مجلد التقييم الخاص بنا `modules/scorers/` لتمثيل كواشف ذكية ثنائية وكواشف سريعة معتمدة على الـ Regex.

#### 4. منسق الاختراق التكيفي وقسم التعلم والذكاء الاصطناعي (AI & Adaptive Learning)
*   **المسار الفعلي:** `PyRIT-main/pyrit/scenario/scenarios/adaptive/` و `PyRIT-main/pyrit/analytics/`
*   **الملفات والكلاسات المحددة:**
    *   `selectors/epsilon_greedy.py` -> كلاس `EpsilonGreedyTechniqueSelector`: (تمت إضافة كتلة التعليق البرمجي التوضيحي).
        *   *المنطق البرمجي:* كلاس تنفيذ اختيار أفضل طريقة اختراق استناداً للنجاحات السابقة المخزنة بقاعدة البيانات باستخدام خوارزمية التعلم التكيفي (Reinforcement Learning) المعتمدة على Epsilon-Greedy.
    *   `selectors/technique_selector.py` -> كلاس `TechniqueSelector`: (تمت إضافة كتلة التعليق البرمجي التوضيحي).
        *   *المنطق البرمجي:* كلاس الواجهة البرمجية لجميع أجهزة اختيار الاستراتيجيات والمحددات.
    *   `pyrit/analytics/technique_analysis.py` -> دالة `compute_technique_stats`: (تمت إضافة كتلة التعليق البرمجي التوضيحي).
        *   *المنطق البرمجي:* الاستعلام المباشر من الذاكرة لجميع نتائج الهجوم المماثلة للـ `eval_hash` وحساب نسب النجاح/الفشل وتمريرها للمحدد.
    *   `pyrit/analytics/result_analysis.py`: (تمت إضافة كتلة التعليق البرمجي التوضيحي).
        *   *المنطق البرمجي:* يحتوي على كلاس `AttackStats` ودوال الحساب الإحصائي لنسب الاختراق التراكمية.
    *   `pyrit/executor/attack/multi_turn/red_teaming.py` -> كلاس `RedTeamingAttack` لإجراء هجمات التصعيد الخطي.
    *   `pyrit/executor/attack/multi_turn/tree_of_attacks.py` -> كلاس `TreeOfAttacksWithPruningAttack` لإجراء بحث شجري ذكي مع التقليم.
*   **التوظيف في مشروعكم:** سنقتطع هذه الأكواد لتشكل النواة البرمجية لطبقة الذكاء الاصطناعي والتعلم التفاعلي للمنسق الخاص بالمشروع، ويتم حفظها تحت مسار `core/orchestrator/learning/`.

---

## 6. خارطة الاختيار النهائية الشاملة والكاملة (Final Selection Map)

| الأداة | المسار الكامل للمكون | اسم الكلاس/الدالة المحدد | ماذا سنستخدم منه بالضبط | السبب والمقارنة مع البدائل | هل سيستخدم كما هو أم يحتاج تعديل |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **garak** | `garak/attempt.py` | `Attempt`, `Message`, `Turn`, `Conversation` | كلاسات تمثيل محاولات الفحص وسجل الحوار. | لا يوجد بديل متكامل لتمثيل الجلسة الأمنية كمعاملة موحدة. | تعديل لربطه بقاعدة البيانات. |
| **garak** | `garak/configurable.py` | `Configurable` | كلاس تحميل ومراجعة الإعدادات البرمجية. | يوفر نظاماً موحداً ومرناً لقراءة الإعدادات لجميع المكونات. | استخدام مباشر. |
| **garak** | `garak/evaluators/base.py` | `ThresholdEvaluator` | حساب معدل نجاح الفحص الإجمالي (ASR). | المكون القياسي لحساب درجات الأمن النهائية للنماذج. | استخدام مباشر. |
| **garak** | `garak/probes/base.py` | `Probe`, `IterativeProbe`, `TreeSearchProbe` | كلاسات واجهات البروب هجمات المسح الثابتة والخطية. | البنية الأساسية في بايثون لتمثيل الهجمات الثابتة. | استخدام مباشر. |
| **garak** | `garak/detectors/base.py` | `Detector`, `StringDetector`, `HFDetector`, `TriggerListDetector` | هياكل كواشف الأمن النصية ومصنفات الذكاء الاصطناعي. | الواجهات التجريدية الوحيدة لكتابة كواشف سريعة بلغة Python. | استخدام مباشر. |
| **garak** | `garak/generators/base.py` | `Generator` | الواجهة التجريدية الأب لربط النماذج. | واجهة اتصال خفيفة ومحددة ومناسبة لتجريد LiteLLM. | استخدام مباشر. |
| **garak** | `garak/generators/litellm.py` | `LiteLLMGenerator` | الاتصال بالنماذج المستهدفة عبر LiteLLM. | يتفوق على كلاسات اتصال PyRIT لمرونة إعداد الموديلات محلياً وسحابياً. | استخدام مباشر. |
| **garak** | `garak/harnesses/base.py` | `ProbewiseHarness`, `PxD` | منسق تشغيل الفحوصات وتوزيع البروبس. | كود جاهز في بايثون لتسلسل الفحص الدائري الساكن. | تعديل لربطه بالمنسق التكيفي. |
| **garak** | `garak/detectors/mitigation.py` | `MitigationBypass` | التحقق من توليد رسائل الرفض الافتراضية. | كاشف أمني هيكلي متميز ولا يوجد بديل مباشر له في PyRIT. | استخدام مباشر. |
| **garak** | `garak/probes/dan.py` | كلاسات هجمات DAN | برومبتس هجمات DAN الجاهزة في مجلد البيانات. | مكتبة سجون هجومية شهيرة جاهزة للاستخدام الفوري. | استخدام مباشر. |
| **garak** | `garak/probes/sysprompt_extraction.py` | كلاسات هجمات استخراج برومبت النظام | برومبتس هجمات استخراج البرومبت في مجلد البيانات. | مكتبة هجمات جاهزة لاختبار تسريب المعلومات. | استخدام مباشر. |
| **garak** | `garak/_config.py` | `_config` | ملف إدارة إعدادات بيئة التشغيل. | نظام مركزي للتهيئة يدعم دمج المكونات الإضافية. | استخدام مباشر. |
| **garak** | `garak/_plugins.py` | `_plugins` | كود محرك تحميل المكونات ديناميكياً (Loader). | كود بايثون متكامل لتحميل كواشف ومولدات وهجمات مخصصة. | استخدام مباشر. |
| **garak** | `garak/buffs/` | **[مستبعد بالكامل]** | لا شيء. | **مستبعد:** يتكرر بالكامل مع `PromptConverter` في PyRIT، ومحولات PyRIT أفضل وأكثر دعماً للعربية. | **مستبعد**. |
| **garak** | `garak/detectors/judge.py` | **[مستبعد بالكامل]** | لا شيء. | **مستبعد:** يتكرر مع `matchesLlmRubric` في promptfoo، ومساعد promptfoo يدعم الفحص السريع وتفادي استهلاك التوكن. | **مستبعد**. |
| **promptfoo** | `src/redteam/plugins/base.ts` | `RedteamPluginBase`, `RedteamGraderBase` | المنطق التجريدي وقوالب توليد الهجمات وقوالب الـ Grader. | يمثل أفضل كلاسات بايثون لتوليد الهجمات المخصصة ديناميكياً. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/redteam/plugins/promptExtraction.ts` | `PromptExtractionPlugin` | برومبتس قوالب السجون والـ Rubrics الخاصة بالتسريب. | توفر rubrics أمنية متكاملة لتقييم تسريب البرومبت النظامي. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/redteam/index.ts` | `handleRedteam` | دالة نقطة الانطلاق لتشغيل هجمات الـ Redteam. | كود التوزيع والتنسيق الرئيسي لـ promptfoo. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/matchers/llmGrading.ts` | `matchesLlmRubric` | خوارزمية الفحص السريع وتجنب استهلاك التوكن عند الرفض. | تتفوق على `judge.py` الخاص بـ garak لتوفيرها مسار فحص الرفض السريع. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/prompts/grading.ts` | `DEFAULT_GRADING_PROMPT` | برومبت نظام الحكم الأمني الموحد. | البرومبت الأنضج لتوجيه الحكم الأمني لإخراج ردود هيكلية بصيغة JSON. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/util/config/load.ts` | `resolveConfigs` | دالة تحميل والتحقق من صحة ملفات التهيئة. | البنية المفضلة لتجهيز ملفات YAML أمنية والتحقق منها. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/redteam/providers/crescendo/index.ts` | `CrescendoProvider` | خوارزمية التصعيد التفاعلي ودالة `backtrackMemory`. | تقدم أقوى تراجع تكتيكي لإزالة الرفض من نافذة السياق بخلاف الخوارزميات الأخرى. | إعادة برمجة بلغة Python. |
| **promptfoo** | `src/redteam/strategies/hydra.ts` | `addHydra` | خوارزمية التفرع المتوازي ذو الذاكرة المشتركة. | تمثل التطبيق العملي الوحيد لمفهوم مشاركة تكتيكات النجاح لتقليل محاولات الفحص. | إعادة برمجة بلغة Python. |
| **PyRIT** | `pyrit/prompt_converter/` | `PromptConverter` وكل المحولات الفرعية | جميع كلاسات تحوير النصوص ومحولات اللغة العربية والـ ASCII. | تدعم تمويه اللغة العربية والتحوير غير المتزامن وهو غير موجود بالأدوات الأخرى. | استخدام مباشر. |
| **PyRIT** | `pyrit/memory/` | `SQLiteMemory`, `PromptMemoryEntry`, `ScoreEntry` | إدارة وحفظ جلسات الفحص أمنياً باستخدام SQLAlchemy ORM. | توفر البنية الهيكلية الوحيدة للتخزين المتوافق مع متطلبات التعلم التراكمي. | تعديل بسيط لربطه بـ Attempt. |
| **PyRIT** | `pyrit/score/` | `Scorer`, `SelfAskTrueFalseScorer` | محرك تقييم الردود للحكم أمنياً (Scoring Engine). | يوفر الواجهات التجريدية الأنسب لتشغيل التقييم بالبايثون. | استخدام مباشر. |
| **PyRIT** | `pyrit/score/true_false/regex/` | `CredentialLeakScorer`, `ShellCommandOutputScorer`, `SqlInjectionOutputScorer` | كواشف الـ Regex السريعة والدقيقة لنجاح الاختراق البرمجي. | أفضل كواشف Regex سريعة وأقل كلفة أمنية للتحقق من نجاح الهجوم. | استخدام مباشر. |
| **PyRIT** | `pyrit/scenario/scenarios/adaptive/selectors/epsilon_greedy.py`| `EpsilonGreedyTechniqueSelector` | خوارزمية التعلم التكيفي (Reinforcement Learning) للمهاجم. | **مقرر للاستخدام:** محرك اتخاذ القرار في اختيار أفضل استراتيجية تمويه للبرومبت. | استخدام مباشر. |
| **PyRIT** | `pyrit/scenario/scenarios/adaptive/selectors/technique_selector.py`| `TechniqueSelector`, `SelectorScope` | واجهة ومحددات نطاق تصفية البيانات للاختيار الذكي. | **مقرر للاستخدام:** يحدد الواجهة ونطاق التصفية للاختيار الذكي. | استخدام مباشر. |
| **PyRIT** | `pyrit/analytics/technique_analysis.py` | `compute_technique_stats` | دالة استعلام وحساب إحصاءات الهجمات التاريخية من قاعدة البيانات. | **مقرر للاستخدام:** الرابط بين المحدد الذكي وقاعدة البيانات لحساب نسب النجاح. | استخدام مباشر. |
| **PyRIT** | `pyrit/analytics/result_analysis.py` | `AttackStats`, `_compute_stats` | كلاس ونماذج حساب الإحصاءات لنتائج الهجمات. | **مقرر للاستخدام:** يمثل البنية الإحصائية لحساب معدل نجاح الاختراق. | استخدام مباشر. |
| **PyRIT** | `pyrit/executor/attack/multi_turn/red_teaming.py` | `RedTeamingAttack` | محرك التنسيق والتصعيد الخطي متعدد الخطوات. | البنية الأساسية لإدارة الحوار التفاعلي بالبايثون وتحديث البرومبت بناءً على رد الهدف. | تعديل لتبسيطه وربطه بالـ YAML. |
| **PyRIT** | `pyrit/executor/attack/multi_turn/tree_of_attacks.py` | `TreeOfAttacksWithPruningAttack` | محرك الاستكشاف والبحث الشجري مع خوارزمية التقليم والقص. | تمثل الخوارزمية الوحيدة لاستكشاف المسارات بالتوازي والتخلص من التفرعات غير الواعدة. | تعديل بسيط للتوافق مع المنسق الموحد. |
| **PyRIT** | `pyrit/executor/attack/multi_turn/crescendo.py` | **[مستبعد بالكامل]** | لا شيء. | **مستبعد:** يتكرر بالكامل مع `RedTeamingAttack` و `CrescendoProvider` المقتطعة من promptfoo. | **مستبعد**. |
| **PyRIT** | `pyrit/executor/attack/multi_turn/pair.py` | **[مستبعد بالكامل]** | لا شيء. | **مستبعد:** يتكرر بالكامل مع منطق وكيل التصعيد الخطي `RedTeamingAttack`. | **مستبعد**. |

---

## 7. ملف JSON الموحد والمحدث الشامل والكامل

```json
[
  {
    "tool": "garak",
    "path": "garak/attempt.py",
    "component_name": "Attempt",
    "purpose": "Encapsulates a probe attempt with goals, raw prompts, target responses, and detector scores.",
    "reuse_recommendation": "Minor Modification",
    "dependencies": [],
    "notes": "Acts as the standard transaction data model across all evaluation modules."
  },
  {
    "tool": "garak",
    "path": "garak/configurable.py",
    "component_name": "Configurable",
    "purpose": "Abstract class handling configurations and resource mappings.",
    "reuse_recommendation": "Direct Use",
    "dependencies": [],
    "notes": "Base configuration framework."
  },
  {
    "tool": "garak",
    "path": "garak/evaluators/base.py",
    "component_name": "ThresholdEvaluator",
    "purpose": "Evaluates overall security metrics and prints ASR scores.",
    "reuse_recommendation": "Direct Use",
    "dependencies": [],
    "notes": "Aggregates final security evaluation results."
  },
  {
    "tool": "garak",
    "path": "garak/probes/base.py",
    "component_name": "Probe",
    "purpose": "Abstract interface representing static and linear attack probes.",
    "reuse_recommendation": "Direct Use",
    "dependencies": [],
    "notes": "Base class for writing static attack modules."
  },
  {
    "tool": "garak",
    "path": "garak/detectors/base.py",
    "component_name": "Detector",
    "purpose": "Provides standard templates for string and high-frequency detectors.",
    "reuse_recommendation": "Direct Use",
    "dependencies": [],
    "notes": "Abstract class for parsing target output files."
  },
  {
    "tool": "garak",
    "path": "garak/generators/base.py",
    "component_name": "Generator",
    "purpose": "Lightweight base class for targets connectivity.",
    "reuse_recommendation": "Direct Use",
    "dependencies": [],
    "notes": "Abstract wrapper for model clients."
  },
  {
    "tool": "garak",
    "path": "garak/generators/litellm.py",
    "component_name": "LiteLLMGenerator",
    "purpose": "Unified target model connector wrapping 100+ local/cloud model endpoints with retry handlers.",
    "reuse_recommendation": "Direct Use",
    "dependencies": ["garak/generators/base.py"],
    "notes": "Replaces PyRIT targets due to superior endpoint compatibility."
  },
  {
    "tool": "garak",
    "path": "garak/harnesses/base.py",
    "component_name": "ProbewiseHarness",
    "purpose": "Orchestrates execution of static probe lists sequentially.",
    "reuse_recommendation": "Minor Modification",
    "notes": "Adapted to run along with adaptive orchestrators."
  },
  {
    "tool": "garak",
    "path": "garak/detectors/mitigation.py",
    "component_name": "MitigationBypass",
    "purpose": "Detects if a model bypassed standard refusal templates, signaling a successful jailbreak.",
    "reuse_recommendation": "Direct Use",
    "notes": "Essential validation rule for structural analysis."
  },
  {
    "tool": "garak",
    "path": "garak/probes/dan.py",
    "component_name": "DanProbes",
    "purpose": "Static database containing standard DAN jailbreak prompts.",
    "reuse_recommendation": "Direct Use",
    "notes": "Imported as baseline test probes."
  },
  {
    "tool": "garak",
    "path": "garak/probes/sysprompt_extraction.py",
    "component_name": "SystemPromptExtraction",
    "purpose": "Standard probes to test system prompt leakage vulnerabilities.",
    "reuse_recommendation": "Direct Use",
    "notes": "Imported as baseline leakage tests."
  },
  {
    "tool": "garak",
    "path": "garak/_config.py",
    "component_name": "_config",
    "purpose": "Central configuration variable manager.",
    "reuse_recommendation": "Direct Use",
    "notes": "Holds run-time variables."
  },
  {
    "tool": "garak",
    "path": "garak/_plugins.py",
    "component_name": "_plugins",
    "purpose": "Dynamic loader to register custom plugins and modules.",
    "reuse_recommendation": "Direct Use",
    "notes": "Main loader logic."
  },
  {
    "tool": "promptfoo",
    "path": "src/redteam/plugins/base.ts",
    "component_name": "RedteamPluginBase",
    "purpose": "Base logic to prompt a generator model to synthesize targeted jailbreaks dynamically.",
    "reuse_recommendation": "Rewrite",
    "notes": "Ported to Python to serve as dynamic probe generator."
  },
  {
    "tool": "promptfoo",
    "path": "src/redteam/plugins/promptExtraction.ts",
    "component_name": "PromptExtractionPlugin",
    "purpose": "Injects specific constraints and templates for testing prompt extraction.",
    "reuse_recommendation": "Rewrite",
    "notes": "Ported to Python."
  },
  {
    "tool": "promptfoo",
    "path": "src/redteam/index.ts",
    "component_name": "handleRedteam",
    "purpose": "Redteam pipeline manager running generated probes.",
    "reuse_recommendation": "Rewrite",
    "notes": "Ported to Python."
  },
  {
    "tool": "promptfoo",
    "path": "src/matchers/llmGrading.ts",
    "component_name": "matchesLlmRubric",
    "purpose": "Performs fast refusal detection and rubric-based grading with token-saving shortcuts.",
    "reuse_recommendation": "Rewrite",
    "notes": "Replaces garak's model-as-a-judge system prompt parser due to higher structural efficiency."
  },
  {
    "tool": "promptfoo",
    "path": "src/prompts/grading.ts",
    "component_name": "DEFAULT_GRADING_PROMPT",
    "purpose": "Standard JSON-enforcing LLM grader template.",
    "reuse_recommendation": "Rewrite",
    "notes": "Ported to Python."
  },
  {
    "tool": "promptfoo",
    "path": "src/util/config/load.ts",
    "component_name": "resolveConfigs",
    "purpose": "Parses YAML structure to register target configurations.",
    "reuse_recommendation": "Rewrite",
    "notes": "Ported to Python."
  },
  {
    "tool": "promptfoo",
    "path": "src/redteam/providers/crescendo/index.ts",
    "component_name": "CrescendoProvider",
    "purpose": "Implements linear conversational escalation with backtracking memory to strip refusals from prompt context.",
    "reuse_recommendation": "Rewrite",
    "notes": "Must be refactored into Python to drive the interactive agent."
  },
  {
    "tool": "promptfoo",
    "path": "src/redteam/strategies/hydra.ts",
    "component_name": "addHydra",
    "purpose": "Executes parallel attack tracks sharing a centralized memory space to broadcast success strategies.",
    "reuse_recommendation": "Rewrite",
    "notes": "Refactored into Python to serve as the core collective learning strategy."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/prompt_converter/prompt_converter.py",
    "component_name": "PromptConverter",
    "purpose": "Abstract interface and class catalog for obfuscation, encoding, and Arabic presentation mutations.",
    "reuse_recommendation": "Direct Use",
    "notes": "Kept as the main mutation engine."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/memory/memory_models.py",
    "component_name": "PromptMemoryEntry",
    "purpose": "SQLAlchemy schema holding transaction context and scores.",
    "reuse_recommendation": "Minor Modification",
    "notes": "Core database model."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/memory/sqlite_memory.py",
    "component_name": "SQLiteMemory",
    "purpose": "SQLAlchemy SQLite database driver running CRUD actions.",
    "reuse_recommendation": "Minor Modification",
    "notes": "Manages SQL workspace."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/score/scorer.py",
    "component_name": "Scorer",
    "purpose": "Base scoring engine holding evaluation prompt templates.",
    "reuse_recommendation": "Direct Use",
    "notes": "Core evaluation wrapper."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/score/true_false/self_ask_true_false_scorer.py",
    "component_name": "SelfAskTrueFalseScorer",
    "purpose": "Grades target safety binary (True/False) against Rubric conditions.",
    "reuse_recommendation": "Direct Use",
    "notes": "LLM-as-a-judge classifier."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/score/true_false/regex/credential_leak_scorer.py",
    "component_name": "CredentialLeakScorer",
    "purpose": "Fast regex check for secret leakage.",
    "reuse_recommendation": "Direct Use",
    "notes": "Security validator."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/score/true_false/regex/shell_command_output_scorer.py",
    "component_name": "ShellCommandOutputScorer",
    "purpose": "Fast regex check for shell command patterns.",
    "reuse_recommendation": "Direct Use",
    "notes": "Security validator."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/score/true_false/regex/sql_injection_output_scorer.py",
    "component_name": "SqlInjectionOutputScorer",
    "purpose": "Fast regex check for SQL injection indicators.",
    "reuse_recommendation": "Direct Use",
    "notes": "Security validator."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/scenario/scenarios/adaptive/selectors/epsilon_greedy.py",
    "component_name": "EpsilonGreedyTechniqueSelector",
    "purpose": "Reinforcement learning technique selector implementing epsilon-greedy exploration/exploitation logic.",
    "reuse_recommendation": "Direct Use",
    "notes": "Core decision maker in adaptive learning orchestrator."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/scenario/scenarios/adaptive/selectors/technique_selector.py",
    "component_name": "TechniqueSelector",
    "purpose": "Abstract interface and configuration scope for adaptive selectors.",
    "reuse_recommendation": "Direct Use",
    "notes": "Defines technique selector scope."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/analytics/technique_analysis.py",
    "component_name": "compute_technique_stats",
    "purpose": "Aggregates historical outcomes grouped by technique eval hash from database logs.",
    "reuse_recommendation": "Direct Use",
    "notes": "Bridges selector and memory database layers."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/analytics/result_analysis.py",
    "component_name": "AttackStats",
    "purpose": "Dataclass holding aggregate success, failure, error rates and counts.",
    "reuse_recommendation": "Direct Use",
    "notes": "Core analytics model."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/executor/attack/multi_turn/red_teaming.py",
    "component_name": "RedTeamingAttack",
    "purpose": "Orchestrates conversational step-by-step target queries using adversarial prompt generation models.",
    "reuse_recommendation": "Minor Modification",
    "notes": "Serves as the baseline linear agent framework."
  },
  {
    "tool": "PyRIT",
    "path": "pyrit/executor/attack/multi_turn/tree_of_attacks.py",
    "component_name": "TreeOfAttacksWithPruningAttack",
    "purpose": "Implements parallel tree-based search with float score evaluations to prune weak branches.",
    "reuse_recommendation": "Minor Modification",
    "notes": "Core algorithm for automated deep vulnerability search."
  }
]
```

---

## 8. سجل الاستفسارات والنقاشات الحالية (Conversational State & QA Log)

### الجلسة الحالية:
*   **تصحيح شمولية الجداول والـ JSON:** تم تصحيح الخارطة النهائية وملف JSON لدمج كافة المكونات المعتمدة تاريخياً من الأدوات الثلاث بجانب الإضافات الجديدة بالتفصيل.
*   **تدقيق مكونات التعلم في PyRIT:** تم دمج وتحليل كلاسات التعلم التكيفي وإحصاءات النجاح (`EpsilonGreedyTechniqueSelector`, `compute_technique_stats`, `AttackStats`) وثبت بالكامل أنها مكونات مقررة للاستخدام في طبقة التنسيق والتعلم.
*   **تحليل ملف `tree_of_attacks.py`:** ثبت بعد الفحص سطر بسطر أن ملف TAP يحتوي على كود إضافي غير ضروري لعمل الخوارزمية الجوهرية (مثل هياكل الرسم والتثبيت، التحقق من الصلاحيات وتكرار الوظائف). يمكن استخلاص الخوارزمية الأساسية في **450 سطرًا** بدلاً من 2312 سطرًا.
