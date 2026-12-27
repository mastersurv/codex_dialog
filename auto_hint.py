"""Presentation limits for streamed automatic hints only."""
import re

LIMIT = 450
MAX_SENTENCES = 4
RULES = f"""
Обязательный формат автоподсказки имеет приоритет над пожеланиями о длине и оформлении.
Если нужен ответ, дай одну готовую устную реплику. Ориентир — 3–{MAX_SENTENCES} предложения
в одном абзаце, максимум {LIMIT} символов. На простой вопрос можно ответить короче. Сразу суть, без повтора вопроса, заголовков, списков и Markdown.
Даже если просят код, SQL-запрос или команду, объясни подход словами без синтаксиса,
листингов и имён системных таблиц. При отсутствии вопроса сохраняй правило NO_HINT.
"""

# Stop at code boundaries even if the closing fence has not arrived yet.
CODE = re.compile(
    r"```|~~~|(?im:^[ \t]*(?:>>>|\$ |#include|(?:async )?def |class \w+[:(]|"
    r"from \w+ import |import \w+|(?:let|const|var) \w+\s*=|\w+\s*=\s*[^=]|"
    r"(?:print|console\.log)\(|(?:sudo|curl|pip|npm|docker)\s+))|"
    r"(?i:\b(?:select|insert\s+into|delete\s+from|create\s+(?:table|index)|"
    r"alter\s+table|drop\s+table|update\s+\w+\s+set|with\s+\w+\s+as|"
    r"explain\s+analyze|show\s+(?:processlist|engine))\b(?=\s+[`*\w(]|$))"
)
MARKER = re.compile(r"(?m)^[ \t]*(?:#{1,6}|[-*•>]|\d+[.)])\s+")


def compact_hint(text):
    text = text.strip()
    if not text or "NO_HINT".startswith(text) or text.startswith("NO_HINT"):
        return ""
    text = CODE.split(text, maxsplit=1)[0]
    text = MARKER.sub("", text)
    text = re.sub(r"`([^\n`]*)`", r"\1", text)
    text = text.split("`", 1)[0].replace("**", "").replace("__", "")
    text = " ".join(text.split()).strip()
    sentences = list(re.finditer(r"[.!?]+(?=\s|$)", text))
    if text.endswith(":"):
        text = text[:sentences[-1].end()] if sentences else ""
    if len(sentences) >= MAX_SENTENCES:
        text = text[:sentences[MAX_SENTENCES - 1].end()]
    if len(text) > LIMIT:
        for sentence in reversed(sentences[:MAX_SENTENCES]):
            if sentence.end() <= LIMIT:
                return text[:sentence.end()]
        prefix = text[:LIMIT - 1]
        text = (prefix.rsplit(" ", 1)[0] if " " in prefix else prefix) + "…"
    return text
