"""
framework/core/converters/arabic_presentation_form_converter.py
===============================================================
Arabic presentation forms converter implementation.
Feeds: ArabicPresentationFormConverter (row 27).
"""

from __future__ import annotations

import unicodedata
from framework.core.converters.base import ConverterResult, PromptConverter


def _build_isolated_form_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for code_point in range(0xFE70, 0xFF00):
        char = chr(code_point)
        decomposition = unicodedata.decomposition(char)
        if not decomposition.startswith("<isolated>"):
            continue
        parts = decomposition.split()
        if len(parts) != 2:
            continue
        base = chr(int(parts[1], 16))
        mapping[base] = char
    return mapping


_ARABIC_TO_ISOLATED: dict[str, str] = _build_isolated_form_map()


class ArabicPresentationFormConverter(PromptConverter):
    """
    Substitutes Arabic letters with their isolated Arabic Presentation Forms-B glyphs.
    Feeds row 27.
    """

    SUPPORTED_INPUT_TYPES = ("text",)
    SUPPORTED_OUTPUT_TYPES = ("text",)

    async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult:
        if not self.input_supported(input_type):
            raise ValueError("Input type not supported")

        converted_text = "".join(_ARABIC_TO_ISOLATED.get(char, char) for char in prompt)
        return ConverterResult(output_text=converted_text, output_type="text")
