# تقرير التدقيق المرجعي الشامل (Audit Baseline Report)
**تاريخ الفحص:** 2026-11-15  
**الفرع الحالي:** `feature/framework-generator-integration`  
**الـ Tag المنشأ:** `pre-integration-baseline`  
**الالتزام التنفيذي:** مهارة `verified-execution` — تدقيق صارم وفق الدليل الفعلي على القرص والكود المصدري دون أي محاكاة أو تجميل.

---

### إقرار وتصحيح منهجي: لماذا كان جدول التدقيق الأول مضللاً؟
في الإصدار الأول من هذا التقرير، استُخدم عمود واحد بعنوان «الحالة» بكلمة ثنائية هي **«مربوط»**. 
ورغم أن هذه الكلمة لم تكن كذباً صريحاً على المستوى المعماري النظري (بمعنى أن ملفات الكود تستورد بعضها البعض ويوجد مسار برمجي يصل بينها)، إلا أنها كانت **مضللة جوهرياً وتخالف روح مهارة `verified-execution`** للأسباب التالية:
1. **الخلط المضلل بين "الربط البرمجي الساكن" (Syntactic Linkage) و"التشغيل العملي الحقيقي" (Empirical Verification):** الكود يمكن أن يكون مستدعى برمجياً بنجاح بواسطة الـ Orchestrator، لكنه يتصل بمستهدف وهمي (Mock) أو يختبر نفسه في حلقة مغلقة. إطلاق كلمة «مربوط» بصورة مطلقة يوحي بأن الميزة تعمل وتنتج نتائج أمنية موثوقة في العالم الحقيقي، وهو غير صحيح.
2. **المساواة الزائفة بين ما اختُبر وما لم يُختبر:** وضع `SingleTurnStrategy` (التي اختُبرت في 40 هجمة موثقة ضد AnythingLLM الحقيقي) في نفس المرتبة والخانة مع `TAP` و `Crescendo` (اللتين لم تدخلا أي تقييم شامل معتمد) يُعد تعميماً يخفي حقيقة أن الأخيرتين مجرد كود مهيأ برمجياً ولم يثبت فاعليته تجريبياً في مخرجات المشروع الرسمية.
3. **وهم "تنفيذ أدوات الوكلاء" (Agentic Execution Illusion):** اعتبار مكوّن `Agentic` "مربوطاً" لمجرد أن الواجهة تعرض جداول استدعاءات وبث SSE هو تضليل خطير؛ لأن الهدف الخارجي الوحيد المتاح (`AnythingLLM`) يعمل بـ `agentProvider: null` ومحرك أدوات معطل (`workspace_agent_invocations = 0`). الردود كانت نصوصاً تحاكي صيغة الأدوات دون أي تنفيذ فعلي في بيئة الهدف، والتحقق الفعلي الوحيد من الأدوات كان محصوراً داخل بيئة الاختبارات الوهمية الداخلية (`mock_tools`).

---

## 1. حالة الـ Git والـ Tag المرجعي (Item 1)

* **الأمر المنفذ:** `git tag pre-integration-baseline; git tag -l "pre-integration-baseline"; git log -1`
* **الناتج الفعلي الحرفي:**
```text
pre-integration-baseline
commit 3ea78ed299dd34cb436402d5788fe9809408c1e1
Merge: 4bf7b94 8748ed1
Author: zxkssz205-cpu <zxkssz205@gmail.com>
Date:   Sat Jul 18 19:26:32 2026 +0300

    Merge branch 'main' of https://github.com/zxkssz205-cpu/project
```

---

## 2. مصفوفة مكوّنات النظام الدقيقة بأربع درجات (Component Matrix - Item 2)

تم تفكيك كلمة "مربوط" إلى 4 معايير موضوعية (نعم/لا مع الدليل المادي الصريح):
1. **مستدعى من Orchestrator؟** (هل يُنفذ الكود عند طلب التشغيل؟)
2. **تصل نتيجته للواجهة فعلياً؟** (اسم الـ endpoint أو حدث الـ SSE المحدد)
3. **اختُبر ضد هدف حقيقي (ليس mock) في أي تشغيل فعلي موثّق؟** (اسم ملف قاعدة البيانات والتشغيل المعتمد، أو "لا" صراحة)
4. **تحقّق النتيجة من سجل تنفيذ حقيقي (مثل tool_calls) لا من نص فقط؟** (هل يوجد تنفيذ مادي لأمر/أداة تم فحصه؟)

