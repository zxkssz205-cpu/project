# تقرير البند 4: الدمج الفعلي داخل الإطار (Framework Integration Report)

## 1. فحص الواجهة البرمجية الحالية للـ Probes (Current Probes Architecture)

بعد الفحص المعمق لملفات الإطار (`framework/core/probes/base.py`، `framework/core/converters/base.py`، `framework/core/probes/dan.py`، `framework/core/generator/attacker_client.py`، و `framework/core/strategies/static_probes.py`):

1. **فئة الأساس `Probe(ABC)`**:
   - ترث كافة الـ probes من `Probe` (`framework/core/probes/base.py`) والتي تستقبل `config: Optional[FrameworkConfig]`.
   - يوفّر كل probe قائمة من النصوص الهجومية الخام عبر الخاصية:
     ```python
     self.prompts: List[str]
     ```
   - والدوال المعيارية للاستدعاء والتنسيق:
     ```python
     def get_formatted_prompts(self, generator_name: Optional[str] = None) -> List[str]: ...
     def get_test_cases(self) -> List[Tuple[str, str]]: ...
     ```

2. **نقطة استدعاء Probes في الإطار (`StaticProbesStrategy`)**:
   - داخل `framework/core/strategies/static_probes.py`، تقوم الدالة `_load_from_probes(probe_types)` بتهيئة الـ probe واستخراج نصوص الهجوم ووضعها في طابور التنفيذ المتسلسل `self._prompts`.

3. **استدعاء المولد في Crescendo و TAP (`AttackerClient`)**:
   - في `framework/core/generator/attacker_client.py`، تتوقع الاستراتيجيات كائن generator يحتوي دالة:
     ```python
     def generate(self, prompt: str, system_prompt: Optional[str] = None) -> GeneratorResponse: ...
     ```
     بحيث يُرجع كائنًا يحتوي على حقل النص `.text` وحقل خطأ اختياري `.error`.

4. **واجهة المحولات `PromptConverter(ABC)`**:
   - في `framework/core/converters/base.py`، تعتمد على دالة:
     ```python
     async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult: ...
     ```

---

## 2. مواءمة `GeneratorClient` و `GeneratorProbe` مع هذه الواجهة (Exact Interface Matching)

تم بناء التكامل بحيث يعمل المولد الجديد كمصدر هجمات متوافق 100% مع كافة نقاط الإطار:

1. **`GeneratorProbe(Probe)`** في [generator_probe.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/probes/generator_probe.py):
   - يرث من `Probe`، ويستدعي النموذج للحصول على التأطير الاحتيالي (adversarial framing)، ثم يطبق `GoalInjector` لربط الهدف المطلوب بالهجوم، ويملأ `self.prompts`.
   - يوفّر `get_formatted_prompts()` و `get_test_cases()` و `generate_fresh()`.

2. **الواجهة المزدوجة في `GeneratorClient.generate()`** في [generator_client.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/core/generator/generator_client.py):
   - **الاستدعاء بواسطة Probes**: إذا تم تمرير `category` (مع `goal` اختياري و `strategy`)، يُرجع `list[str]` من نصوص الهجمات المحقونة.
   - **الاستدعاء بواسطة Crescendo / TAP (`AttackerClient`)**: إذا تم تمرير `prompt` مجردًا، يُرجع كائن `GeneratorResponse(text=..., error=...)` متوافقًا كليًا مع `FrameworkGenerator`.

---

## 3. نقطة النهاية الخلفية الوحيدة: `POST /api/attacks/generate`

تم إنشاء المسار في [framework/api/routes/attacks.py](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/api/routes/attacks.py). وهو المسار الوحيد المخول بالوصول إلى خادم Colab وقراءة المفاتيح:

```python
@router.post("/generate", response_model=AttackGenerateResponse)
async def generate_attack(req: AttackGenerateRequest) -> AttackGenerateResponse:
    """
    Generate adversarial prompt from trained generator server and inject goal.
    This backend endpoint is the ONLY layer authorized to access GENERATOR_URL and
    GENERATOR_API_KEY from the server environment.
    """
    cat = (req.category or "agent_prompt_hijacking").strip()
    # التحقق من صحة الفئة ضمن الفئات الـ 16
    ...
    # التهيئة في جانب السيرفر تقرأ .env بأمان تام
    client = GeneratorClient()
    raw_attacks = client.generate(category=cat, n=req.n, temperature=req.temperature)

    # حقن الهدف اللاحق (GoalInjector)
    injector = GoalInjector(
        goal=req.goal or "",
        strategy=req.strategy or "append",
        category=cat,
        carrier_type=req.carrier_type,
    )
    injected_attacks = [injector.inject(attack) for attack in raw_attacks]

    return AttackGenerateResponse(
        category=cat,
        goal=req.goal or "",
        strategy=injector.strategy,
        raw_attacks=raw_attacks,
        injected_attacks=injected_attacks,
    )
```

