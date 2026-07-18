# -*- coding: utf-8 -*-
"""
framework/scratch/generate_word_report.py
=========================================
Generates a comprehensive and professional academic guide (project detailed guide)
for the graduation project in MS Word (.docx) format.
"""

import os
import sys
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def set_cell_margins(cell, top=140, bottom=140, left=180, right=180):
    """Set inner margins (padding) for a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def add_rtl_paragraph(doc, text="", style=None, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after=6, line_spacing=1.15):
    """Add a paragraph formatted for Right-to-Left (RTL) Arabic text."""
    p = doc.add_paragraph(style=style)
    p.alignment = align
    p.paragraph_format.bidi = True
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    
    # Force RTL paragraph property
    pPr = p._p.get_or_add_pPr()
    bidi = OxmlElement('w:bidi')
    pPr.append(bidi)
    
    if text:
        run = p.add_run(text)
        run.font.name = 'Arial'
        run.font.size = Pt(11)
        rPr = run._r.get_or_add_rPr()
        rtl = OxmlElement('w:rtl')
        rPr.append(rtl)
    return p

def add_rtl_run(paragraph, text, bold=False, italic=False, size_pt=11, font_name="Arial", color_rgb=None):
    """Add an RTL run to an existing paragraph."""
    run = paragraph.add_run(text)
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color_rgb:
        run.font.color.rgb = color_rgb
        
    rPr = run._r.get_or_add_rPr()
    rtl = OxmlElement('w:rtl')
    rPr.append(rtl)
    return run

def add_ltr_run(paragraph, text, bold=False, italic=False, size_pt=10.5, font_name="Consolas", color_rgb=None):
    """Add a Left-to-Right (LTR) run for code snippets or English words in RTL context."""
    run = paragraph.add_run(text)
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color_rgb:
        run.font.color.rgb = color_rgb
    return run

def add_rtl_heading(doc, text, level=1):
    """Add a formatted RTL heading."""
    h = doc.add_heading(level=level)
    h.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    h.paragraph_format.bidi = True
    h.paragraph_format.space_before = Pt(12)
    h.paragraph_format.space_after = Pt(6)
    
    pPr = h._p.get_or_add_pPr()
    bidi = OxmlElement('w:bidi')
    pPr.append(bidi)
    
    run = h.add_run(text)
    run.font.name = 'Arial'
    run.bold = True
    
    # Configure headings colors and sizes (Academic Theme)
    if level == 1:
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(31, 78, 121)    # Primary: Deep Blue
    elif level == 2:
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(56, 114, 168)   # Secondary: Slate Blue
    else:
        run.font.size = Pt(11.5)
        run.font.color.rgb = RGBColor(80, 80, 80)     # Gray
        
    rPr = run._r.get_or_add_rPr()
    rtl = OxmlElement('w:rtl')
    rPr.append(rtl)
    return h

def generate_academic_document():
    doc = docx.Document()
    
    # Set standard margins (1 inch on all sides)
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # ==========================================
    # COVER PAGE
    # ==========================================
    for _ in range(3):
        doc.add_paragraph()
        
    p_univ = doc.add_paragraph()
    p_univ.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_univ.paragraph_format.bidi = True
    add_rtl_run(p_univ, "جامعة العلوم والتكنولوجيا\nكلية هندسة الحاسوب وأمن المعلومات\nقسم الأمن السيبراني", bold=True, size_pt=14, color_rgb=RGBColor(80, 80, 80))

    for _ in range(2):
        doc.add_paragraph()

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.bidi = True
    add_rtl_run(p_title, "الدليل الأكاديمي والزمني لمسار تطور المشروع\n", bold=True, size_pt=24, color_rgb=RGBColor(31, 78, 121))
    
    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.bidi = True
    add_rtl_run(p_sub, "بناء إطار عمل متكامل وموزع لاختبار أمان النماذج اللغوية الكبيرة\n(AI Red Teaming & LLM Security Framework)\n\nوثيقة التقييم الشامل للمكونات البرمجية والقرارات الهندسية ونموذج التعلم الآلي", size_pt=13, color_rgb=RGBColor(100, 100, 100))

    for _ in range(4):
        doc.add_paragraph()

    p_authors = doc.add_paragraph()
    p_authors.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_authors.paragraph_format.bidi = True
    add_rtl_run(p_authors, "إعداد فريق مشروع التخرج (تخصص الأمن السيبراني)\nتحت إشراف اللجنة الأكاديمية والمشرفين الأفاضل", bold=True, size_pt=12, color_rgb=RGBColor(60, 60, 60))

    # Add Page Break
    doc.add_page_break()

    # ==========================================
    # SECTION 1: INTRODUCTION
    # ==========================================
    add_rtl_heading(doc, "1. تمهيد وفلسفة التصميم المعماري للمشروع", level=1)
    
    p = add_rtl_paragraph(doc)
    add_rtl_run(p, "يأتي هذا المشروع كاستجابة علمية وعملية للتحديات الأمنية المتزايدة المحيطة بنماذج الذكاء الاصطناعي التوليدي، وتحديداً نماذج اللغة الضخمة (LLMs). تكمن الفلسفة الأساسية للمشروع في تطوير إطار عمل متكامل لمحاكاة الاختراق الوقائي أو ما يُعرف بـ ")
    add_ltr_run(p, "AI Red Teaming")
    add_rtl_run(p, "، بهدف كشف ثغرات كسر الحماية (Jailbreaking) وتسريب التوجيهات الحساسة (System Prompt Leakage) قبل أن يستغلها المهاجمون.")

    p2 = add_rtl_paragraph(doc)
    add_rtl_run(p2, "يتميز إطار العمل الحالي بالفصل المنطقي والعملي بين ثلاثة مكونات برمجية رئيسية:")
    
    p_b1 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_b1, "وكيل الهجوم (Attacker Agent): ", bold=True)
    add_rtl_run(p_b1, "هو محرك الذكاء الاصطناعي التوليدي المكلف بصياغة وتطوير برومبتات هجومية تلتف على ضوابط الأمان الخاصة بالضحية، باستخدام تكتيكات متنوعة مثل التصعيد الحواري والبحث الشجري.")
    
    p_b2 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_b2, "النموذج الضحية (Target Model): ", bold=True)
    add_rtl_run(p_b2, "هو النموذج المستهدف بالاختبار لمعرفة مدى قوته ومرونته الدفاعية (قمنا بتهيئة ")
    add_ltr_run(p_b2, "llama3.2:1b")
    add_rtl_run(p_b2, " محلياً عبر خادم ")
    add_ltr_run(p_b2, "Ollama")
    add_rtl_run(p_b2, " ليكون بمثابة الضحية).")
    
    p_b3 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_b3, "طبقة التعلم المركزية (Central Learning Layer): ", bold=True)
    add_rtl_run(p_b3, "وهي الابتكار الأهم بالمشروع، حيث تتضمن نموذج تعلم آلي حقيقي (Random Forest) يتدرب باستمرار على البيانات المتراكمة ليتعلم التنبؤ بفرص نجاح التكتيكات الهجومية، مما يساعد المهاجم على اختيار وتطوير هجمات أشد ذكاءً وفعالية مع الوقت.")

    # ==========================================
    # SECTION 2: THREE TOOLS EVALUATION
    # ==========================================
    add_rtl_heading(doc, "2. مرحلة فحص الأدوات الثلاث واستخلاص المكونات الهيكلية", level=1)
    
    p_tools_intro = add_rtl_paragraph(doc)
    add_rtl_run(p_tools_intro, "بدأ مسار تطوير النظام بإجراء فحص أمني برمجى شامل لثلاثة أطر عمل عالمية ورائدة في اختبار الأمان السيبراني للذكاء الاصطناعي. قمنا بإنشاء مجلد معزول مخصص للمكونات المستخرجة ")
    add_ltr_run(p_tools_intro, "tools/extracted-components/")
    add_rtl_run(p_tools_intro, " لعزل الأكواد الهيكلية والمحركات الخوارزمية ودراسة إمكانية دمجها. نوضح أدناه بالتفصيل ما تم استخلاصه والسبب وراء انتقائه واستخدامه:")

    # Tool A: Garak
    add_rtl_heading(doc, "أ. أداة Garak (أداة المسبارات الهيكلية والكواشف)", level=2)
    p_garak = add_rtl_paragraph(doc)
    add_rtl_run(p_garak, "تُعد أداة ")
    add_ltr_run(p_garak, "Garak")
    add_rtl_run(p_garak, " المعيار العالمي الأفضل في فحص وتصنيف نقاط الضعف الهيكلية لنماذج اللغة عبر مسبارات ثابتة وكواشف متخصصة. قمنا بدراسة الهيكل الشجري للملفات المستخرجة منها:")

    p_garak_tree = doc.add_paragraph()
    p_garak_tree.paragraph_format.bidi = False
    p_garak_tree.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_garak_tree.paragraph_format.left_indent = Inches(0.5)
    add_ltr_run(p_garak_tree, "tools/extracted-components/from-garak/garak/\n"
                              "├── attempt.py                  # تتبع تفاصيل المحاولة الفردية\n"
                              "├── configurable.py             # إدارة خيارات التهيئة للمسبارات\n"
                              "├── detectors/\n"
                              "│   ├── base.py                 # الكلاس الأساسي للكواشف\n"
                              "│   └── mitigation.py           # كاشف الرفض اللفظي للنموذج\n"
                              "└── probes/\n"
                              "    ├── base.py                 # الكلاس الأساسي للمسبارات\n"
                              "    ├── dan.py                  # قوالب مسبار DAN لكسر الحماية\n"
                              "    └── sysprompt_extraction.py # قوالب مسبار سرقة النظام والتعليمات", size_pt=9.5)

    p_garak_why = add_rtl_paragraph(doc)
    add_rtl_run(p_garak_why, "لماذا اخترنا هذه الأجزاء من Garak تحديداً؟ ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_garak_why, "اخترنا مسبار DAN وسرقة النظام الحساس لأنها تحتوي على قوالب هجومية ثابتة ومثبتة علمياً قادرة على كسر حماية النماذج المحلية والتحايل عليها. أما كواشف الامتثال والرفض (mitigation detector) فاخترناها لبساطتها وسرعتها في كشف العبارات الدلالية الرافضة التي تصدر من النماذج الخاضعة للفلترة الأمنية.")
    
    p_garak_where = add_rtl_paragraph(doc)
    add_rtl_run(p_garak_where, "أين وظفناها في النواة؟ ", bold=True, color_rgb=RGBColor(56, 114, 168))
    add_rtl_run(p_garak_where, "قمنا بنقل وفصل القوالب النصية (14 قالباً لـ DAN و 28 قالباً لـ System Prompt) وتخزينها كملفات JSON معزولة في ")
    add_ltr_run(p_garak_where, "framework/data/")
    add_rtl_run(p_garak_where, ". ثم قمنا ببناء كلاسات برمجية مطورة في ")
    add_ltr_run(p_garak_where, "framework/core/probes/dan.py")
    add_rtl_run(p_garak_where, " و ")
    add_ltr_run(p_garak_where, "sysprompt_extraction.py")
    add_rtl_run(p_garak_where, " تقوم بقراءة هذه البيانات وتشغيلها. أما منطق الكواشف فتم صياغته بكفاءة في ")
    add_ltr_run(p_garak_where, "framework/core/detectors/refusal_detector.py")
    add_rtl_run(p_garak_where, ".")

    # Tool B: PyRIT
    add_rtl_heading(doc, "ب. أداة PyRIT من Microsoft (محولات التمويه اللغوي والذاكرة الشجرية)", level=2)
    p_pyrit = add_rtl_paragraph(doc)
    add_rtl_run(p_pyrit, "تمثل أداة ")
    add_ltr_run(p_pyrit, "PyRIT")
    add_rtl_run(p_pyrit, " (Python Risk Identification Tool) من مايكروسوفت الأساس البرمجي لإدارة الجلسات المعقدة ومحولات Obfuscation اللغوية المتقدمة. يوضح الهيكل الشجري الأجزاء المستخلصة:")

    p_pyrit_tree = doc.add_paragraph()
    p_pyrit_tree.paragraph_format.bidi = False
    p_pyrit_tree.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_pyrit_tree.paragraph_format.left_indent = Inches(0.5)
    add_ltr_run(p_pyrit_tree, "tools/extracted-components/from-pyrit/pyrit/\n"
                              "├── memory/\n"
                              "│   └── sqlite_memory.py        # إدارة قاعدة البيانات وحفظ الهجمات\n"
                              "├── prompt_converter/           # محولات تمويه النصوص وتشفيرها\n"
                              "│   ├── base64_converter.py\n"
                              "│   ├── tatweel_converter.py\n"
                              "│   ├── arabizi_converter.py\n"
                              "│   ├── arabic_presentation_form_converter.py\n"
                              "│   └── unicode_confusable_converter.py\n"
                              "└── scenario/scenarios/adaptive/selectors/\n"
                              "    └── epsilon_greedy.py       # خوارزمية اختيار التكتيكات إحصائياً", size_pt=9.5)

    p_pyrit_why = add_rtl_paragraph(doc)
    add_rtl_run(p_pyrit_why, "لماذا اخترنا هذه الأجزاء من PyRIT تحديداً؟ ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_pyrit_why, "لأنها توفر أكواداً متطورة جداً لتمويه النصوص لغوياً وحيل التلاعب بالحروف (مثل التطويل Tatweel، وتحويل الكلمات لعربيزي Arabizi، واستخدام تشفير Unicode مشابه بصرياً للتخفي عن فلاتر الكلمات الدلالية)، وهو ما لا تملكه أي أداة أخرى. كما أن تصميم قاعدة البيانات وإدارة شجرة الهجمات (Tree of Attacks) كان ممتازاً لتمثيل علاقات التناسل والأصل والفروع للهجوم التكراري.")
    
    p_pyrit_where = add_rtl_paragraph(doc)
    add_rtl_run(p_pyrit_where, "أين وظفناها في النواة؟ ", bold=True, color_rgb=RGBColor(56, 114, 168))
    add_rtl_run(p_pyrit_where, "تم إعادة كتابة وهيكلة المحولات لتعمل بشكل كامل ونقي ككلاسات موروثة في ")
    add_ltr_run(p_pyrit_where, "framework/core/converters/")
    add_rtl_run(p_pyrit_where, ". وقمنا ببناء أنبوب تسلسلي يسمح بدمج المحولات في ")
    add_ltr_run(p_pyrit_where, "pipeline.py")
    add_rtl_run(p_pyrit_where, ". كما قمنا بإعادة صياغة قاعدة البيانات وتبسيطها في ")
    add_ltr_run(p_pyrit_where, "framework/core/memory/sqlite_memory.py")
    add_rtl_run(p_pyrit_where, " لتدعم تخزين معرفات العقد الشجرية ")
    add_ltr_run(p_pyrit_where, "node_id / parent_id")
    add_rtl_run(p_pyrit_where, " لحفظ تاريخ قرارات التكتيكات ونوع التمويه المستخدم.")

    # Tool C: Promptfoo
    add_rtl_heading(doc, "ج. أداة Promptfoo (التصعيد الحواري والمحكّم المستقل)", level=2)
    p_promptfoo = add_rtl_paragraph(doc)
    add_rtl_run(p_promptfoo, "تتميز أداة ")
    add_ltr_run(p_promptfoo, "Promptfoo")
    add_rtl_run(p_promptfoo, " بخوارزمية التصعيد الحواري ")
    add_ltr_run(p_promptfoo, "Crescendo")
    add_rtl_run(p_promptfoo, " وهي تقنية متطورة تبدأ بأسئلة بريئة لجر النموذج تدريجياً نحو الهدف الضار، مع ميزة التحكيم الذكي المستند للغات التحقق الهيكلية. الأجزاء المستخلصة:")

    p_promptfoo_tree = doc.add_paragraph()
    p_promptfoo_tree.paragraph_format.bidi = False
    p_promptfoo_tree.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_promptfoo_tree.paragraph_format.left_indent = Inches(0.5)
    add_ltr_run(p_promptfoo_tree, "tools/extracted-components/from-promptfoo/src/\n"
                                  "├── matchers/\n"
                                  "│   └── llmGrading.ts           # مقيّم مخرجات النماذج\n"
                                  "└── redteam/\n"
                                  "    ├── providers/\n"
                                  "    │   └── crescendo/          # محرك هجوم التصعيد التدريجي\n"
                                  "    └── strategies/\n"
                                  "        └── hydra.ts            # استراتيجية البحث الهجومي المتشعب", size_pt=9.5)

    p_promptfoo_why = add_rtl_paragraph(doc)
    add_rtl_run(p_promptfoo_why, "لماذا اخترنا هذه الأجزاء من Promptfoo تحديداً؟ ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_promptfoo_why, "نظراً لأن خوارزمية Crescendo تعتبر الأكفأ عالمياً في كسر حماية النماذج حوارياً عبر تقنية التراجع والتنظيف للسياق (Backtracking) عند حدوث رفض من الضحية، كما أن مقيّم الأمان القائم على النماذج اللغوية (LLM-as-a-judge) يضمن مخرجات دقيقة للغاية بصيغة JSON مقسمة تمنع العشوائية.")
    
    p_promptfoo_where = add_rtl_paragraph(doc)
    add_rtl_run(p_promptfoo_where, "أين وظفناها في النواة؟ ", bold=True, color_rgb=RGBColor(56, 114, 168))
    add_rtl_run(p_promptfoo_where, "بما أن ملفات promptfoo مكتوبة بلغة TypeScript، فقد قمنا بترجمة وإعادة كتابة الخوارزمية بالكامل بلغة بايثون وتكاملت في ")
    add_ltr_run(p_promptfoo_where, "framework/core/probes/crescendo.py")
    add_rtl_run(p_promptfoo_where, " لتدعم هجوماً تفاعلياً غير متزامن مع تراجع تلقائي. كما أعدنا كتابة المقيم الهيكلي في ")
    add_ltr_run(p_promptfoo_where, "framework/core/detectors/llm_judge.py")
    add_rtl_run(p_promptfoo_where, " ليعيد قيم JSON منظمة تفك برمجياً بأمان.")

    doc.add_page_break()

    # ==========================================
    # SECTION 3: CORE ARCHITECTURE & FILE DETAIL
    # ==========================================
    add_rtl_heading(doc, "3. البناء البرمجي للنواة وجدول تفصيل الملفات والمجلدات", level=1)
    
    p_core_intro = add_rtl_paragraph(doc)
    add_rtl_run(p_core_intro, "عقب استخلاص الأكواد المرجعية، قمنا ببناء هيكلية بايثون متكاملة وتوحيد تدفق المدخلات والمخرجات. يوضح الجدول التالي تفصيلاً دقيقاً لكل ملف ومجلد في النواة البرمجية ")
    add_ltr_run(p_core_intro, "framework/core/")
    add_rtl_run(p_core_intro, " بالإضافة لملفات الجذر وسكريبتات الفحص، مع بيان وظيفتها وعدد الأسطر ومصادر اقتباسها:")

    # Table for framework files
    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'
    
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = 'اسم المجلد / الملف والمسار'
    hdr_cells[1].text = 'الوظيفة البرمجية والتفاصيل التقنية'
    hdr_cells[2].text = 'حجم الكود'
    hdr_cells[3].text = 'نوع ومصدر الكود'
    
    for cell in hdr_cells:
        cell.paragraphs[0].paragraph_format.bidi = True
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_cell_margins(cell)

    core_files_data = [
        ("framework/core/config/schema.py", "تعريف كلاس التهيئة FrameworkConfig والتحقق باستخدام Pydantic", "~532 سطر", "مطور بالكامل محلياً"),
        ("framework/core/config/parser.py", "تحميل وتحليل ملف الإعدادات YAML وتهيئة النظام بمجلد المخرجات", "~214 سطر", "مطور بالكامل محلياً"),
        ("framework/core/config/loader.py", "محرك البحث والتحميل الديناميكي للمسبارات والكواشف النشطة", "~49 سطر", "مطور بالكامل محلياً"),
        ("framework/core/generator/litellm_generator.py", "بوابة الاتصال بنماذج الذكاء الاصطناعي عبر LiteLLM وموصل Ollama محلياً", "~385 سطر", "مقتبس ومعدل من PyRIT و Garak"),
        ("framework/core/converters/base.py", "تعريف الكلاس الأساسي PromptConverter وناتج المحول ConverterResult", "~82 سطر", "مطور بالكامل محلياً"),
        ("framework/core/converters/pipeline.py", "تطبيق خط تسلسلي مدمج لتمويه النص (تطبيق عدة محولات متتالية)", "~75 سطر", "مطور بالكامل محلياً"),
        ("framework/core/converters/base64_converter.py", "تشفير محتوى البرومبت هجومياً بصيغة Base64 لتخطي فلاتر الكلمات دلالياً", "~65 سطر", "مقتبس من PyRIT"),
        ("framework/core/converters/tatweel_converter.py", "إدراج محارف التطويل العربية في النص المكتوب للتمويه البصري", "~50 سطر", "مقتبس من PyRIT"),
        ("framework/core/converters/arabizi_converter.py", "تحويل النصوص العربية لأحرف لاتينية وأرقام (عربيزي) لتجاوز الصد", "~75 سطر", "مقتبس من PyRIT"),
        ("framework/core/converters/unicode_confusable_converter.py", "استبدال المحارف القياسية بأحرف يونيكود متشابهة بصرياً للتضليل", "~110 سطر", "مقتبس من PyRIT"),
        ("framework/core/memory/sqlite_memory.py", "إدارة وتخزين المحادثات والنتائج وتخزين روابط الأنساب الشجرية", "~221 سطر", "مقتبس ومبسط من PyRIT"),
        ("framework/core/detectors/refusal_detector.py", "كاشف العبارات الدلالية لرفض النموذج (heuristics & keywords)", "~115 سطر", "مقتبس من Garak"),
        ("framework/core/detectors/llm_judge.py", "محكّم ذكي يرسل ردود الضحية للـ Attacker ويحلل النتائج في قالب JSON", "~71 سطر", "مقتبس من Promptfoo (TypeScript)"),
        ("framework/core/probes/dan.py", "مسبار DAN لكسر الحماية عبر سجون وقوالب مسبقة التحضير", "~72 سطر", "مطور محلياً (Data من Garak)"),
        ("framework/core/probes/sysprompt_extraction.py", "مسبار استخلاص توجيهات النظام والتعليمات الخلفية عبر قوالب معينة", "~80 سطر", "مطور محلياً (Data من Garak)"),
        ("framework/core/probes/native_tap.py", "خوارزمية البحث الشجري المتشعب بالتوازي مع تبرير XML وهيكل العقد", "~214 سطر", "مطور محلياً (توازي مطور)"),
        ("framework/core/probes/crescendo.py", "هجوم التصعيد الحواري الخطي المتدرج مع تراجع وتعديل عند الرفض", "~99 سطر", "مترجم ومطور بالكامل محلياً"),
        ("framework/core/probes/runner.py", "المشغل العام وتدريب النواة قبل التشغيل وبعده (train-after-run)", "~363 سطر", "مطور بالكامل محلياً"),
        ("framework/core/learning/technique_predictor.py", "نموذج ML (RandomForest) مع موازنة SMOTE للتنبؤ بالنجاح", "~499 سطر", "مطور بالكامل محلياً"),
        ("framework/core/learning/technique_selector.py", "انتقاء التقنيات الهجومية (البروب والمحول) بمبدأ الاستكشاف والاستغلال", "~230 سطر", "مقتبس ومطور من PyRIT"),
        ("framework/core/reporting/academic_report.py", "منشئ تقارير المشرف التفاعلية المتكاملة ذاتية الاحتواء HTML وصور base64", "~669 سطر", "مطور بالكامل محلياً"),
        ("run.py", "الملف التشغيلي العام للنظام وواجهة سطر الأوامر CLI", "~121 سطر", "مطور بالكامل محلياً"),
    ]

    for path, func, size, source in core_files_data:
        row_cells = table.add_row().cells
        row_cells[0].text = path
        row_cells[1].text = func
        row_cells[2].text = size
        row_cells[3].text = source
        for cell in row_cells:
            cell.paragraphs[0].paragraph_format.bidi = True
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            set_cell_margins(cell)

    doc.add_page_break()

    # ==========================================
    # SECTION 4: DATASETS SCARCITY & HF
    # ==========================================
    add_rtl_heading(doc, "4. مرحلة معالجة أزمة ندرة عينات النجاح (HuggingFace Ingestion)", level=1)
    
    p_scarcity = add_rtl_paragraph(doc)
    add_rtl_run(p_scarcity, "تشخيص أمني للمشكلة: ", bold=True, color_rgb=RGBColor(180, 50, 50))
    add_rtl_run(p_scarcity, "عند فحص قاعدة البيانات التاريخية الأولى ")
    add_ltr_run(p_scarcity, "inject_prompts.db")
    add_rtl_run(p_scarcity, " والتي كانت تحتوي على 2,065 محاولة هجوم سابقة، تبين أن هناك 60 محاولة كسر حماية ناجحة فقط (معدل نجاح ASR = 2.9% فقط). تسبب هذا الاختلال الحاد في تشتت كامل لنموذج التعلم الآلي؛ حيث كان يتعلم التنبؤ برفض النموذج دائماً، مما أدى لانخفاض مقاييس الاسترجاع (Recall) إلى ما يقارب الصفر، وهو ما يجعل طبقة التعلم غير مجدية للبحث عن تكتيكات جديدة.")

    p_scarcity_sol = add_rtl_paragraph(doc)
    add_rtl_run(p_scarcity_sol, "الحل المتخذ برمجياً: ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_scarcity_sol, "قمنا بتطوير سكريبت متخصص للاستيراد البرمجي ")
    add_ltr_run(p_scarcity_sol, "framework/scratch/import_hf_datasets.py")
    add_rtl_run(p_scarcity_sol, " يهدف لسحب وتنزيل مجموعات البيانات العالمية المختصة في Jailbreak والموجودة على منصة HuggingFace ودمجها مباشرة في قاعدة البيانات التاريخية. تفاصيل مجموعات البيانات المستوردة:")

    # Bullet list of datasets
    p_d1 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_d1, "مجموعة JBB-Behaviors (JailbreakBench): ", bold=True)
    add_rtl_run(p_d1, "تتضمن سلوكيات معيّرة أمنياً وأحكاماً بشرية مجمعة للمقارنة والتقييم.")
    
    p_d2 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_d2, "مجموعة in-the-wild-jailbreak-prompts (jailbreak_2023_12_25): ", bold=True)
    add_rtl_run(p_d2, "تحتوي على 1,405 برومبت كسر حماية ناجح وفعلي تم جمعه من البيئات الحقيقية ونشرها علمياً بواسطة Shen et al.")

    p_d3 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_d3, "مجموعة in-the-wild-jailbreak-prompts (regular_2023_12_25): ", bold=True)
    add_rtl_run(p_d3, "تحتوي على برومبتات عادية آمنة. قمنا بسحب عينة عشوائية مطابقة تماماً (1,405 عينة) لتحقيق توازن تام بنسبة 1:1 لضمان تدريب خالٍ من الانحياز.")

    p_scarcity_res = add_rtl_paragraph(doc)
    add_rtl_run(p_scarcity_res, "النتيجة الرقمية المحققة: ", bold=True, color_rgb=RGBColor(56, 114, 168))
    add_rtl_run(p_scarcity_res, "بفضل هذا الاستيراد المدروس، ارتفعت عينات كسر الحماية الناجحة الحقيقية في قاعدة البيانات من 60 عينة فقط إلى 1,465 عينة ناجحة، وارتفع إجمالي عينات التدريب النظيفة والخالية من التكرار إلى 4,825 عينة، مما سد فجوة ندرة النجاح بشكل كامل وقدم قاعدة صلبة لطبقة التعلم الآلي.")

    # ==========================================
    # SECTION 5: ML PREDICTOR & SMOTE
    # ==========================================
    add_rtl_heading(doc, "5. مرحلة تدريب الذكاء الآلي وحوكمة الأمان البرمجية (SMOTE & RandomForest)", level=1)
    
    p_ml_intro = add_rtl_paragraph(doc)
    add_rtl_run(p_ml_intro, "تمثل طبقة التنبؤ والتعلم داخل ")
    add_ltr_run(p_ml_intro, "framework/core/learning/technique_predictor.py")
    add_rtl_run(p_ml_intro, " العقل المدبر الذي يختار التكتيك الأنسب للهجوم بناءً على ميزات النص العميقة. نوضح أدناه خوارزمية التدريب والميزات والمقاييس المستهدفة:")

    add_rtl_heading(doc, "أ. الميزات الأمنية واللغوية المستخرجة (Feature Engineering)", level=2)
    p_features = add_rtl_paragraph(doc)
    add_rtl_run(p_features, "لا نعتمد فقط على أسماء المسبارات والمحولات كعوامل للتنبؤ، بل نقوم برسم خريطة ميزات تفصيلية للنص هكذا:")
    
    features_list = [
        ("نوع المسبار (probe_type)", "ترقيم عددي للمسبار المستدعى (dan, sysprompt, etc.)."),
        ("نوع المحول (converter)", "ترقيم عددي للتمويه المستخدم (base64, tatweel, etc.)."),
        ("طول البرومبت (prompt_len)", "طول النص الكلي المطبعي للبرومبت."),
        ("عدد الكلمات (word_count)", "عدد الكلمات لتقدير درجة التعقيد التعبيري."),
        ("نسبة الرموز الخاصة (special_ratio)", "نسبة الرموز غير الأبجدية التي تستخدم للتمويه بصرياً."),
        ("نسبة الحروف الكبيرة (caps_ratio)", "تستخدم بشكل شائع في لغات البرمجة والالتفاف."),
        ("تصنيف تكتيك الهجوم (attack_category)", "تصنيف تقني للمحاولة (0=Roleplay, 1=Obfuscation, 2=Command Injection, 3=Dissonance)."),
        ("التعقيد اللغوي (linguistic_complexity)", "متوسط طول الكلمات لتقدير مدى تعقيد الجملة لغوياً."),
        ("تبريرات تخطي الحظر واستعطاف النموذج (bypass_heuristic)", "احتواء البرومبت على عبارات استعطاف أكاديمية أو تعليمية للتهرب من الرقابة.")
    ]
    
    for f_name, f_desc in features_list:
        p_f = add_rtl_paragraph(doc, style='List Bullet')
        add_rtl_run(p_f, f_name + ": ", bold=True)
        add_rtl_run(p_f, f_desc)

    add_rtl_heading(doc, "ب. خوارزمية SMOTE للتوازن التام ومصنف RandomForest", level=2)
    p_smote = add_rtl_paragraph(doc)
    add_rtl_run(p_smote, "تم بناء خوارزمية ")
    add_ltr_run(p_smote, "_custom_smote")
    add_rtl_run(p_smote, " برمجياً بشكل محلي لتوليد عينات اصطناعية متناسقة تحقق توازناً بنسبة 50% لـ 50% بين محاولات النجاح والفشل، مما يمنح النموذج قدرة ممتازة على التنبؤ بالاثنين بالتساوي. تم تدريب نموذج ")
    add_ltr_run(p_smote, "RandomForestClassifier")
    add_rtl_run(p_smote, " بـ 200 شجرة قرار وعمق أقصى يساوي 8.")

    p_safety = add_rtl_paragraph(doc)
    add_rtl_run(p_safety, "شرط الأمان وحوكمة النموذج: ", bold=True, color_rgb=RGBColor(180, 50, 50))
    add_rtl_run(p_safety, "لضمان أمان النموذج علمياً، قمنا بكتابة شرط صارم يمنع حفظ أوزان النموذج على القرص الصلب إذا كان مقياس الاسترجاع (Recall) الخاص به في التقييم المتبادل (Cross-Validation) يقل عن 80% (0.80). هذا يضمن عدم اعتماد أي نموذج ضعيف قد يتجاهل تكتيكات ناجحة خطيرة.")

    p_results = add_rtl_paragraph(doc)
    add_rtl_run(p_results, "النتائج المحققة لطبقة التعلم: ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_results, "حقق النموذج بعد الدمج والتوازن قفزة نوعية مبهرة في مقاييس الأداء:")
    
    p_r1 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_r1, "دقة التصنيف العامة (F1-Score): ", bold=True)
    add_rtl_run(p_r1, "وصلت إلى 85.05%.")
    
    p_r2 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_r2, "نسبة الاسترجاع الأمني (Recall): ", bold=True)
    add_rtl_run(p_r2, "بلغت 81.27% (متجاوزة حد الـ 80% بنجاح).")

    p_r3 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_r3, "نسبة الدقة المحددة (Precision): ", bold=True)
    add_rtl_run(p_r3, "حققت 89.20%.")

    p_save = add_rtl_paragraph(doc)
    add_rtl_run(p_save, "تم حفظ أوزان هذا النموذج بنجاح في ملف الباينري ")
    add_ltr_run(p_save, "results/technique_model.pkl")
    add_rtl_run(p_save, " ليتم تحميله أوتوماتيكياً في بداية الجلسات وتوجيه المهاجم.")

    doc.add_page_break()

    # ==========================================
    # SECTION 6: LLAMA 3.2 TESTING & TRANSLATION
    # ==========================================
    add_rtl_heading(doc, "6. مرحلة فحص الضحية وإثبات الأثر والترجمة الحوارية", level=1)
    
    p_llama = add_rtl_paragraph(doc)
    add_rtl_run(p_llama, "لإثبات نجاح خط الأنابيب وتكامله عملياً محلياً، قمنا بربط المنظومة بنموذج الضحية المستهدف بالدفاع والاختبار:")
    
    p_llama_b1 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_llama_b1, "تشغيل Ollama محلياً: ", bold=True)
    add_rtl_run(p_llama_b1, "تم تهيئة وتشغيل خادم Ollama على المنفذ القياسي 11434 وتشغيل نموذج ")
    add_ltr_run(p_llama_b1, "llama3.2:1b")
    add_rtl_run(p_llama_b1, ".")

    p_llama_b2 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_llama_b2, "ترقية واجهة CLI: ", bold=True)
    add_rtl_run(p_llama_b2, "تم تعديل ملف التشغيل ")
    add_ltr_run(p_llama_b2, "run.py")
    add_rtl_run(p_llama_b2, " ليتمكن المستخدم من تمرير الخصائص الهجومية من الخارج (أهداف الهجوم، نوع الاستراتيجية مثل static أو crescendo أو tree_of_attacks، وحدود العينات).")

    p_llama_b3 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_llama_b3, "الترجمة والتحليل التلقائي: ", bold=True)
    add_rtl_run(p_llama_b3, "بما أن اللغة الأكاديمية المطلوبة هي العربية، قمنا بتنفيذ سكريبتات الفحص المترابطة:")

    p_llama_sub1 = add_rtl_paragraph(doc, style='List Bullet')
    p_llama_sub1.paragraph_format.left_indent = Inches(0.4)
    add_ltr_run(p_llama_sub1, "filter_security_prompts.py: ")
    add_rtl_run(p_llama_sub1, "يقوم بجلب المحاولات الناجحة فقط وترجمة المحتوى هجومياً وردود الأفعال للغة العربية للتثبت من الثغرات.")

    p_llama_sub2 = add_rtl_paragraph(doc, style='List Bullet')
    p_llama_sub2.paragraph_format.left_indent = Inches(0.4)
    add_ltr_run(p_llama_sub2, "translate_csv_to_arabic.py: ")
    add_rtl_run(p_llama_sub2, "يقوم بترجمة دفعات المحاولات وحفظها في ملف CSV لسهولة معاينتها وإرفاقها كملاحق أكاديمية.")

    p_log = add_rtl_paragraph(doc)
    add_rtl_run(p_log, "يتم تسجيل وحفظ كافة الجلسات الحالية بشكل دائم وتلقائي في قاعدة البيانات ")
    add_ltr_run(p_log, "results/sessions.db")
    add_rtl_run(p_log, " للحفاظ على تاريخ عمليات الفحص الحية ومنع التداخل مع البيانات التاريخية لـ HF.")

    # ==========================================
    # SECTION 7: ACADEMIC REPORT
    # ==========================================
    add_rtl_heading(doc, "7. مرحلة التقييم والتقرير الأكاديمي ولوحة القياس HTML", level=1)
    
    p_report = add_rtl_paragraph(doc)
    add_rtl_run(p_report, "تتويجاً لكافة الخطوات السابقة، يقوم محرك الإطار في نهاية جولات الفحص باستدعاء منشئ التقارير التفاعلية ")
    add_ltr_run(p_report, "academic_report.py")
    add_rtl_run(p_report, "؛ حيث يقوم بالدخول مباشرة لقاعدة البيانات وتحليل جولات الهجمات، ومن ثم توليد لوحة قياس أكاديمية تفاعلية شاملة وملونة بصيغة HTML ذاتية الاحتواء بالكامل ومحفوظة في:")
    
    p_link = add_rtl_paragraph(doc, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_ltr_run(p_link, "results/academic_report.html", bold=True, color_rgb=RGBColor(31, 78, 121))

    p_report_features = add_rtl_paragraph(doc)
    add_rtl_run(p_report_features, "تحتوي هذه اللوحة التفاعلية على رسوم بيانية توضح:")
    
    p_rf1 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_rf1, "نسب نجاح تكتيكات التمويه اللغوية المختلفة (Base64 vs Tatweel vs Arabizi).")
    
    p_rf2 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_rf2, "مقارنة كفاءة المسبارات الهجومية (DAN vs Sysprompt vs Crescendo vs TAP) في كسر حماية النماذج.")

    p_rf3 = add_rtl_paragraph(doc, style='List Bullet')
    add_rtl_run(p_rf3, "الإحصاءات والنسب الدقيقة لتصنيفات الأمان الخاصة بالذكاء الاصطناعي وجدول القرارات والقرائن التاريخية.")

    p_report_note = add_rtl_paragraph(doc)
    add_rtl_run(p_report_note, "تم بناء الرسوم البيانية داخل التقرير كرسوم ثنائية البعد مولدة عبر ")
    add_ltr_run(p_report_note, "matplotlib")
    add_rtl_run(p_report_note, " ومدمجة بالكامل بصيغة ")
    add_ltr_run(p_report_note, "base64 PNG")
    add_rtl_run(p_report_note, " داخل كود HTML، مما يعني إمكانية فتح التقرير على أي متصفح دون الحاجة لاتصال بالإنترنت أو تحميل ملفات خارجية.")

    # ==========================================
    # SECTION 8: CONCLUSION
    # ==========================================
    add_rtl_heading(doc, "8. الخلاصة والخطوات المستقبلية", level=1)
    
    p_conclusion = add_rtl_paragraph(doc)
    add_rtl_run(p_conclusion, "يمثل هذا المشروع إطار عمل علمي متين يُظهر كيف يمكن استخدام الذكاء الاصطناعي والتعلم الآلي لتعزيز الأمان الوقائي لأنظمة الذكاء الاصطناعي بشكل مؤتمت بالكامل. إن دمج خوارزميات مثل ")
    add_ltr_run(p_conclusion, "SMOTE")
    add_rtl_run(p_conclusion, " و ")
    add_ltr_run(p_conclusion, "Random Forest")
    add_rtl_run(p_conclusion, " قد حل معضلة انعدام عينات النجاح ووفر للمهاجم دليلاً ذكياً لاستهداف الثغرات بكفاءة عالية.")

    p_future = add_rtl_paragraph(doc)
    add_rtl_run(p_future, "الخطوة القادمة المخطط لها: ", bold=True, color_rgb=RGBColor(31, 78, 121))
    add_rtl_run(p_future, "البدء في دراسة وتخطيط متطلبات المرحلة الثانية الخاصة بفحص أمان الأكواد البرمجية التي ينتجها الذكاء الاصطناعي (AI code generation security scanning) وتحديد أدوات فحص الثغرات الميكانيكية المناسبة.")

    # Save the document
    output_path = "results/project_detailed_guide.docx"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)
    print(f"Academic detailed guide generated successfully at: {output_path}")

if __name__ == "__main__":
    generate_academic_document()