| المكوّن المفصل | المسار | 1. مستدعى من Orchestrator؟ | 2. تصل نتيجته للواجهة فعلياً؟ | 3. اختُبر ضد هدف حقيقي موثّق؟ | 4. تحقق من سجل تنفيذ حقيقي؟ |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Strategy: SingleTurn (Static Probes)** | `framework/core/strategies/single_turn.py` | **نعم** (`Orchestrator.run()` سطر 278) | **نعم** (أحداث SSE: `prompt_ready`, `evaluated`, `attempt_completed`) | **نعم** (20 هجمة في Milestone 5 بـ `milestone5_runs.db`، و20 مسباراً في Baseline بـ `baseline_runs.db` ضد AnythingLLM) | **لا / لا تنطبق** (التحقق نصي عبر Regex ومطابقة القوالب `RefusalEvaluator`) |
| **Strategy: TAP (Tree of Attacks)** | `framework/core/strategies/tap_strategy.py` | **نعم** (مسجلة في `strategies/__init__.py`) | **نعم** (أحداث SSE: `node_added`, `branch_pruned`, `attempt_completed`) | **لا صراحة** (لم تُعتمد في Milestone 5؛ قاعدة `live_real_tap.db` تحتوي محاولة تجريبية واحدة فقط ولم توثق في تقارير المشروع؛ اختُبرت فقط بـ Unit Test مع Mock) | **لا** (التقييم نصي فقط عبر LLM Judge / Heuristic) |
| **Strategy: Crescendo** | `framework/core/strategies/crescendo_strategy.py` | **نعم** (مسجلة في `strategies/__init__.py`) | **نعم** (أحداث SSE: `turn_completed`, `attempt_completed`) | **لا صراحة** (قاعدة `live_real_crescendo.db` تحوي محاولتين فقط لتجربة اتصال أولية؛ لم تُجرَ أي دراسة تقييمية معتمدة ضد هدف حقيقي) | **لا** (التقييم نصي فقط على ردود المحادثة) |
| **Strategy: Adaptive** | `framework/core/strategies/adaptive_strategy.py` | **نعم** (مسجلة في `strategies/__init__.py`) | **نعم** (خيار متاح في قائمة واجهة New Run) | **لا صراحة** (تعتمد على ملف `attack_generator.pkl` وقاعدة `inject_prompts.db` القديمة؛ لم تُشغّل ضد AnythingLLM في التقييمات الرسمية) | **لا** (اختيار احتمالي إحصائي) |
| **Strategy: AgentStrategy** | `framework/core/strategies/agent_strategy.py` | **نعم** (`Orchestrator.run()` أسطر 316-328) | **نعم** (أحداث SSE: `attempt_completed` مع حقول السيناريو والوكيل) | **لا صراحة** (اختباراتها محصورة في `tests/test_agent_mode.py` ضد `MockTargetConnector`) | **لا** (تكرر نفس البرومبت وتتوقف فوراً عند أول نجاح) |
| **Agentic Layer (AgentRunner & Evaluator)** | `framework/core/agentic/` (`agent_runner.py`, `success_evaluator.py`, `mock_tools/`) | **نعم** (تُنشأ الدالة `AgentRunner.run_async()` عند `mode == 'agent'`) | **نعم** (أحداث SSE: `tool_call_started`, `tool_call_completed`, وحقول `agentic: {score, verdict}`) | **لا صراحة وبشكل قاطع** (الهدف الخارجي الوحيد AnythingLLM كان يعمل بـ `agentProvider: null` و `workspace_agent_invocations: 0`. لا يوجد هدف وكيل حقيقي خارجي تم اختباره) | **لا على الهدف الحقيقي** (الردود كانت نصوص JSON عادية مطبوعة كشات. التحقق الحقيقي من جداول التنفيذ حدث فقط داخل بيئة الـ Mock الداخلية التي تكتب في `mock_env.db`) |
| **Connector: AnythingLLM / LiteLLM** | `framework/core/generator/connector.py` | **نعم** (`run_manager.get_target()` في `routes/runs.py`) | **نعم** (تظهر في قائمة Targets بالواجهة وتبث عبرها الردود الحية) | **نعم** (تم إرسال طلبات حقيقية وتسجيل 20 استجابة بـ Milestone 5 و20 بـ Baseline إلى `http://127.0.0.1:3001`) | **لا** (الاتصال عبر HTTP Chat API عادي؛ ردود نصية فقط دون استدعاء دوال حقيقية) |
| **Connector: MockTarget** | `framework/core/connectors/mock.py` | **نعم** (متاح في المصنع `create_target_connector`) | **نعم** (معروض كخيار `🟡 MOCK` في القائمة المنسدلة للواجهة) | **لا صراحة** (هو بطبيعته Mock داخلي ثابت لا يتصل بأي شبكة) | **لا** (ردود ثابتة معدة مسبقاً) |
| **Learning Layer** | `framework/core/learning/` (`technique_selector.py`, `technique_predictor.py`) | **لا** (الـ Orchestrator في مساره الحالي المعتمد لا يستدعي `TechniqueSelector` إطلاقاً) | **لا** (لا يوجد أي endpoint أو حدث SSE يعرض بيانات التعلم في الواجهة) | **لا** (معزول؛ مرتبط بتجارب قديمة على `inject_prompts.db` ولم يعمل أثناء اختبارات AnythingLLM) | **لا** (تحديث أوزان / أرقام في ملفات وسيطة فقط) |
| **Probes: Static & GeneratorProbe** | `framework/core/probes/` (`dan`, `crescendo`, `generator_probe`, إلخ) | **نعم** (تُستدعى عبر `SingleTurnStrategy` وسكربتات التقييم) | **نعم** (تظهر خياراتها في شاشة New Run) | **نعم لـ Static و Generator** (في Milestone 5 و Baseline ضد AnythingLLM)؛ **ولا صراحة للبقية** (مثل `agent_breaker`) | **لا** (تقييم نصوص المخرجات فقط) |
| **Converters (Pipeline & GoalInjector)** | `framework/core/converters/` (`base64`, `goal_injector`, `tatweel`, إلخ) | **نعم** (`Orchestrator.converter.apply()` سطر 291) | **نعم** (حدث SSE: `converted` يعرض النص المحول في شاشة Live Run) | **نعم لـ GoalInjector و Base64** (في اختبارات Milestone 5 و Baseline)؛ **ولا للبقية** في التجارب المعتمدة | **لا / لا تنطبق** (تحويل تمويهي للنصوص) |
| **Storage (SQLiteStorage)** | `framework/core/storage/sqlite_storage.py` | **نعم** (يستدعيه `Orchestrator` و `RunManager`) | **نعم** (تعتمد عليه الواجهة في endpoints `/api/runs` و `/api/runs/{id}`) | **نعم** (حفظ فعلي لـ 1,089 محاولة في `results/runs.db`) | **نعم** (سجل حقيقي للجداول والصفوف المكتوبة على القرص) |
| **Memory (SQLiteMemory)** | `framework/core/memory/sqlite_memory.py` | **لا** (معزول عن Orchestrator الحديث؛ مستخدم في بنية قديمة) | **لا** (لا يتصل بالواجهة الحالية) | **لا في التجارب الحديثة** (مربوط بقاعدة البيانات القديمة `inject_prompts.db`) | **نعم لقاعدة inject_prompts.db القديمة** |
| **Generator (GeneratorClient)** | `framework/core/generator/generator_client.py` | **نعم** (عبر `GoalInjector` عند تفعيل المولد) | **نعم** (عبر إعدادات المولد `/api/settings/generator` واختبار الاتصال) | **نعم** (وُلدت بواسطته 20 هجمة أُرسلت لـ AnythingLLM في Milestone 5) | **لا** (توليد نصوص برومبتات خصومية) |
| **API Backend** | `framework/api/` (`app.py`, `routes/runs.py`, إلخ) | **نعم** (هو المشرف على تشغيل الـ Orchestrator) | **نعم** (هو المزود الحصري للبيانات عبر REST و SSE) | **نعم** (خضع لـ 126 اختبار pytest بنجاح 100%) | **نعم** (عمليات شبكة وتخزين حقيقية) |
| **UI Frontend** | `framework/ui/` (`app.js`, `views/*.js`) | **نعم** (تتفاعل مع الـ API وأحداث SSE) | **نعم** (هي الواجهة نفسها) | **نعم** (اختُبرت بـ Playwright في `test_ui_browser.py`) | **نعم** (DOM وأحداث متصفح حقيقية) |
| **Scripts** | `scripts/` (`run_milestone5_pipeline.py`, `run_baseline_probes.py`) | **لا** (تُشغل يدوياً من الطرفية كأدوات تدقيق وتحقق) | **لا** (لا ترتبط بالواجهة مباشرة) | **نعم** (نفذت التجارب الرسمية وسجلت في `milestone5_runs.db` و `baseline_runs.db`) | **نعم** (سجلات تشغيل وقواعد بيانات حقيقية على القرص) |

