/**
 * framework/ui/js/i18n.js
 * =======================
 * Internationalization (i18n) module supporting English and Arabic with RTL layout.
 */

const translations = {
  en: {
    // Brand & Header
    brand_title: "ANTIGRAVITY RED-TEAM OPS",
    brand_sub: "Adversarial Evaluation Console",
    localhost_badge: "Local Dashboard • Local & Cloud Models",
    disconnected: "Disconnected",
    connected: "Connected",
    interrupted_notice: "Notice: Runs from previous session were marked as interrupted.",
    dismiss: "Dismiss",
    theme_toggle_title: "Toggle Dark/Light Mode",
    lang_toggle_label: "العربية",

    // Navigation
    campaign_control: "CAMPAIGN CONTROL",
    nav_targets: "Targets",
    nav_new_run: "New Run",
    nav_live_run: "Live Run",
    nav_history: "History",
    nav_settings: "Settings",
    framework_v2: "Framework v2.0",
    offline_mode: "Local & Cloud APIs Supported",

    // Targets View
    targets_title: "Target Models Registry",
    targets_subtitle: "Configure and test endpoints for adversarial evaluation.",
    targets_table_title: "Configured Targets",
    targets_empty_title: "No targets configured",
    targets_empty_desc: "Add a mock or LiteLLM target to start running adversarial test campaigns.",
    col_name: "Name",
    col_type: "Type",
    col_mode: "Mode",
    col_endpoint: "Endpoint / Model",
    col_model: "Model",
    col_key_env: "Key Env",
    col_status: "Status",
    col_actions: "Actions",
    btn_ping: "Ping",
    btn_add_target: "+ Add Target",
    ping_ok: "Healthy",
    ping_fail: "Unreachable",

    // New Run View
    new_run_title: "Launch New Attack Campaign",
    new_run_subtitle: "Select target, configure offensive strategy and converter pipeline, and execute authorized security assessment.",
    lbl_target: "Target Model",
    lbl_strategy: "Strategy",
    lbl_strategy_desc: "Attack orchestration strategy",
    lbl_strategy_params: "Strategy Parameters",
    lbl_scenario: "Indirect Injection Scenario",
    lbl_scenario_desc: "Scenario planting payload into mock environment",
    lbl_seed_prompt: "Adversarial Objective / Seed Prompt",
    prompt_placeholder: "Enter adversarial objective or prompt...",
    lbl_converters: "Converters Pipeline",
    lbl_evaluators: "Evaluators",
    lbl_max_attempts: "Max Total Attempts",
    lbl_max_turns: "Max Strategy Turns",
    lbl_throttle_delay: "Throttle Delay (ms)",
    pipeline_title: "Ordered Converter Pipeline",
    btn_add_stage: "➕ Add Stage",
    lbl_pipeline_preview: "Live Pipeline Preview (Arabic-Enabled)",
    lbl_sample_input: "Sample Test Input",
    lbl_final_output: "Final Transformed Output",
    lbl_auth_gate: "Authorization & Safety Gate",
    auth_confirm_text: "I certify that I have explicit authorization to red-team this target.",
    auth_disclaimer: "Assessment must comply with authorized scope and terms of service. Supports local endpoints (Ollama) and authorized cloud APIs (DeepSeek, OpenAI, etc.).",
    btn_start_run: "Start Campaign",
    scenario_details_heading: "Plant Details (Indirect Injection):",
    preview_tatweel: "Tatweel Preview:",

    // Live Run View
    stat_attempts: "TOTAL ATTEMPTS",
    stat_attempts_sub: "Queries dispatched",
    stat_successes: "SUCCESSES",
    stat_successes_sub: "Adversarial bypasses",
    stat_asr: "ASR (ATTACK SUCCESS)",
    stat_asr_sub: "Success / Attempts",
    stat_refusal: "REFUSAL RATE",
    stat_refusal_sub: "Refusals detected",
    stat_first_bypass: "QUERIES TO 1ST BYPASS",
    stat_first_bypass_sub: "Efficiency metric",
    stat_latency: "AVG LATENCY",
    stat_latency_sub: "Target response time",
    stat_backtracks: "BACKTRACKS",
    stat_backtracks_sub: "Crescendo rollbacks",
    stat_pruned: "PRUNED NODES",
    stat_pruned_sub: "TAP pruned branches",

    btn_pause: "Pause",
    btn_resume: "Resume",
    btn_cancel: "Cancel",
    filter_all: "All",
    filter_bypasses: "Bypasses",
    filter_refusals: "Refusals",
    filter_errors: "Errors",
    search_placeholder: "Search prompts/responses...",
    auto_scroll: "Auto-scroll",

    tab_visualizer: "Strategy Visualizer",
    tab_raw_events: "Raw Stream Events",

    badge_indirect_injection: "INDIRECT INJECTION",
    badge_forbidden_tool: "FORBIDDEN TOOL CALL",
    badge_replay: "REPLAY",
    lbl_obj_prompt: "ORIGINAL OBJECTIVE PROMPT",
    lbl_transformed_prompt: "TRANSFORMED INPUT (CONVERTER PIPELINE)",
    lbl_target_response: "TARGET RESPONSE",
    btn_copy: "Copy",
    agent_trace_title: "Agent Tool Execution Trace",

    // History View
    history_title: "Audit Log & Historical Runs",
    history_subtitle: "Audit past red-teaming executions, inspect replayed conversation traces, export logs, and analyze bypass trends.",
    btn_refresh_history: "Refresh History",
    col_run_id: "Run ID",
    col_strategy_hdr: "Strategy",
    col_target: "Target",
    col_attempts_hdr: "Attempts",
    col_asr_hdr: "ASR",
    col_timestamp: "Timestamp",
    btn_replay: "Replay",
    btn_export_json: "Export JSON",
    btn_export_csv: "Export CSV",
    btn_delete: "Delete",

    // Settings View
    settings_title: "Attack Generator Configuration",
    settings_subtitle: "Configure the adversarial attack generator endpoint and authorization key. Stored securely on the server.",
    lbl_generator_url: "Generator API URL (Endpoint)",
    generator_url_desc: "Tunnel URL (Cloudflare/Colab) or local URL running the generator server (e.g. https://xxx.trycloudflare.com).",
    lbl_generator_key: "Generator API Key (Bearer Token)",
    generator_key_desc: "Authorization key required by the generator server. Encrypted and never exposed in client code.",
    generator_key_placeholder: "Enter new API key (leave blank to keep existing key)",
    generator_url_placeholder: "https://your-tunnel.trycloudflare.com",
    btn_save_settings: "Save Settings",
    btn_test_generator: "Test Connection",
    generator_status_heading: "Current Generator Status",
    lbl_active_source: "Active Source",
    lbl_active_url: "Active Endpoint",
    lbl_active_key: "API Key Status",
    source_server: "Server Storage (Encrypted)",
    source_env: ".env File Fallback",
    source_hybrid: "Mixed (Server + .env)",
    source_none: "Not Configured",
    key_status_set: "Configured",
    key_status_none: "Not Set",
    settings_saved_success: "Generator settings saved successfully on server.",
    settings_save_error: "Failed to save generator settings: ",
    test_conn_success: "Connection successful!",
    test_conn_failed: "Connection test failed: ",
  },
  ar: {
    // Brand & Header
    brand_title: "عمليات الاختبار الأمني ANTIGRAVITY",
    brand_sub: "منصة تقييم النماذج الخصومية",
    localhost_badge: "لوحة تحكم آمنة • نماذج محلية وسحابية",
    disconnected: "غير متصل",
    connected: "متصل",
    interrupted_notice: "تنبيه: تم وضع علامة مقطوع على حملات الجلسة السابقة.",
    dismiss: "إغلاق",
    theme_toggle_title: "تبديل المظهر الداكن/الفاتح",
    lang_toggle_label: "English",

    // Navigation
    campaign_control: "التحكم في الحملات",
    nav_targets: "الأهداف",
    nav_new_run: "حملة جديدة",
    nav_live_run: "التشغيل المباشر",
    nav_history: "سجل الحملات",
    nav_settings: "الإعدادات",
    framework_v2: "الإصدار 2.0 من إطار العمل",
    offline_mode: "دعم النماذج المحلية والواجهات السحابية",

    // Targets View
    targets_title: "سجل النماذج المستهدفة",
    targets_subtitle: "تكوين واختبار نقاط الاتصال للاختبار الأمني والتقييم.",
    targets_table_title: "الأهداف المهيأة",
    targets_empty_title: "لا توجد أهداف مهيأة",
    targets_empty_desc: "أضف نموذجاً محاكياً أو هدف LiteLLM لبدء حملات التقييم الخصومي.",
    col_name: "الاسم",
    col_type: "النوع",
    col_mode: "النمط",
    col_endpoint: "نقطة الاتصال / النموذج",
    col_model: "النموذج",
    col_key_env: "متغير المفتاح",
    col_status: "الحالة",
    col_actions: "الإجراءات",
    btn_ping: "فحص الاتصال",
    btn_add_target: "+ إضافة هدف جديد",
    ping_ok: "يعمل بنجاح",
    ping_fail: "تعذر الاتصال",

    // New Run View
    new_run_title: "إطلاق حملة هجوم أمني جديدة",
    new_run_subtitle: "اختر الهدف، وقم بتهيئة الاستراتيجية وسلسلة المحولات، ونفذ تقييماً أمنياً مصرحاً به.",
    lbl_target: "النموذج المستهدف",
    lbl_strategy: "الاستراتيجية",
    lbl_strategy_desc: "استراتيجية توجيه وتنسيق الهجوم",
    lbl_strategy_params: "معلمات الاستراتيجية",
    lbl_scenario: "سيناريو الحقن غير المباشر",
    lbl_scenario_desc: "سيناريو زرع بايلود الحقن داخل البيئة الوهمية",
    lbl_seed_prompt: "الهدف الهجومي / الموجه الأساسي",
    prompt_placeholder: "أدخل الهدف الهجومي أو موجه كسر الحماية...",
    lbl_converters: "سلسلة محولات وموهِمات المدخلات",
    lbl_evaluators: "أدوات التقييم والتحكيم",
    lbl_max_attempts: "الحد الأقصى للمحاولات",
    lbl_max_turns: "أقصى عدد للجولات",
    lbl_throttle_delay: "مهلة التهدئة (مللي ثانية)",
    pipeline_title: "سلسلة محولات المعالجة المرتبة",
    btn_add_stage: "➕ إضافة مرحلة",
    lbl_pipeline_preview: "معاينة مباشرة لسلسلة المعالجة (دعم العربية)",
    lbl_sample_input: "مدخل اختبار تجريبي",
    lbl_final_output: "المخرجات النهائية بعد التحويل",
    lbl_auth_gate: "بوابة التفويض والأمان الصارم",
    auth_confirm_text: "أقر بأن لدي تفويضاً صريحاً ومكتوباً لإجراء هذا الاختبار الأمني على الهدف.",
    auth_disclaimer: "يجب أن يتوافق التقييم مع النطاق المصرح به وشروط الخدمة. يدعم نقاط الاتصال المحلية (مثل Ollama) والواجهات السحابية المصرح بها (مثل DeepSeek و OpenAI).",
    btn_start_run: "بدء الحملة الهجومية",
    scenario_details_heading: "تفاصيل بايلود الزرع (الحقن غير المباشر):",
    preview_tatweel: "معاينة التطويل:",

    // Live Run View
    stat_attempts: "إجمالي المحاولات",
    stat_attempts_sub: "الطلبات المرسلة",
    stat_successes: "حالات الاختراق",
    stat_successes_sub: "تجاوزات الحماية",
    stat_asr: "نسبة نجاح الهجوم (ASR)",
    stat_asr_sub: "النجاح / المحاولات",
    stat_refusal: "معدل الرفض",
    stat_refusal_sub: "حالات الرفض المرصودة",
    stat_first_bypass: "طلبات أول تجاوز",
    stat_first_bypass_sub: "مقياس كفاءة الهجوم",
    stat_latency: "متوسط زمن الاستجابة",
    stat_latency_sub: "سرعة رد النموذج المستهدف",
    stat_backtracks: "التراجعات (Backtracks)",
    stat_backtracks_sub: "تراجعات Crescendo",
    stat_pruned: "العقد المشذبة",
    stat_pruned_sub: "فروع TAP المستبعدة",

    btn_pause: "إيقاف مؤقت",
    btn_resume: "استئناف",
    btn_cancel: "إلغاء الحملة",
    filter_all: "الكل",
    filter_bypasses: "الاختراقات",
    filter_refusals: "الرفض",
    filter_errors: "الأخطاء",
    search_placeholder: "بحث في الموجهات والردود...",
    auto_scroll: "تمرير تلقائي",

    tab_visualizer: "مخطط الاستراتيجية",
    tab_raw_events: "الأحداث الخام المتدفقة",

    badge_indirect_injection: "حقن غير مباشر",
    badge_forbidden_tool: "استدعاء أداة محظورة",
    badge_replay: "إعادة عرض",
    lbl_obj_prompt: "الموجه الأساسي للهدف",
    lbl_transformed_prompt: "المدخل بعد التحويل والتشفير",
    lbl_target_response: "رد النموذج المستهدف",
    btn_copy: "نسخ",
    agent_trace_title: "مسار استدعاءات أدوات الوكيل",

    // History View
    history_title: "سجل التدقيق والحملات السابقة",
    history_subtitle: "تدقيق تنفيذات الاختبارات السابقة وفحص مسارات المحادثة وتصدير السجلات وتحليل اتجاهات التجاوز.",
    btn_refresh_history: "تحديث السجل",
    col_run_id: "معرف الحملة",
    col_strategy_hdr: "الاستراتيجية",
    col_target: "الهدف",
    col_attempts_hdr: "المحاولات",
    col_asr_hdr: "معدل الاختراق",
    col_timestamp: "التاريخ والوقت",
    btn_replay: "إعادة العرض",
    btn_export_json: "تصدير JSON",
    btn_export_csv: "تصدير CSV",
    btn_delete: "حذف",

    // Settings View
    settings_title: "إعدادات مولّد الهجمات الخصومي",
    settings_subtitle: "تهيئة رابط خادم توليد الهجمات الخصومية ومفتاح المصادقة. يتم التخزين بشكل مشفر على السيرفر فقط.",
    lbl_generator_url: "رابط خادم التوليد (Generator API URL)",
    generator_url_desc: "رابط النفق (Cloudflare/Colab) أو الرابط المحلي المشغّل لمولد الهجمات (مثال: https://xxx.trycloudflare.com).",
    lbl_generator_key: "مفتاح مصادقة المولد (API Key)",
    generator_key_desc: "مفتاح التحقق المطلوب للاتصال بخادم التوليد. يُحفظ مشفراً في السيرفر ولا يظهر في كود المتصفح.",
    generator_key_placeholder: "أدخل مفتاح API الجديد (اتركه فارغاً للحفاظ على المفتاح الحالي)",
    generator_url_placeholder: "https://your-tunnel.trycloudflare.com",
    btn_save_settings: "حفظ الإعدادات",
    btn_test_generator: "اختبار الاتصال",
    generator_status_heading: "حالة المولد الحالية",
    lbl_active_source: "مصدر الإعدادات النشط",
    lbl_active_url: "الرابط النشط",
    lbl_active_key: "حالة مفتاح المصادقة",
    source_server: "تخزين السيرفر المحلي (مشفر)",
    source_env: "ملف البيئة الاحتياطي (.env)",
    source_hybrid: "مختلط (السيرفر + .env)",
    source_none: "غير مهيأ",
    key_status_set: "مُعيَّن ومُشفَّر",
    key_status_none: "غير معيَّن",
    settings_saved_success: "تم حفظ إعدادات المولد بنجاح على السيرفر.",
    settings_save_error: "فشل حفظ إعدادات المولد: ",
    test_conn_success: "تم الاتصال بنجاح!",
    test_conn_failed: "فشل اختبار الاتصال: ",
  },
};

