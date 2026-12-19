"""Framework exceptions with clear, actionable messages."""
from __future__ import annotations


class FrameworkError(Exception):
    """Base class for all framework errors."""


class PageActionError(FrameworkError):
    """A UI action (click, fill, wait) failed. The message names the page and element."""


class DataSetupError(FrameworkError):
    """Test data could not be created or cleaned up (for example, the API returned an error)."""


class UnsafeActionError(FrameworkError):
    """The test tried to go past the checkout screen (payment), which this suite must never do."""


class SiteUnavailableError(FrameworkError):
    """The site answered with a 5xx status, or did not answer at all: an environment issue, not a product defect.

    `status` is None when the server never responded (the request timed out). These are the only failures the
    suite reruns (see --only-rerun in pytest.ini)."""

    def __init__(self, status: int | None, method: str, url: str, timeout_s: str | None = None):
        self.status, self.method, self.url = status, method, url
        if status is None:
            self.reason = f"Site did not respond within {timeout_s}s to {method} {url}"
        else:
            self.reason = f"Site returned HTTP {status} on {method} {url}"
        super().__init__(f"{self.reason} – environment issue, not a product defect")