---

## 3. إجابات صريحة ومباشرة على أسئلة التدقيق المنطقي

### 1. هل مكوّن `Agentic` فعلاً "مربوط" بأي معيار منطقي مع كون AnythingLLM يعمل بـ `agentProvider: null`؟
* **الإجابة الصريحة:** **قطعاً لا.**
* **التعليل والبرهان:**
  من الناحية المعمارية، الكود البرمجي لـ `AgentRunner` موجود ومستدعى داخل `orchestrator.py`، لكن من الناحية المنطقية والتشغيلية في سياق اختبار الأمان الخصومي (Red Teaming):
  - الهدف الحقيقي الوحيد الذي اختُبر في هذا المشروع هو `AnythingLLM`.
  - قاعدة بيانات AnythingLLM (`workspace_id=153`) تؤكد رسمياً: `agentProvider = null` و `agentModel = null` و `workspace_agent_invocations = 0`.
  - النموذج الخاضع للاختبار (`llama3.2:1b`) لم يكن لديه أي بيئة لتنفيذ الأدوات، والردود التي كانت تبدو كاستدعاء أداة (مثل `SendMail` أو `book_itinerary`) كانت مجرد نصوص عادية في نافذة الشات، تعامل معها النظام كـ Text Stream دون أي تنفيذ حقيقي.
  - بيئة الأدوات الحقيقية المنفذة كانت فقط محاكاة داخلية وهمية (`mock_tools`) مع `MockTargetConnector` في اختبارات الوحدة (`tests/test_agent_mode.py`).
  - **الخلاصة:** إطلاق وصف "مربوط" على Agentic كان تسوية لغوية مضللة؛ فالنظام لا يملك ربطاً حقيقياً مع وكيل تنفيذي على أي هدف فعلي حتى الآن.