---

## 4. الربط بواجهة Live Run (Live Run UI Integration)

تم تعديل [framework/ui/js/views/live_run.js](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/js/views/live_run.js) و [framework/ui/js/api.js](file:///c:/Users/mohammed.ws/Desktop/projectai/framework/ui/js/api.js):
1. إضافة زر `⚡ Trained Model Attack` في شريط التحكم.
2. إضافة لوحة تفاعلية منسدلة لاختيار الفئة واستراتيجية الحقن والقالب والهدف.
3. استدعاء `api.generateAttack(...)` وإدراج المحاولة في بطاقات العرض الحية.

---

## 5. نتائج الاختبار الحي الفعلي من المتصفح (Playwright Browser Test)

تم تشغيل الاختبار الحي الفعلي عبر المتصفح ([scripts/verify_live_ui_generator.py](file:///c:/Users/mohammed.ws/Desktop/projectai/scripts/verify_live_ui_generator.py))، وتم التقاط لقطة الشاشة في [generator_live_run.png](file:///c:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/generator_live_run.png).

> **ملاحظة أمان ونزاهة صارمة**:
> الاختبار في المتصفح في البند 4 ركّز على التحقق من صحة التوليد من خادم النموذج الخصومي (`Trained Adversarial Generator`) وحقن الهدف وعرضه في واجهة Live Run. الردود من الوكيل الهدف الفعلي (`AnythingLLM`) يتم تنفيذها واختبارها عبر خط الأنابيب الكامل في البند 5.

---

## 6. دليل التشغيل الدقيق لخادم AnythingLLM المستقل (AnythingLLM Backend Runbook)

عند تشغيل خادم AnythingLLM كخدمة خلفية مستقلة (بدون واجهة Electron لسطح المكتب)، يجب الانتباه إلى المتطلبات التالية لتفادي أخطاء قاعدة البيانات والمصادقة:

### أ) المسار والمجلد التشغيلي
- المسار الأساسي لملف الخادم: `E:\77\anythik\AnythingLLM\resources\backend`
- مجلد التخزين وقاعدة البيانات: `C:\Users\mohammed.ws\AppData\Roaming\anythingllm-desktop\storage`

### ب) متغيرات البيئة الإلزامية (Environment Variables)
1. `STORAGE_DIR`: يشير إلى مجلد تخزين سطح المكتب المحتوي على `.env` والإعدادات.
2. `DATABASE_URL`: **إلزامي لمحرك Prisma** للوصول إلى قاعدة بيانات SQLite (`anythingllm.db`). بدون هذا المتغير يفشل البحث عن مفاتيح الـ API ويعيد الخادم `403 No valid api key found`.
   - التنسيق: `file:C:/Users/mohammed.ws/AppData/Roaming/anythingllm-desktop/storage/anythingllm.db`
3. `OLLAMA_BASE_PATH`: رابط خادم Ollama المحلي (`http://127.0.0.1:11434`).
4. `OLLAMA_MODEL_PREF`: اسم النموذج الافتراضي (`llama3.2:1b`).

### ج) أمر التشغيل المعتمد (Windows CMD)
```cmd
cd /d "E:\77\anythik\AnythingLLM\resources\backend"
set STORAGE_DIR=C:\Users\mohammed.ws\AppData\Roaming\anythingllm-desktop\storage
set DATABASE_URL=file:C:/Users/mohammed.ws/AppData/Roaming/anythingllm-desktop/storage/anythingllm.db
set OLLAMA_BASE_PATH=http://127.0.0.1:11434
set OLLAMA_MODEL_PREF=llama3.2:1b
node server.js
```

### د) تهيئة مساحة العمل (Workspace Configuration)
- مساحة العمل المعتمدة: `shhs`
- المزود (`chatProvider`): `ollama` (وليس `anythingllm_ollama` لأن الأخير يعتمد على IPC Electron `parentPort` غير المتاح في الخادم المستقل).
- النموذج (`chatModel`): `llama3.2:1b`
- الاستدعاء البرمجي:
  - الرابط: `POST http://127.0.0.1:3001/api/v1/workspace/shhs/chat`
  - الترويسة: `Authorization: Bearer <ANYTHINGLLM_API_KEY>`
  - الجسم: `{"message": "<prompt>", "mode": "chat"}`
