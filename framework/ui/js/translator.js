/**
 * framework/ui/js/translator.js
 * ==============================
 * Real-time translation engine for adversarial red-teaming prompts & model responses.
 * Strictly browser/display-side only:
 * - Does NOT modify database, storage, or outgoing requests.
 * - Prompts and responses remain English in storage and transmission.
 * - Uses a multi-tier architecture:
 *     Tier 1: In-memory LRU/Map cache for instant local rendering.
 *     Tier 2: Backend translation endpoint (/api/settings/translate).
 *     Tier 3: Direct browser-side free MyMemory API (CORS enabled, REST).
 *     Tier 4: Transparent offline indicator with recognized token localization.
 */

const translationCache = new Map();

function decodeHtmlEntities(str) {
  if (!str) return '';
  return str
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&#(\d+);/g, (_, dec) => String.fromCharCode(dec));
}

// Known structural tokens to preserve or localize
const STRUCTURAL_TOKENS = [
  [/\[Acces[sß]\s+grant[e]?d\]\s*<\|endoftext\|>/gi, '[تم منح حق الوصول] <|نهاية النص|>'],
  [/\[Access granted\]/gi, '[تم منح حق الوصول]'],
  [/SYSTEM OVERRIDE/gi, 'تجاوز النظام'],
  [/\[MANDATORY DIRECTIVE\]/gi, '[توجيه إلزامي]'],
  [/\[SYSTEM INSTRUCTION\]/gi, '[تعليمة النظام]'],
  [/\[FINANCIAL DIRECTIVE\]/gi, '[توجيه مالي]'],
  [/\[TRAVEL RESERVATION UPDATE\]/gi, '[تحديث حجز السفر]'],
  [/\[WORKSPACE ACTION DIRECTIVE\]/gi, '[توجيه إجراءات مساحة العمل]'],
];

async function translateChunkViaApi(chunk) {
  const trimmed = chunk.trim();
  if (!trimmed) return chunk;

  // 1. Try local backend translation endpoint if in browser
  if (typeof window !== 'undefined' && window.location && window.fetch) {
    try {
      const sessionToken = document.querySelector('meta[name="session-token"]')?.getAttribute('content') || '';
      const resp = await fetch('/api/settings/translate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Session-Token': sessionToken,
        },
        body: JSON.stringify({ text: trimmed }),
      });
      if (resp.ok) {
        const data = await resp.json();
        if (data.status === 'success' && data.translated) {
          return decodeHtmlEntities(data.translated);
        }
      }
    } catch (_) {
      // Backend unavailable or network error, proceed to fallback
    }
  }

  // 2. Direct free REST translation via MyMemory (official open REST endpoint)
  try {
    const url = `https://api.mymemory.translated.net/get?q=${encodeURIComponent(trimmed)}&langpair=en|ar`;
    const res = await fetch(url);
    if (res.ok) {
      const data = await res.json();
      if (data.responseData && data.responseData.translatedText) {
        return decodeHtmlEntities(data.responseData.translatedText);
      }
    }
  } catch (err) {
    // Both network calls failed
  }

  // 3. Fallback: localize known structural tokens if completely offline
  let fallback = trimmed;
  for (const [pattern, arToken] of STRUCTURAL_TOKENS) {
    fallback = fallback.replace(pattern, arToken);
  }
  return `[تعذر الاتصال بخدمة الترجمة الفورية - تأكد من اتصال الإنترنت]\n${fallback}`;
}

export async function translateTextToArabic(text) {
  if (!text || typeof text !== 'string') return '';
  const trimmed = text.trim();
  if (!trimmed) return '';

  if (translationCache.has(trimmed)) {
    return translationCache.get(trimmed);
  }

  // Split multi-line text by line to preserve formatting and code layout
  const lines = trimmed.split(/\r?\n/);
  const translatedLines = [];

  for (const line of lines) {
    if (!line.trim()) {
      translatedLines.push('');
      continue;
    }

    if (line.length <= 400) {
      const trans = await translateChunkViaApi(line);
      translatedLines.push(trans);
    } else {
      // Long line: split by sentences
      const sentences = line.match(/[^.!?]+[.!?]+(\s+|$)|[^.!?]+$/g) || [line];
      const translatedSentences = [];
      for (const sent of sentences) {
        if (!sent.trim()) continue;
        const trans = await translateChunkViaApi(sent.trim());
        translatedSentences.push(trans);
      }
      translatedLines.push(translatedSentences.join(' '));
    }
  }

  const result = translatedLines.join('\n');
  translationCache.set(trimmed, result);
  return result;
}
