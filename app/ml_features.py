"""Tokenizer shared by training and inference.

It lives in the package because the saved vectorizer refers to it by import path.
"""

import re

_TOKEN = re.compile(r"\\[a-z]+|[a-z]+|\d+(?:\.\d+)?|[\^_=+\-*/<>!|%()\[\]{}]")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def tokenize_math(text: str) -> list[str]:
    """Split a problem into words, LaTeX commands and symbols; numbers become ``<num>``."""
    return ["<num>" if _NUMBER.fullmatch(t) else t for t in _TOKEN.findall(text.lower())]