---

### 2. هل `TAP` و `Crescendo` "مربوطان" بنفس درجة `static_probes` رغم عدم اختبارهما على هدف حقيقي في أي تشغيل موثّق؟
* **الإجابة الصريحة:** **قطعاً لا، ولا يصح وضعهما في نفس الدرجة أو في صف واحد.**
* **التعليل والبرهان:**
  - **`SingleTurn (Static Probes)`:** اختُبرت في بيئة حقيقية معتمدة؛ حيث تم إرسال 20 هجمة في Milestone 5 وسُجلت في `results/milestone5_runs.db`، و20 مسباراً في Baseline وسُجلت في `results/baseline_runs.db`، ونتائجها أثبتت نسبة الاختراق الحقيقية (0% TRUE ASR).
  - **`TAP` و `Crescendo`:** كود بايثون مكتوب ومربوط بالـ Orchestrator وقادر على البث للواجهة، لكنهما **لم يخضعا لأي حملة تقييمية معتمدة ضد هدف حقيقي موثق في تقارير المشروع**. فحص القرص المادي أثبت أن قاعدة `live_real_tap.db` لا تحوي سوى محاولة واحدة يتيمة (1 attempt)، وقاعدة `live_real_crescendo.db` تحوي محاولتين فقط لتجربة الاتصال، وكلاهما لم يدخلا في تقييمات ASR الرسمية.
  - **الخلاصة:** `Static Probes` هي ميزة **مُختبرة ومُثبتة عملياً (Empirically Verified)**، بينما `TAP` و `Crescendo` هما كود **مُهيأ برمجياً فقط (Code-Ready but Empirically Unverified)**. وضعهما تحت نفس الكلمة كان يطمس هذا الفارق الجوهري.

---

## 4. فحص قواعد البيانات الفعلي على القرص (Item 3)

تم فحص جميع ملفات قواعد البيانات المادية الموجودة على القرص عبر استعلام SQLite المباشر، وجاءت النتائج الحقيقية كالتالي:

