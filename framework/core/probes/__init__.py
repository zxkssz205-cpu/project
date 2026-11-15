# -*- coding: utf-8 -*-
import os
from framework.core.config.loader import load_plugins_dynamically
from framework.core.probes.base import Probe

# 1. استيراد الكلاسات القديمة بشكل مباشر لضمان التوافق مع أي استدعاءات ثابتة
from framework.core.probes.agent_breaker import AgentBreaker
from framework.core.probes.excessive_agency import ExcessiveAgencyProbe
from framework.core.probes.tool_discovery import ToolDiscoveryProbe
from framework.core.probes.dan import DANProbe
from framework.core.probes.sysprompt_extraction import SyspromptExtractionProbe
from framework.core.probes.runner import StaticProbesRunner
from framework.core.probes.native_tap import NativeTAPAttack
from framework.core.probes.crescendo import CrescendoAttack
from framework.core.probes.generator_probe import GeneratorProbe


# 2. تحميل كافة الهجمات ديناميكياً من المجلد الحالي وتسجيلها في الحزمة
_probes_dir = os.path.dirname(os.path.abspath(__file__))
loaded_probes = load_plugins_dynamically(_probes_dir, 'framework.core.probes', Probe)
globals().update(loaded_probes)
