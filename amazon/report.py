"""What the HTML report says about the Amazon.in suite (used by the root conftest when Amazon tests are selected)."""
from amazon.config import amazon_settings

TITLE = "Amazon.in – UI Automation Test Report (opt-in suite)"
APPLICATION = "amazon.in (live production site)"
LOGIN = "Saved session from a manual login (OTP entered by a person)"
WORKERS = "1 (parallel runs are not allowed for this suite)"
SCOPE = (
    "Amazon.in: sign-up validation, login, search, cart and checkout (stops before payment). "
    "New-user sign-up is not automated because it sends an OTP to a real mobile number. "
    "An order guard blocks any order request. Personal data is masked in failure evidence."
)


def base_url() -> str:
    return amazon_settings().base_url
