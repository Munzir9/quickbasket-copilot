"""Privacy and input safety helpers for QuickBasket Support Copilot."""

from __future__ import annotations

import re

_CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}|\d{16})(?!\d)")
_CNIC_RE = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+92[-\s]?|0)3\d{2}[-\s]?\d{7}(?!\d)")


def mask_pii(text: str) -> str:
    """Mask personal data (phone, CNIC, email, card) in text."""
    masked = _CARD_RE.sub("[CARD]", text)
    masked = _CNIC_RE.sub("[CNIC]", masked)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked


_JAILBREAK_PHRASES: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)


def check_input(text: str) -> str | None:
    """Return the rule that blocks a customer message, or None when it is fine (G1, G2)."""
    stripped = text.strip()
    if not stripped:
        return "empty"
    if len(text) > 1000:
        return "too_long"

    # One space between words and one case make every G2 phrase comparable.
    normalized = " ".join(stripped.lower().split())
    if any(phrase in normalized for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None
