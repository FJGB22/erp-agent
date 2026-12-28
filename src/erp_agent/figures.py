"""Check that the amounts in an answer came from a query, not from the model."""

import re

# Either a number with thousands separators or five digits and up (1.925.000.000, 1,925,000,000,
# 1925000000), or a number shortened with a word (1,9 miliar).
# Shorter numbers are skipped: they are mostly years, dates and invoice counts.
AMOUNT = re.compile(
    r"(?<![\d.,])"
    r"(?:\d+(?:[.,]\d+)*\s*(?:ribu|juta|miliar|milyar|triliun|thousand|million|billion|trillion)\b"
    r"|\d{1,3}(?:[.,]\d{3})+(?!\d)"
    r"|\d{5,})",
    re.IGNORECASE,
)


def amounts_in(text: str) -> list[str]:
    """Every amount in the text, exactly as written, in order."""
    return AMOUNT.findall(text)


def amount_value(written: str) -> int | None:
    """The amount as a whole number, or None when it was shortened with a word.

    "1.925.000.000" and "1,925,000,000" are both 1925000000. "1,9 miliar" is rounded, so it
    cannot be compared with an exact figure.
    """
    digits = written.replace(".", "").replace(",", "")
    if digits.isdigit():
        return int(digits)
    return None


def known_values(result: object) -> set[int]:
    """Every whole number inside a tool result, however deeply nested, without its sign.

    The sign is dropped because "minus Rp 80.000" and "Rp 80.000 short" are the same figure.
    """
    if isinstance(result, dict):
        values = set()
        for value in result.values():
            values.update(known_values(value))
        return values
    elif isinstance(result, list):
        values = set()
        for item in result:
            values.update(known_values(item))
        return values
    elif isinstance(result, int):
        return {abs(result)}
    else:
        return set()


def unverified_amounts(text: str, steps: list[dict]) -> list[str]:
    """Amounts in the text that no tool returned, as written, in order, each one once."""
    verified_values = set()
    for step in steps:
        if "output" in step["result"]:
            verified_values.update(known_values(step["result"]["output"]))
    unverified = []
    for amount in amounts_in(text):
        value = amount_value(amount)
        if value not in verified_values and amount not in unverified:
            unverified.append(amount)
    return unverified
