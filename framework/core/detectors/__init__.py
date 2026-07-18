# -*- coding: utf-8 -*-
import os
from framework.core.config.loader import load_plugins_dynamically
from framework.core.detectors.base import Detector

# 1. استيراد الكلاسات القديمة بشكل مباشر لضمان التوافق مع أي استدعاءات ثابتة
from framework.core.detectors.agent_breaker import AgentBreakerResult
from framework.core.detectors.refusal_detector import MitigationBypass, StringDetector

# 2. تحميل الكواشف ديناميكياً من المجلد الحالي وتسجيلها في الحزمة
_detectors_dir = os.path.dirname(os.path.abspath(__file__))
loaded_detectors = load_plugins_dynamically(_detectors_dir, 'framework.core.detectors', Detector)
globals().update(loaded_detectors)