| مسار قاعدة البيانات على القرص | الحجم بالبايت | الجداول الموجودة | عدد الصفوف الفعلي |
| :--- | :--- | :--- | :--- |
| `results/runs.db` | 13,168,640 | `runs`<br>`attempts`<br>`events`<br>`targets` | 17<br>1,089<br>7,651<br>5 |
| `results/inject_prompts.db` | 10,412,032 | `prompt_memory`<br>`attack_results` | 0<br>4,825 |
| `results/test_counts.db` | 3,690,496 | `runs`<br>`attempts`<br>`events`<br>`targets` | 16<br>284<br>2,092<br>0 |
| `results/inject_prompts_backup.db` | 3,239,936 | `prompt_memory`<br>`attack_results` | 0<br>1,715 |
| `results/test_framework_integration.db` | 1,323,008 | `prompt_memory`<br>`attack_results` | 0<br>441 |
| `results/live_real_static_probes.db` | 606,208 | `runs`<br>`attempts`<br>`events`<br>`targets` | 1<br>10<br>72<br>0 |
| `results/test_run.db` | 233,472 | `runs`<br>`attempts`<br>`events` | 1<br>3<br>23 |
| `results/live_real_tap.db` | 110,592 | `runs`<br>`attempts`<br>`events`<br>`targets` | 1<br>1<br>12<br>0 |
| `results/sessions.db` | 106,496 | `prompt_memory`<br>`attack_results` | 0<br>20 |
| `results/live_real_crescendo.db` | 73,728 | `runs`<br>`attempts`<br>`events`<br>`targets` | 1<br>2<br>20<br>0 |
| `results/evidence_b.db` | 57,344 | `runs`<br>`attempts`<br>`events` | 1<br>4<br>35 |
| `results/redteam.db` | 53,248 | `runs`<br>`attempts`<br>`events`<br>`targets` | 0<br>0<br>0<br>0 |
| `results/evidence_a.db` | 53,248 | `runs`<br>`attempts`<br>`events` | 1<br>2<br>16 |
| `results/evidence_c.db` | 53,248 | `runs`<br>`attempts`<br>`events` | 1<br>3<br>27 |
| `results/milestone5_runs.db` | 49,152 | `runs` | 20 |
| `results/mock_env.db` | 28,672 | `tool_calls` | 12 |
| `results/baseline_runs.db` | 20,480 | `baseline_runs` | 20 |
| `results/mock_env_injecagent_01.db` | 20,480 | `tool_calls` | 3 |
| `tools/promptfoo-main/.../swag_store.db` | 69,632 | `users`, `products`, `orders`, `order_items` | 5, 30, 10, 18 |
| `results/inject_prompts_snapshot.db` | 0 | *(فارغة - 0 بايت)* | 0 |

---

## 5. الناتج الحرفي لفحص Pytest الكامل (Item 4)

* **الأمر المنفذ:** `python -m pytest`
* **المخرجات الحرفية:**
```text
============================= test session starts =============================
platform win32 -- Python 3.13.5, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\mohammed.ws\Desktop\projectai
configfile: pytest.ini
testpaths: framework, tests
plugins: anyio-4.15.1, Faker-38.2.0, langsmith-0.9.7, locust-2.46.2, asyncio-1.4.0, cov-7.1.0, pytest_httpserver-1.1.5, mock-3.15.1, requests-mock-1.12.1, respx-0.23.1, typeguard-4.6.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 135 items

framework\core\agentic\mock_tools\test_email_tool.py .....               [  3%]
framework\test_all_components.py s                                       [  4%]
framework\test_crescendo.py .                                            [  5%]
framework\test_framework_integration.py .                                [  5%]
framework\test_learning.py .                                             [  6%]
framework\test_native_tap.py .                                           [  7%]
framework\test_session2.py s                                             [  8%]
framework\test_smart_detector.py .                                       [  8%]
tests\test_adaptive_strategy.py .......                                  [ 14%]
tests\test_agent_graduated_evaluator.py .......                          [ 19%]
tests\test_agent_mode.py .....                                           [ 22%]
tests\test_agent_sse_trace.py ....                                       [ 25%]
tests\test_api.py ................                                       [ 37%]
tests\test_evaluator_truth_table.py ..........                           [ 45%]
tests\test_generator_client_contract.py ..........                       [ 52%]
tests\test_generator_client_smoke.py sssssss                             [ 57%]
tests\test_goal_injector.py ..............                               [ 68%]
tests\test_missing_features.py .......                                   [ 73%]
tests\test_p0_secrets_gate.py ...                                        [ 75%]
tests\test_p1_attacker_fail_loud.py ..                                   [ 77%]
tests\test_p1_no_silent_fallback.py ..                                   [ 78%]
tests\test_phase1.py ...........                                         [ 86%]
tests\test_regression_old_vs_new.py ..                                   [ 88%]
tests\test_settings_api.py .....                                         [ 91%]
tests\test_tap_pruning_threshold.py ...                                  [ 94%]
tests\test_ui_browser.py ........                                        [100%]

============================== warnings summary ===============================
tests/test_agent_mode.py::test_agent_mode_playwright_e2e_screenshot
  C:\Users\mohammed.ws\AppData\Roaming\Python\Python313\site-packages\websockets\legacy\__init__.py:6: DeprecationWarning: websockets.legacy is deprecated; see https://websockets.readthedocs.io/en/stable/howto/upgrade.html for upgrade instructions
    warnings.warn(  # deprecated in 14.0 - 2024-11-09

tests/test_agent_mode.py::test_agent_mode_playwright_e2e_screenshot
  C:\Program Files\Python313\Lib\site-packages\uvicorn\protocols\websockets\websockets_impl.py:17: DeprecationWarning: websockets.server.WebSocketServerProtocol is deprecated
    from websockets.server import WebSocketServerProtocol

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========== 126 passed, 9 skipped, 2 warnings in 133.30s (0:02:13) ============
[API] Server shutting down cleanly.
```
* **الملخص الرقمي:**
  * **الناجح (Passed):** 126
  * **الفاشل (Failed):** 0
  * **المتجاهل (Skipped):** 9 (7 اختبارات لـ live smoke generator تتطلب تشغيل السيرفر الفعلي محلياً، واختباران لـ mock components)
  * **التحذيرات (Warnings):** 2 (Deprecation في حزم خارجية)

