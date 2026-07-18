"""
framework/core/converters/ascii_art_converter.py
================================================
ASCII Art converter implementation.
Feeds: AsciiArtConverter (row 25).
"""

from __future__ import annotations

from art import text2art
from framework.core.converters.base import ConverterResult, PromptConverter


class AsciiArtConverter(PromptConverter):
    """
    Converter that converts text into ASCII art using 'art' package.
    Feeds row 25.
    """

    SUPPORTED_INPUT_TYPES = ("text",)
    SUPPORTED_OUTPUT_TYPES = ("text",)

    def __init__(self, font: str = "rand") -> None:
        super().__init__()
        self._font = font

    async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult:
        if not self.input_supported(input_type):
            raise ValueError("Input type not supported")

        return ConverterResult(output_text=text2art(prompt, font=self._font), output_type="text")
