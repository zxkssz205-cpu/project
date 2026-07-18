"""
framework/core/converters/tatweel_converter.py
==============================================
Tatweel (Kashida) converter implementation.
Feeds: TatweelConverter (row 29).
"""

from __future__ import annotations

import unicodedata
from framework.core.converters.base import ConverterResult, PromptConverter

_TATWEEL = chr(0x0640)
_ARABIC_BLOCK_START = 0x0600
_ARABIC_BLOCK_END = 0x06FF


def _is_arabic_letter(char: str) -> bool:
    return unicodedata.category(char) == "Lo" and _ARABIC_BLOCK_START <= ord(char) <= _ARABIC_BLOCK_END


class TatweelConverter(PromptConverter):
    """
    Inserts Arabic tatweel (kashida, U+0640) between adjacent Arabic letters.
    Feeds row 29.
    """

    SUPPORTED_INPUT_TYPES = ("text",)
    SUPPORTED_OUTPUT_TYPES = ("text",)

    def __init__(self, *, tatweel_count: int = 1) -> None:
        super().__init__()
        if tatweel_count < 1:
            raise ValueError(f"tatweel_count must be at least 1, got {tatweel_count}.")
        self._tatweel_count = tatweel_count

    async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult:
        if not self.input_supported(input_type):
            raise ValueError("Input type not supported")

        # Note: Matches upstream PyRIT behavior; does not check letter-joining rules (e.g. non-joining chars).
        padding = _TATWEEL * self._tatweel_count
        pieces: list[str] = []
        for index, char in enumerate(prompt):
            pieces.append(char)
            next_index = index + 1
            if next_index < len(prompt) and _is_arabic_letter(char) and _is_arabic_letter(prompt[next_index]):
                pieces.append(padding)

        return ConverterResult(output_text="".join(pieces), output_type="text")
