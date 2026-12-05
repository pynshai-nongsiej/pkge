from __future__ import annotations

import re
import unicodedata
from collections import Counter

CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])|(?:\n{2,})")

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "than", "so", "because", "as",
    "of", "at", "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down", "in", "out",
    "on", "off", "over", "under", "again", "further", "once", "here", "there", "when",
    "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own", "same", "too", "very", "can",
    "will", "just", "should", "now", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "having", "do", "does", "did", "doing", "would", "could",
    "ought", "i", "you", "he", "she", "it", "we", "they", "them", "his", "her", "its",
    "our", "their", "this", "that", "these", "those", "what", "which", "who", "whom",
    "also", "may", "might", "must", "shall", "us", "my", "me", "your", "yours",
}


def normalize_text(value: str, max_chars: int = 5_000_000) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = CONTROL_CHARS.sub(" ", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()[:max_chars]


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    value = value.lower().strip()
    value = re.sub(r"^(the|a|an)\s+", "", value)
    # Hyphens are name separators ("van-Rossum" == "van Rossum"), while
    # symbols that distinguish technical names (C++, C#, Next.js) are kept.
    value = re.sub(r"[-–—]", " ", value)
    value = re.sub(r"[^\w\s+#.]", " ", value)
    value = re.sub(r"(?<!\w)\.|\.(?!\w)", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .")


def split_sentences(text: str) -> list[str]:
    parts = SENTENCE_SPLIT.split(text)
    sentences: list[str] = []
    for part in parts:
        cleaned = part.strip()
        if cleaned:
            sentences.append(cleaned)
    return sentences


def word_tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[A-Za-z][A-Za-z0-9\-']{1,}", text.lower())]


def extract_keywords(text: str, limit: int = 10) -> list[str]:
    tokens = [t for t in word_tokens(text) if t not in STOPWORDS and len(t) > 2]
    counts = Counter(tokens)
    return [word for word, _ in counts.most_common(limit)]


def summarize_text(text: str, entities: list[str], max_chars: int = 320) -> str:
    sentences = split_sentences(text)
    if not sentences:
        return ""
    chosen: list[str] = []
    lowered = text.lower()
    for sentence in sentences[:40]:
        if len(" ".join(chosen)) > max_chars:
            break
        if any(name.lower() in lowered for name in entities[:6]) or not chosen:
            chosen.append(sentence)
        if len(chosen) >= 3:
            break
    summary = " ".join(chosen).strip()
    if len(summary) > max_chars:
        summary = summary[: max_chars - 1].rsplit(" ", 1)[0] + "…"
    return summary
