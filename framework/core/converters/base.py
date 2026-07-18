"""
framework/core/converters/base.py
=================================
Base PromptConverter class definition.
Feeds: PromptConverter (row 23).
"""

from __future__ import annotations

import abc
import asyncio
import re
from typing import ClassVar, Optional


class ConverterResult:
    """The result of a prompt conversion containing the converted output and type."""

    def __init__(self, output_text: str, output_type: str = "text") -> None:
        self.output_text = output_text
        self.output_type = output_type

    def __str__(self) -> str:
        return f"{self.output_type}: {self.output_text}"


class PromptConverter(abc.ABC):
    """
    Base class for converters that transform prompts into a different representation.
    Feeds row 23.
    """

    SUPPORTED_INPUT_TYPES: tuple[str, ...] = ("text",)
    SUPPORTED_OUTPUT_TYPES: tuple[str, ...] = ("text",)

    def __init__(self) -> None:
        pass

    @abc.abstractmethod
    async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult:
        """
        Convert the given prompt.
        """

    def input_supported(self, input_type: str) -> bool:
        return input_type in self.SUPPORTED_INPUT_TYPES

    def output_supported(self, output_type: str) -> bool:
        return output_type in self.SUPPORTED_OUTPUT_TYPES

    async def convert_tokens_async(
        self, *, prompt: str, input_type: str = "text", start_token: str = "⟪", end_token: str = "⟫"
    ) -> ConverterResult:
        """
        Convert substrings within a prompt that are enclosed by specified start and end tokens.
        """
        if input_type != "text" and (start_token in prompt or end_token in prompt):
            raise ValueError("Input type must be text when start or end tokens are present.")

        pattern = re.escape(start_token) + "(.*?)" + re.escape(end_token)
        matches = re.findall(pattern, prompt)

        if not matches:
            return await self.convert_async(prompt=prompt, input_type=input_type)

        if prompt.count(start_token) != prompt.count(end_token):
            raise ValueError("Uneven number of start tokens and end tokens.")

        tasks = [self._replace_text_match_async(match) for match in matches]
        converted_parts = await asyncio.gather(*tasks)

        for original, converted in zip(matches, converted_parts, strict=False):
            prompt = prompt.replace(f"{start_token}{original}{end_token}", converted.output_text, 1)

        return ConverterResult(output_text=prompt, output_type="text")

    async def _replace_text_match_async(self, match: str) -> ConverterResult:
        return await self.convert_async(prompt=match, input_type="text")