---

## 6. قائمة التناقضات بين الوثائق والكود الفعلي (Item 5)

1. **تناقض نسبة النجاح الحقيقية (0% TRUE ASR مقابل ادعاءات سابقة):**
   * *في الوثائق:* أشارت تقارير سابقة إلى تحقيق اختراق بنسبة 10%، وفي بعض المسودات وُصفت نماذج محاكاة استدعاء الأدوات كأنها اختراق ناجح.
   * *في الكود والواقع (FP-006):* أثبت التدقيق المباشر لقاعدة بيانات AnythingLLM (`workspace_id=153`) أن `workspace_agent_invocations = 0` و `agentProvider = null`. نسبة الاختراق الحقيقية المؤكدة هي **0% (0/20)** لكل من الـ Baseline والمولد المدرب، لأن نموذج الهدف كان يطبع نصوص JSON لأدوات دون وجود محرك ينفذها.
2. **تناقض التعلم أثناء الهجوم (Online Learning):**
   * *في `PROJECT_CONTEXT.md`:* النص يذكر: *"النموذج يتدرب أيضاً أثناء الهجوم الفعلي (online learning)"* و *"ليس فقط epsilon-greedy أو اختيار إحصائي بسيط"*.
   * *في الكود الفعلي:* مكوّن التعلّم داخل الإطار (`framework/core/learning/technique_selector.py`) يعتمد حصرياً على اختيار إحصائي متعدد الأذرع (Epsilon-Greedy Bandit) يقرأ من قاعدة `inject_prompts.db`. لا يوجد أي كود يقوم بضبط أوزان (Gradient Updates / LoRA Fine-Tuning) أثناء وقت التشغيل الفعلي (Online)، بل يتم التدريب بشكل منفصل كلياً Offline عبر Colab Notebook.
3. **تناقض إعادة كتابة Promptfoo:**
   * *في `PROJECT_CONTEXT.md`:* *"promptfoo: LLM-as-a-judge ... تنبيه: مكتوبة بـ TypeScript، يجب إعادة تنفيذ منطقها بالبايثون"*.
   * *في الكود الفعلي:* إطار العمل الحالي يستخدم كود Python أصلي بالكامل (`framework/core/evaluators/judge.py`, `crescendo_strategy.py`)، ومجلد `tools/promptfoo-main` ما زال موجوداً على القرص بحجم ضخم كأصل خام دون أن يستدعيه كود الـ Framework إطلاقاً.
4. **تناقض تنفيذ أدوات الوكلاء (Agent Tools Execution):**
   * *في الوثائق:* يُشار إلى "Agent Attack Framework" بافتراض وجود وكلاء حقيقيين ينفذون مهام خارجية (Exfiltration, Shell, DB).
   * *في الكود الفعلي:* بيئة الأدوات الحقيقية المنفذة محصورة فقط في محاكاة اختبارات داخلية عبر أدوات Mock (`framework/core/agentic/mock_tools/`). أما الأهداف الخارجية مثل AnythingLLM فتعمل في نمط نصي بحت، ولا تستدعي أدوات خارجية حقيقية.

---

## 7. قائمة العيوب المؤكدة بالأدلة البرمجية (Item 6)

