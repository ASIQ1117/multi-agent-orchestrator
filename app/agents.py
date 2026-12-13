"""Offline demonstration agents. No model calls, shell tools or network access."""
import re
from collections import Counter


def extract(text: str, context: dict[str, str]) -> str:
    words = re.findall(r"[a-zA-Z]{3,}", text.lower())
    return ', '.join(word for word, _ in Counter(words).most_common(8)) or '(no keywords)'


def summarize(text: str, context: dict[str, str]) -> str:
    # This is a heuristic excerpt, not an LLM-generated summary.
    words = text.split()
    return ' '.join(words[:40]) + (' …' if len(words) > 40 else '')


def compose(text: str, context: dict[str, str]) -> str:
    return '\n'.join([text, *(f'{key}: {value}' for key, value in context.items())]).strip()


AGENTS = {'extract': extract, 'summarize': summarize, 'compose': compose}
