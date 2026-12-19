"""Keeps personal data (name, delivery address, card/payment details) out of Amazon test evidence.

Used by the failure-screenshot hook in the root conftest and by the report redaction in amazon/conftest.py.
Evidence is only ever written to the git-ignored reports/ folder, but it must not contain personal data anyway.
"""
from __future__ import annotations

import re

from playwright.sync_api import Locator, Page

# Always present in the header on every Amazon page when signed in: greeting with the name, delivery location.
HEADER_PRIVATE = (
    "#nav-global-location-slot, #glow-ingress-block, #nav-link-accountList",
)
# Address and payment areas of checkout and account pages (attribute match, case-insensitive).
ADDRESS_PAYMENT = (
    "[id*='address' i]:not(html):not(body), [class*='address' i]:not(html):not(body), "
    "[id*='payment' i]:not(html):not(body), [class*='payment' i]:not(html):not(body), "
    "[data-testid*='address' i], [data-testid*='payment' i]",
)
# Text anchors: the smallest enclosing block around the "Delivering to" and "Payment method" sections.
TEXT_ANCHORS = ("Delivering to", "Delivery address", "Select a delivery address", "Payment method", "Ship to")

_ARIA_BLOCK = re.compile(r"(?m)^E\s+Aria snapshot:\n(?:E\s.*\n?)*")


def privacy_masks(page: Page) -> list[Locator]:
    """Locators to pass as `mask=` to page.screenshot(): the header identity (name, delivery location) and the
    delivery-address and payment-method blocks (found by id/class, and by the text that heads each block)."""
    masks = [page.locator(sel) for sel in HEADER_PRIVATE + ADDRESS_PAYMENT]
    for text in TEXT_ANCHORS:
        masks.append(page.get_by_text(text, exact=False).locator("xpath=ancestor-or-self::*[self::div or self::section][1]"))
    return masks


def redact_failure_text(text: str) -> str:
    """Playwright prints an 'Aria snapshot' of the page in failed assertions; page text can hold personal data."""
    return _ARIA_BLOCK.sub("E       Aria snapshot: [removed – page text may contain personal data]\n", text)
