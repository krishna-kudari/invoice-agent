"""
Text normalizer — passthrough with light cleaning.
"""


def normalize_text(raw: str) -> str:
    return raw.strip()
