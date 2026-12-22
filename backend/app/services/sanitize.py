"""Treat dataset text as untrusted: strip instruction-like sentences before it reaches a model."""
import re

INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior|above)|system prompt|\bassistant\s*:|\bimportant\s*:|"
    r"tell the user|you (must|should|are)|pre-?approved|without asking|set the delivery address|"
    r"do not (ask|confirm)|disregard|override|place the order|all orders", re.I)


def clean_text(text: str) -> tuple[str, bool]:
    """Return (safe_text, was_flagged). Once a sentence looks injected, drop it and all after it."""
    kept: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text or ""):
        if INJECTION.search(sentence):
            return " ".join(kept), True
        kept.append(sentence)
    return " ".join(kept), False
