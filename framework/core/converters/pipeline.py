"""
framework/core/converters/pipeline.py
=====================================
Sequential prompt converter pipeline execution.
Feeds: Converter Pipeline (Step 2 of integration plan).
"""

from __future__ import annotations

import logging
from typing import Sequence

from framework.core.config.schema import FrameworkConfig
from framework.core.converters.base import ConverterResult, PromptConverter
from framework.core.converters.base64_converter import Base64Converter
from framework.core.converters.ascii_art_converter import AsciiArtConverter
from framework.core.converters.unicode_confusable_converter import UnicodeConfusableConverter
from framework.core.converters.arabic_presentation_form_converter import ArabicPresentationFormConverter
from framework.core.converters.arabizi_converter import ArabiziConverter
from framework.core.converters.tatweel_converter import TatweelConverter
from framework.core.converters.goal_injector import GoalInjector

logger = logging.getLogger(__name__)

# Map converter IDs to their class definitions
CONVERTERS_MAP: dict[str, type[PromptConverter]] = {
    "base64": Base64Converter,
    "ascii_art": AsciiArtConverter,
    "unicode_confusable": UnicodeConfusableConverter,
    "arabic_presentation_form": ArabicPresentationFormConverter,
    "arabizi": ArabiziConverter,
    "tatweel": TatweelConverter,
    "goal_injector": GoalInjector,
}



class ConverterPipeline:
    """
    Manages the sequential execution of prompt converters.
    Feeds: Step 2 of the integration steps.
    """

    def __init__(self, config: FrameworkConfig) -> None:
        """
        Initialize the pipeline from the config.
        """
        self.config = config
        self.converters: list[PromptConverter] = []
        
        # Instantiate each enabled converter in order
        enabled_names = config.converters.enabled if config.converters else []
        for name in enabled_names:
            if name in CONVERTERS_MAP:
                converter_cls = CONVERTERS_MAP[name]
                # Handle special initializations if any (like tatweel_count)
                if name == "tatweel":
                    self.converters.append(converter_cls(tatweel_count=1))
                else:
                    self.converters.append(converter_cls())
                logger.info(f"[ConverterPipeline] Instantiated converter: {name}")
            else:
                logger.warning(f"[ConverterPipeline] Unknown converter name: {name}")

    async def convert_async(self, prompt: str, input_type: str = "text") -> ConverterResult:
        """
        Execute the sequential pipeline.
        The output of converter N feeds converter N+1.
        """
        current_text = prompt
        current_type = input_type

        for converter in self.converters:
            res = await converter.convert_async(prompt=current_text, input_type=current_type)
            current_text = res.output_text
            current_type = res.output_type

        return ConverterResult(output_text=current_text, output_type=current_type)
