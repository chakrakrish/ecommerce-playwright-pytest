"""Framework exceptions with clear, actionable messages."""


class FrameworkError(Exception):
    """Base class for all framework errors."""


class PageActionError(FrameworkError):
    """A UI action (click, fill, wait) failed. The message names the page and element."""


class DataSetupError(FrameworkError):
    """Test data could not be created or cleaned up (for example, the API returned an error)."""


class UnsafeActionError(FrameworkError):
    """The test tried to go past the checkout screen (payment), which this suite must never do."""


class SiteUnavailableError(FrameworkError):
    """The site answered a page load or form submit with a 5xx status: an environment issue, not a product defect."""

    def __init__(self, status: int, method: str, url: str):
        self.status, self.method, self.url = status, method, url
        super().__init__(f"Site returned HTTP {status} on {method} {url} – environment issue, not a product defect")
