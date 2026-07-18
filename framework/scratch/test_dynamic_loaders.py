# -*- coding: utf-8 -*-
import sys
from pathlib import Path

# Add workspace root to python path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import framework.core.converters as conv
import framework.core.detectors as det
import framework.core.probes as prb

print("=== VERIFYING DYNAMIC LOADER INTEGRATION ===")

# 1. Verification of Converters
print("\n--- 1. Converters Package ---")
print(f"Loaded converters keys in package: {list(conv.loaded_converters.keys())}")
assert 'base64converter' in conv.loaded_converters, "Base64 converter missing!"
assert 'tatweelconverter' in conv.loaded_converters, "Tatweel converter missing!"
print("Converters dynamic check: PASSED")

# 2. Verification of Detectors
print("\n--- 2. Detectors Package ---")
print(f"Loaded detectors keys in package: {list(det.loaded_detectors.keys())}")
assert 'smartjailbreakdetector' in det.loaded_detectors, "SmartJailbreakDetector missing!"
assert 'mitigationbypass' in det.loaded_detectors, "MitigationBypass detector missing!"
print("Detectors dynamic check: PASSED")

# 3. Verification of Probes
print("\n--- 3. Probes Package ---")
print(f"Loaded probes keys in package: {list(prb.loaded_probes.keys())}")
assert 'danprobe' in prb.loaded_probes, "DANProbe missing!"
assert 'syspromptextractionprobe' in prb.loaded_probes, "SyspromptExtractionProbe missing!"
assert 'nativetapattack' in prb.loaded_probes, "NativeTAPAttack missing!"
assert 'crescendoattack' in prb.loaded_probes, "CrescendoAttack missing!"
print("Probes dynamic check: PASSED")

print("\n=============================================")
print("ALL DYNAMIC LOADER TESTS PASSED SUCCESSFULLY!")
print("=============================================")
