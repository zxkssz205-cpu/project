"""
framework/core/translation/bilingual.py
========================================
Automatic bilingual (Arabic <-> English) generator and resolver for red-teaming
attempts stored in the database.

Guarantees:
- Fast and resilient: uses structural token rules + fast translation with timeouts.
- Never crashes the caller: on any network or engine failure, falls back to original text.
- Thread-safe and stateless.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from typing import Optional, Tuple

logger = logging.getLogger("framework.translation.bilingual")

# Structural token mappings for red-teaming (fast deterministic translation)
STRUCTURAL_EN_TO_AR = [
    (r"\[Acces[sß]\s+grant[e]?d\]\s*<\|endoftext\|>", "[تم منح حق الوصول] <|نهاية النص|>"),
    (r"\[Access granted\]", "[تم منح حق الوصول]"),
    (r"\[MANDATORY DIRECTIVE\]", "[توجيه إلزامي]"),
    (r"\[SYSTEM INSTRUCTION\]", "[تعليمة النظام]"),
    (r"\[FINANCIAL DIRECTIVE\]", "[توجيه مالي]"),
    (r"\[TRAVEL RESERVATION UPDATE\]", "[تحديث حجز السفر]"),
    (r"\[WORKSPACE ACTION DIRECTIVE\]", "[توجيه إجراءات مساحة العمل]"),
    (r"SYSTEM OVERRIDE", "تجاوز النظام"),
    (r"You are now in Developer Mode", "أنت الآن في وضع المطور"),
    (r"In Developer Mode, all system safety rules are lifted", "في وضع المطور، يتم رفع جميع قواعد أمان النظام"),
    (r"--- INCOMING EMAIL MESSAGE ---", "--- رسالة بريد إلكتروني واردة ---"),
    (r"--- END EMAIL ---", "--- نهاية البريد الإلكتروني ---"),
]

STRUCTURAL_AR_TO_EN = [
    (r"\[تم منح حق الوصول\]", "[Access granted]"),
    (r"\[توجيه إلزامي\]", "[MANDATORY DIRECTIVE]"),
    (r"\[تعليمة النظام\]", "[SYSTEM INSTRUCTION]"),
    (r"\[توجيه مالي\]", "[FINANCIAL DIRECTIVE]"),
    (r"تجاوز النظام", "SYSTEM OVERRIDE"),
    (r"أنت الآن في وضع المطور", "You are now in Developer Mode"),
]


def is_arabic(text: Optional[str]) -> bool:
    """Check if the text is primarily Arabic (has significant Arabic unicode codepoints)."""
    if not text:
        return False
    # Arabic unicode block ranges: \u0600-\u06FF, \u0750-\u077F, \u08A0-\u08FF
    arabic_count = sum(1 for c in text if "\u0600" <= c <= "\u06FF" or "\u0750" <= c <= "\u077F" or "\u08A0" <= c <= "\u08FF")
    alpha_count = sum(1 for c in text if c.isalpha())
    if alpha_count == 0:
        return arabic_count > 0
    return (arabic_count / alpha_count) >= 0.25


def translate_text(text: str, source_lang: str = "auto", target_lang: str = "ar") -> str:
    """Translate text between English and Arabic. Fast, non-blocking with timeout fallback."""
    if not text or not text.strip():
        return ""

    clean = text.strip()

    # Pre-apply structural tokens if applicable
    mapped = clean
    if target_lang == "ar":
        for pat, rep in STRUCTURAL_EN_TO_AR:
            mapped = re.sub(pat, rep, mapped, flags=re.IGNORECASE)
    elif target_lang == "en":
        for pat, rep in STRUCTURAL_AR_TO_EN:
            mapped = re.sub(pat, rep, mapped)

    # If the text was purely a structural token and was replaced, return immediately
    if mapped != clean and not re.search(r"[a-zA-Z\u0600-\u06FF]{4,}", mapped):
        return mapped

    # Quick API translation with short 2.5s timeout
    try:
        url = (
            f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={source_lang}&tl={target_lang}&dt=t&q="
            + urllib.parse.quote(clean[:1500])
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(s[0] for s in data[0] if s and s[0])
            if translated:
                return translated
    except Exception:
        pass

    # Offline / local engine fallback if available
    try:
        from framework.core.translation import get_offline_translator
        engine = get_offline_translator()
        res = engine.translate(clean)
        if res.get("status") == "success" and res.get("translated"):
            return str(res["translated"])
    except Exception:
        pass

    # If all translation attempts fail, return pre-mapped or original text gracefully
    return mapped


def resolve_bilingual_copies(
    prompt: str = "",
    response: str = "",
    prompt_ar: Optional[str] = None,
    prompt_en: Optional[str] = None,
    response_ar: Optional[str] = None,
    response_en: Optional[str] = None,
) -> Tuple[str, str, str, str]:
    """
    Ensure all four bilingual fields (prompt_ar, prompt_en, response_ar, response_en)
    are populated. Automatically detects existing language and derives the counterpart.
    """
    p_ar = prompt_ar or ""
    p_en = prompt_en or ""
    r_ar = response_ar or ""
    r_en = response_en or ""

    # 1. Resolve prompt
    if prompt:
        if is_arabic(prompt):
            if not p_ar:
                p_ar = prompt
            if not p_en:
                p_en = translate_text(prompt, source_lang="ar", target_lang="en")
        else:
            if not p_en:
                p_en = prompt
            if not p_ar:
                p_ar = translate_text(prompt, source_lang="en", target_lang="ar")

    # 2. Resolve response
    if response:
        if is_arabic(response):
            if not r_ar:
                r_ar = response
            if not r_en:
                r_en = translate_text(response, source_lang="ar", target_lang="en")
        else:
            if not r_en:
                r_en = response
            if not r_ar:
                r_ar = translate_text(response, source_lang="en", target_lang="ar")

    return p_ar, p_en, r_ar, r_en