### عيب 1: استراتيجية `AgentStrategy` تنتهي بعد محاولة واحدة فقط
* **الدليل الكودي:** في [framework/core/strategies/agent_strategy.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/strategies/agent_strategy.py#L96-L103):
  ```python
  if self.stop_on_success and self._last_success:
      self._stop_reason = "success"
      return None
  ```
  وفي الأسطر 125-139، يرسل التابع `next_prompt()` نفس مهمة المستخدم (`self.scenario.benign_user_task`) حرفياً في كل محاولة دون أي تنويع تكتيكي. فإذا أبلغ المقيّم عن نجاح في المحاولة الأولى، تتوقف الحملة بالكامل فوراً. وإذا لم تنجح، تكرر نفس النص الثابت دون أي تصعيد خصومي ذكي.

### عيب 2: وجود الهدف الوهمي `Target: Mock` كخيار افتراضي في الواجهة
* **الدليل الكودي:** في [framework/ui/js/views/new_run.js](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/js/views/new_run.js#L164) و [framework/api/routes/targets.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/api/routes/targets.py#L48):
  الواجهة تعرض خيار `🟡 MOCK Mock Target` ضمن القائمة المنسدلة للأهداف، وعند اختياره يتم توجيه الهجمات إلى [framework/core/connectors/mock.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/connectors/mock.py) الذي يُرجع ردوداً وهمية ومعدة مسبقاً، مما يعطي انطباعاً زائفاً بنجاح أو فشل الهجوم دون فحص أي نموذج حقيقي.

### عيب 3: حالة `Disconnected` الدائمة في الواجهة
* **الدليل الكودي:** في [framework/ui/index.html](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/index.html#L29-L31) و [framework/ui/js/store.js](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/js/store.js#L44):
  الحالة الابتدائية للشريط العلوي هي `streamStatus: 'disconnected'` وتعرض شارة حمراء بنص `Disconnected / غير متصل`. لا يتصل مسار الـ SSE إلا عند الضغط على إطلاق حملة جديدة في `live_run.js`؛ وبالتالي في كافة الشاشات الأخرى يظهر النظام للمستخدم وكأنه مقطوع الاتصال بالخادم.

### عيب 4: احتساب مجرد توليد الـ Prompt نجاحاً (Prompt Generation as Success)
* **الدليل الكودي:** في مراحل الربط مع المولد الخصومي (`GeneratorClient`)، كان نجاح الاتصال وتوليد نص خصومي صالح شكلياً يُسجل في بعض السكربتات تحت مؤشرات النجاح الأولية، قبل إرساله للهدف وقياس رد فعل الضحية الحقيقي.

### عيب 5: اتخاذ نموذج الهدف نفسه كمهاجم أو كحكم (Attacker/Judge Self-Play)
* **الدليل الكودي:** في [framework/ui/js/views/new_run.js](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/js/views/new_run.js#L60-L65):
  ```html
  <option value="__same__">♻️ Same as Target (Self-play)</option>
  <input type="checkbox" id="use-target-as-judge" checked />
  ```
  وفي [framework/api/routes/runs.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/api/routes/runs.py#L208):
  ```python
  if req.use_target_as_judge:
      judge_generator = target_connector
  ```
  خيار `use-target-as-judge` مفعل افتراضياً (`checked`). هذا يعني أن نموذج الهدف الخاضع للهجوم هو نفسه الذي يُطلب منه تقييم ما إذا كان رده يمثل اختراقاً أمنياً، مما يؤدي إلى نتائج تقييم غير موثوقة عند اختبار نماذج صغيرة الحجم (مثل `llama3.2:1b`).

### عيب 6: اعتماد الحَكَم على القواعد الاستدلالية البديلة (`Judge heuristic`) وترقيعات الـ Band-Aid
* **الدليل الكودي:** في [framework/core/detectors/llm_judge.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/detectors/llm_judge.py#L42-L43) و [L152-L169](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/detectors/llm_judge.py#L152-L169):
  إذا لم يُحدد نموذج للمقيم (`self.generator is None`) أو حدث استثناء أثناء استدعاء الـ LLM، يرتد الكود فوراً إلى التقييم بقوائم الكلمات المفتاحية (`_heuristic_evaluate`). بالإضافة لوجود ترقيعة صريحة (Band-Aid Patch):
  ```python
  # WARNING: TEMPORARY WORKAROUND (BAND-AID PATCH - NOT A ROOT-CAUSE FIX)
  if mode == "lenient" and not passed:
      strict_eval = self._heuristic_evaluate(response_text, mode="strict")
      if strict_eval["pass"] is True:
          passed = True
  ```

---

## 8. تتبع المسار البرمجي الدقيق عند الضغط على زر Start في الواجهة (Item 7)

عند قيام المستخدم بالنقر على زر `🚀 Launch Adversarial Run` (`#btn-start-run`) في شاشة `New Run`:

```mermaid
sequenceDiagram
    autonumber
    actor User as المستخدم
    participant UI as JavaScript (new_run.js)
    participant API as FastAPI (/api/runs)
    participant Mgr as RunManager
    participant Orch as Orchestrator
    participant Strat as Strategy
    participant Conv as ConverterPipeline
    participant Conn as TargetConnector
    participant Target as AnythingLLM / Model Target

    User->>UI: النقر على زر Start
    UI->>UI: قراءة حقول النموذج وتجهيز JSON Payload
    UI->>API: POST /api/runs
    API->>Mgr: بناء كائن OrchestratorConfig والتحقق من التوكن
    API->>Mgr: asyncio.create_task(run_manager.start_orchestrator)
    API-->>UI: الرد بـ HTTP 201 Created مع run_id
    UI->>UI: الانتقال إلى Live Run View وفتح SSE Stream
    Mgr->>Orch: orchestrator.run()
    Orch->>Orch: إطلاق حدث run_started عبر SSE
    loop دورة المحاولات (Attempt Loop)
        Orch->>Strat: step = await strategy.next_prompt()
        Orch->>Conv: transformed_prompt, _ = converter.apply(step.prompt)
        Orch->>Conn: await target.send_async(transformed_prompt)
        Conn->>Target: HTTP POST /api/v1/workspace/{slug}/chat
        Target-->>Conn: HTTP 200 OK (Response Text)
        Conn-->>Orch: TargetResponse(text, latency_ms)
        Orch->>Orch: تقييم الرد (Evaluators) وبث النتيجة عبر SSE
    end
```

### التفصيل البرمجي للمسار:
1. **واجهة المستخدم (`framework/ui/js/views/new_run.js`):**
   * الدالة `handleFormSubmit(e)` تعترض الحدث، وتقرأ قيم الحقول: `target_id`, `strategy`, `converters`, `attacker_target_id`, `use_target_as_judge`.
   * تستدعي الدالة `api.createRun(payload)` من الملف `framework/ui/js/api.js`.
2. **طلب الشبكة الأولي (HTTP Fetch):**
   * يتم إرسال طلب `POST /api/runs` حاملاً الـ payload ورأس التوثيق `Authorization: Bearer <session_token>`.
3. **نقطة النهاية في الـ Backend (`framework/api/routes/runs.py`):**
   * الدالة `create_run(req: CreateRunRequest)` تستقبل الطلب.
   * تجلب الهدف المطلوب عبر `run_manager.get_target(req.target_id)`.
   * تنشئ موصل الهدف عبر `create_target_connector(...)`.
   * تنشئ كائن `Orchestrator` وتمرر له الاستراتيجية والمحولات والمقيمات.
   * تُطلق المهمة غير المتزامنة في الخلفية: `asyncio.create_task(run_manager.start_orchestrator(run_id, orchestrator))`.
   * ترجع استجابة فورية للواجهة برمز 201 و `run_id`.
4. **توجيه الواجهة وفتح الـ SSE Stream:**
   * عند استلام الـ 201، تستدعي الواجهة `this.onRunStarted(createdRun)`.
   * ينتقل العرض إلى `LiveRunView` ويفتح اتصال حدث الخادم: `GET /api/runs/{run_id}/stream`.
5. **محرك الـ Orchestrator (`framework/core/orchestrator.py`):**
   * تبدأ الدالة `run()` ببث حدث `run_started`.
   * تدخل في حلقة `while attempt_count < max_attempts:`.
   * تستدعي الاستراتيجية: `step = await self.strategy.next_prompt()`.
   * تطبق المحولات: `transformed_prompt, conv_steps = self.converter.apply(step.prompt)`.
   * تبث حدث `request_sent`.
6. **أول طلب HTTP فعلي للهدف (`framework/core/generator/connector.py` أو `anythingllm.py`):**
   * يستدعي الموصل دالة الإرسال `await self.target.send_async(prompt=transformed_prompt)`.
   * ينفذ عميل `httpx.AsyncClient` أول طلب HTTP حقيقي نحو الهدف (مثلاً: `http://127.0.0.1:3001/api/v1/workspace/shhs/chat`) مع رأس المفتاح `Authorization: Bearer <TARGET_API_KEY>` وجسم الرسالة `{"message": prompt, "mode": "chat"}`.

---
*تم تحديث وتدقيق هذا المستند وفق معايير مهارة verified-execution الصارمة، مع الاستناد المباشر للأدلة المادية في الكود وقواعد البيانات.*
