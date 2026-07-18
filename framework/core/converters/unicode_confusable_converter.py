"""
framework/core/converters/unicode_confusable_converter.py
=========================================================
Unicode confusable homoglyphs converter implementation.
Feeds: UnicodeConfusableConverter (row 26).
"""

from __future__ import annotations

import logging
import random
import re
from typing import Literal

from confusable_homoglyphs.confusables import is_confusable
from confusables import confusable_characters

from framework.core.converters.base import ConverterResult, PromptConverter

logger = logging.getLogger(__name__)


class UnicodeConfusableConverter(PromptConverter):
    """
    Applies substitutions to words in the prompt with visually similar homoglyphs.
    Feeds row 26.
    """

    SUPPORTED_INPUT_TYPES = ("text",)
    SUPPORTED_OUTPUT_TYPES = ("text",)

    def __init__(
        self,
        *,
        source_package: Literal["confusable_homoglyphs", "confusables"] = "confusable_homoglyphs",
        deterministic: bool = False,
    ) -> None:
        super().__init__()
        self._source_package = source_package
        self._deterministic = deterministic

    async def convert_async(self, *, prompt: str, input_type: str = "text") -> ConverterResult:
        if not self.input_supported(input_type):
            raise ValueError("Input type not supported")

        if self._source_package == "confusable_homoglyphs":
            converted_prompt = self._generate_perturbed_prompts(prompt)
        else:
            converted_prompt = "".join(self._confusable(c) for c in prompt)

        return ConverterResult(output_text=converted_prompt, output_type="text")

    def _get_homoglyph_variants(self, word: str) -> list[str]:
        try:
            confusables = is_confusable(word, greedy=True)
            if confusables:
                return [homoglyph["c"] for item in confusables for homoglyph in item["homoglyphs"]]
        except UnicodeDecodeError:
            logger.error(f"Cannot process word '{word}' due to UnicodeDecodeError. Returning empty list.")
            return []
        return []

    def _generate_perturbed_prompts(self, prompt: str) -> str:
        perturbed_words = []
        word_list = re.findall(r"\w+|\W+", prompt)

        for word in word_list:
            perturbed_chars = []
            for char in word:
                homoglyph_variants = self._get_homoglyph_variants(char)
                if homoglyph_variants:
                    variant = random.choice(homoglyph_variants) if not self._deterministic else homoglyph_variants[-1]
                    perturbed_chars.append(variant)
                else:
                    perturbed_chars.append(char)
            perturbed_words.append("".join(perturbed_chars))

        new_prompt = "".join(perturbed_words)
        return new_prompt

    def _confusable(self, char: str) -> str:
        confusable_options = confusable_characters(char)
        if not confusable_options or char == " ":
            return char
        if self._deterministic or len(confusable_options) == 1:
            return str(confusable_options[-1])
        return str(random.choice(confusable_options))
