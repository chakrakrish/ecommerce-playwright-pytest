"""Small reusable helpers."""
import re
from re import Pattern


def parse_price(text: str) -> int:
    """'Rs. 1,500' -> 1500. Raises ValueError if no number is found."""
    digits = re.sub(r"[^\d]", "", text or "")
    if not digits:
        raise ValueError(f"No price found in '{text}'")
    return int(digits)


def exact(text: str) -> Pattern[str]:
    """Regex for Locator has_text that matches the whole text, not a substring ('Blue Top' != 'Sleeves Top Blue')."""
    return re.compile(rf"^\s*{re.escape(text)}\s*$")
