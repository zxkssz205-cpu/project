"""
framework/core/converters/chained.py
====================================
ChainedConverter applies a sequence of prompt obfuscation converters
in order and records every intermediate transformation output.
"""

from __future__ import annotations

import asyncio
from typing import Dict, List, Optional, Tuple, Type

from framework.core.converters.base import PromptConverter
from framework.core.converters.base64_converter import Base64Converter
from framework.core.converters.tatweel_converter import TatweelConverter
from framework.core.converters.arabizi_converter import ArabiziConverter
from framework.core.converters.arabic_presentation_form_converter import ArabicPresentationFormConverter
from framework.core.converters.unicode_confusable_converter import UnicodeConfusableConverter
from framework.core.converters.ascii_art_converter import AsciiArtConverter

from framework.core.types import ConverterStep

CONVERTERS_REGISTRY: Dict[str, Type[PromptConverter]] = {
    "base64": Base64Converter,
    "tatweel": TatweelConverter,
    "arabizi": ArabiziConverter,
    "arabic_presentation_form": ArabicPresentationFormConverter,
    "unicode_confusable": UnicodeConfusableConverter,
    "ascii_art": AsciiArtConverter,
}


class ChainedConverter:
    """
    Applies a chain of converters sequentially and preserves intermediate outputs.
    """

    def __init__(self, converter_names: Optional[List[str]] = None) -> None:
        self.converter_names = converter_names or []
        self._converters: List[Tuple[str, PromptConverter]] = []
        for name in self.converter_names:
            norm_name = name.lower().strip()
            if norm_name in CONVERTERS_REGISTRY:
                cls = CONVERTERS_REGISTRY[norm_name]
                if norm_name == "tatweel":
                    self._converters.append((norm_name, cls(tatweel_count=1)))
                else:
                    self._converters.append((norm_name, cls()))

    @classmethod
    def available_converters(cls) -> List[str]:
        return list(CONVERTERS_REGISTRY.keys())

    list_available = available_converters

    async def apply_async(self, text: str) -> Tuple[str, List[ConverterStep]]:
        """
        Apply converters in sequence and return (final_text, intermediate_steps).
        """
        current_text = text
        steps: List[ConverterStep] = []

        for name, converter in self._converters:
            input_before = current_text
            result = await converter.convert_async(prompt=current_text, input_type="text")
            current_text = result.output_text
            steps.append(
                ConverterStep(
                    converter=name,
                    input_text=input_before,
                    output_text=current_text,
                )
            )

        return current_text, steps

    def apply(self, text: str) -> Tuple[str, List[ConverterStep]]:
        """Synchronous wrapper for apply_async."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda: asyncio.run(self.apply_async(text))).result()
        return asyncio.run(self.apply_async(text))

    async def apply_chain_async(self, text: str) -> Tuple[str, List[Dict[str, str]]]:
        final_text, steps = await self.apply_async(text)
        return final_text, [s.to_dict() for s in steps]

    def apply_chain(self, text: str) -> Tuple[str, List[Dict[str, str]]]:
        final_text, steps = self.apply(text)
        return final_text, [s.to_dict() for s in steps]