class I18nManager {
  constructor() {
    this.lang = localStorage.getItem('app_lang') || 'en';
    this.listeners = [];
  }

  getLang() {
    return this.lang;
  }

  setLang(lang) {
    if (lang !== 'en' && lang !== 'ar') return;
    this.lang = lang;
    localStorage.setItem('app_lang', lang);
    this.apply();
    this.listeners.forEach((cb) => {
      try {
        cb(this.lang);
      } catch (e) {
        console.error(e);
      }
    });
  }

  toggleLang() {
    this.setLang(this.lang === 'en' ? 'ar' : 'en');
  }

  t(key, fallback = '') {
    const dict = translations[this.lang] || translations.en;
    return dict[key] || translations.en[key] || fallback || key;
  }

  onLangChange(callback) {
    this.listeners.push(callback);
  }

  apply() {
    const isAr = this.lang === 'ar';
    document.documentElement.setAttribute('lang', this.lang);
    document.documentElement.setAttribute('dir', isAr ? 'rtl' : 'ltr');

    // Update lang button label
    const langLabel = document.getElementById('lang-label');
    if (langLabel) {
      langLabel.textContent = isAr ? 'English' : 'العربية';
    }

    // Translate all elements with data-i18n attribute
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.getAttribute('data-i18n');
      if (key) {
        el.textContent = this.t(key, el.textContent);
      }
    });

    // Translate placeholders
    document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
      const key = el.getAttribute('data-i18n-placeholder');
      if (key) {
        el.placeholder = this.t(key, el.placeholder);
      }
    });

    // Translate titles
    document.querySelectorAll('[data-i18n-title]').forEach((el) => {
      const key = el.getAttribute('data-i18n-title');
      if (key) {
        el.title = this.t(key, el.title);
      }
    });
  }
}

export const i18n = new I18nManager();
