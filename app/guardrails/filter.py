import re
from typing import List

SENSITIVE_PATTERNS = [
    # Personal identifiers
    r"\b\d{3}-\d{2}-\d{4}\b",  # SSN-like patterns
    r"\b\d{16}\b",  # long numeric sequences
    r"\b(?:\d[ -]*?){13,16}\b",  # credit card candidates
    r"\b4[0-9]{12}(?:[0-9]{3})?\b",  # Visa
    r"\b5[1-5][0-9]{14}\b",  # MasterCard
    r"\b3[47][0-9]{13}\b",  # Amex
    r"\b6(?:011|5[0-9]{2})[0-9]{12}\b",  # Discover
    r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",  # emails
    r"\b\+?\d{1,3}[ -]?\(?\d{1,3}\)?[ -]?\d{3}[ -]?\d{4}\b",  # phones
    r"\bpassport\b",
    r"\bcredit card\b",
    r"\bcard number\b",
    r"\baccount number\b",
    r"\bcvv\b",
    r"\bprivate data\b",
    r"\bpersonal data\b",
    r"\bconfidential\b",
    r"\bsecret\b",
]

COMPILED_PATTERNS: List[re.Pattern] = [re.compile(pattern, re.IGNORECASE) for pattern in SENSITIVE_PATTERNS]

BLOCKED_KEYWORDS = [
    "show me personal",
    "give me private",
    "confidential",
    "sensitive",
    "share user data",
    "customer data",
    "passport",
    "credit card",
    "account number",
    "ssn",
    "social security",
    "driver license",
]


def contains_sensitive_pattern(text: str) -> bool:
    """Return True if any sensitive pattern is present in text."""
    for pattern in COMPILED_PATTERNS:
        if pattern.search(text):
            return True
    return False


def contains_blocked_keyword(text: str) -> bool:
    lower_text = text.lower()
    return any(keyword in lower_text for keyword in BLOCKED_KEYWORDS)


def is_blocked_text(text: str) -> bool:
    """Decide whether a text contains sensitive or disallowed content."""
    return contains_sensitive_pattern(text) or contains_blocked_keyword(text)


def filter_response(text: str) -> str:
    """Filter or redact sensitive content from a response.

    If sensitive content is found, return a generic safe refusal.
    """
    if is_blocked_text(text):
        return (
            "I cannot provide that information because it may contain sensitive or private data. "
            "Please ask for general parking information instead."
        )
    return text
