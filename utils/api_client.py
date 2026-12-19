"""Account API used for fast test-data setup and cleanup.

Creating users through the API keeps the UI tests focused on what they verify
(sign-up itself is covered by the end-to-end UI test) and makes them faster.
"""
from __future__ import annotations

from playwright.sync_api import APIRequestContext

from utils.data_factory import User
from utils.exceptions import DataSetupError, SiteUnavailableError
from utils.logger import get_logger

log = get_logger("api")
REQUEST_TIMEOUT_MS = 30_000


class AccountApi:
    def __init__(self, request: APIRequestContext, api_base_url: str):
        self.request = request
        self.api_base_url = api_base_url

    def _json(self, response, action: str, method: str) -> dict:
        if response.status >= 500:  # the demo site is throttling: an environment issue, not bad test data
            raise SiteUnavailableError(response.status, method, response.url)
        try:
            return response.json()
        except Exception as exc:  # non-JSON body (e.g. an error page)
            raise DataSetupError(f"{action}: HTTP {response.status}, body is not JSON") from exc

    def create_account(self, user: User) -> None:
        """Creates the user. The public API is occasionally flaky, so one retry is made before failing."""
        last_error: Exception | None = None
        for attempt in (1, 2):
            try:
                response = self.request.post(
                    f"{self.api_base_url}/createAccount", form=user.as_api_form(), timeout=REQUEST_TIMEOUT_MS
                )
                body = self._json(response, "createAccount", "POST")
                # The API reports its real result in 'responseCode' (HTTP status is always 200).
                if body.get("responseCode") != 201:
                    raise DataSetupError(f"createAccount failed for {user.email}: {body}")
                log.info("Created test user %s via API", user.email)
                return
            except Exception as exc:  # network error, non-JSON body or API error
                last_error = exc
                log.warning("createAccount attempt %s failed for %s: %s", attempt, user.email, exc)
        if isinstance(last_error, SiteUnavailableError):
            raise last_error  # reported (and rerun) as an environment failure
        raise DataSetupError(f"Could not create test user {user.email}") from last_error

    def delete_account(self, email: str, password: str) -> None:
        """Best-effort cleanup used in fixture teardown: it never raises, so it cannot turn a passing test into an ERROR."""
        try:
            response = self.request.delete(
                f"{self.api_base_url}/deleteAccount", form={"email": email, "password": password},
                timeout=REQUEST_TIMEOUT_MS,
            )
            body = self._json(response, "deleteAccount", "DELETE")
        except Exception as exc:
            log.warning("Cleanup of test user %s failed (leftover account on the site): %s", email, exc)
            return
        if body.get("responseCode") == 200:
            log.info("Deleted test user %s", email)
        else:
            log.info("Cleanup for %s: %s", email, body.get("message"))
