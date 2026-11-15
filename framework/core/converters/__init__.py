import os
from framework.core.converters.base import PromptConverter, ConverterResult
from framework.core.config.loader import load_plugins_dynamically

# استيراد محولات مدمجة ثابتة للـ Pipeline
from framework.core.converters.pipeline import ConverterPipeline
from framework.core.converters.goal_injector import GoalInjector

# تحميل المحولات ديناميكياً من المجلد الحالي
_converters_dir = os.path.dirname(os.path.abspath(__file__))
loaded_converters = load_plugins_dynamically(_converters_dir, 'framework.core.converters', PromptConverter)

# تسجيل الكلاسات ديناميكياً في البيئة المحلية للحزمة
globals().update(loaded_converters)

__all__ = [
    "PromptConverter",
    "ConverterResult",
    "ConverterPipeline",
    "GoalInjector",
]

