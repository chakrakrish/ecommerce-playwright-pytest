# E-commerce UI Automation – Python · Playwright · Pytest

> **Two suites in one repository.** The **main suite** (`tests/`, automationexercise.com) is the assessment submission and is what
> `pytest` and CI run. The **Amazon.in suite** (`amazon/`) is an *additional, opt-in* suite on a live site; it is never run by
> default or in CI. See [Amazon.in suite](#amazonin-suite-additional-opt-in) at the end.

Automated tests for an e-commerce web application covering the journey
**sign-up → login → search → product → add to cart → cart validation → checkout**.
The suite stops at the checkout screen; **no payment is ever made**.

## Application under test

**https://automationexercise.com** – a public e-commerce site built for automation practice.

**Why not Amazon or Flipkart?** The brief's happy flow starts with *new user sign-up* on every run.
Amazon and Flipkart require OTP verification (mobile or email) for sign-up, and use bot
detection and CAPTCHA against automated browsers. A suite on those sites would need a real
phone number per run, could not be run by a reviewer, and would conflict with their terms
of use. automationexercise.com offers the same user journey (sign-up, login, search,
product details, cart, checkout with address review) and can be run repeatedly and safely.

## Tech stack

| Area | Tool |
|---|---|
| Language / runner | Python 3.10+, Pytest |
| Browser automation | Playwright (via `pytest-playwright`) |
| Parallel execution | `pytest-xdist` |
| Reruns (environment failures only) | `pytest-rerunfailures` |
| Reports | `pytest-html` (single-file report), Allure (`allure-pytest`) |
| Test data | JSON files + Faker (unique users), account API for setup and cleanup |
| Configuration | YAML per environment + environment-variable overrides (`python-dotenv`) |

## Project structure

```
ecommerce-automation/
├── config/settings.yaml      # environments (qa, staging), timeouts, blocked ad hosts
├── components/header.py      # top navigation shared by all pages (component object)
├── pages/                    # Page Object Model – one class per screen
│   ├── base_page.py          #   shared actions, logging, Allure steps, error handling
│   ├── signup_login_page.py  #   /login  – sign-up and login forms
│   ├── account_info_page.py  #   /signup – account details, "Account Created!"
│   ├── products_page.py      #   /products – search and results
│   ├── product_details_page.py
│   ├── cart_page.py
│   └── checkout_page.py      #   last screen; has no "Place Order" action on purpose
├── flows/user_flows.py       # reusable business flows (sign up, log in, add to cart)
├── utils/
│   ├── config.py             # loads settings for the chosen environment
│   ├── data_factory.py       # builds unique users from Faker + test_data JSON
│   ├── api_client.py         # account API: fast test-data setup and cleanup
│   ├── exceptions.py         # PageActionError, DataSetupError, SiteUnavailableError, UnsafeActionError
│   ├── helpers.py            # price parsing, exact-text matching
│   ├── navigation.py         # retries and environment-failure handling
│   ├── steps.py              # logging + Allure step + PageActionError wrapper shared by pages and components
│   └── logger.py
├── test_data/                # products.json, user_profile.json
├── tests/                    # test modules (see coverage below)
├── conftest.py               # fixtures, payment guard, ad blocking, failure evidence
├── pytest.ini                # markers, reports, logging, Playwright options
├── requirements.txt
└── .env.example              # optional overrides; no credentials needed
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

No accounts or passwords are needed: every test creates its own unique user and deletes it afterwards.

## Running the tests

```bash
pytest                                  # all tests, headless Chromium
pytest -m smoke                         # end-to-end happy flow only
pytest -m "negative or edge"            # by marker
pytest -n 2                             # parallel, 2 workers (the recommended default; -n 4 works when the site is not throttling)
pytest --headed --slowmo 300            # watch the browser (useful for recording)
pytest --browser firefox                # other browsers (after `playwright install firefox`)
pytest --env staging                    # another environment from config/settings.yaml
BASE_URL=https://example.test pytest    # override any setting with an environment variable
```

## Reports and evidence

Each suite writes to **its own folder**, so running one never overwrites or deletes the other's output.
The suite is decided from the paths given on the command line: only `amazon/` paths → Amazon, no path or only
other paths → main, both → mixed.

| Output | Main suite (`pytest`) | Amazon.in suite (`pytest amazon/tests …`) | Both in one run |
|---|---|---|---|
| HTML report (single file, screenshots embedded on failure) | `reports/report.html` | `reports/amazon/report.html` | `reports/mixed/report.html` |
| Allure results (`allure serve <folder>`) | `reports/allure-results` | `reports/amazon/allure-results` | `reports/mixed/allure-results` |
| Logs (one file per parallel worker) | `reports/logs/` | `reports/amazon/logs/` | `reports/mixed/logs/` |
| Screenshots, video and traces of failed tests | `reports/screenshots/`, `reports/artifacts/` | `reports/amazon/screenshots/` (masked; video and traces are always off) | `reports/mixed/…` |

Open a trace (main suite) with `playwright show-trace reports/artifacts/<test>/trace.zip`.

**HTML report.** The report is customised so the team can read it without knowing the code, and it describes
only the suite that was run:

- **Title:** main "automationexercise.com – UI Automation Test Report"; Amazon "Amazon.in – UI Automation Test
  Report (opt-in suite)"; a mixed run names both.
- **Environment table:** application under test, base URL, browser, parallel workers and execution date (main also
  shows the environment; Amazon shows how login works). Local paths, the account name and package lists are
  removed from the table and from the logs.
- **Scope summary:** a short paragraph above the results for the suite that ran (what is covered, that no order or
  payment is made; main: site outages are reported as `SiteUnavailableError`).
- **Scenario column:** taken from each test's docstring (with the parametrize case in brackets).
- **Type column:** Smoke, Negative, Edge or Regression, taken from the test's markers.

## Test coverage

| Test | Type | What is asserted |
|---|---|---|
| `test_new_user_can_sign_up_buy_and_reach_checkout` | Happy flow (smoke) | "Logged in as <name>" after sign-up and after re-login; product in search results; product page name; cart price, quantity and line total = price × quantity; checkout delivery address matches the sign-up data; order lists the product; order total is correct; reached the screen before payment |
| `test_sign_up_with_an_existing_email_is_rejected` | Negative | "Email Address already exist!" and no account form |
| `test_login_with_invalid_credentials_is_rejected` (wrong password, unknown email) | Negative | "Your email or password is incorrect!" and user not logged in |
| `test_sign_up_with_invalid_data_is_blocked` (malformed email, empty name) | Negative | The browser's form validation rejects the field (`checkValidity()` false, message shown) and no account form is offered |
| `test_registered_user_can_log_in_and_log_out` | Regression | Logged-in name shown, then cleared after logout |
| `test_search_returns_the_matching_product` (3 terms, data-driven) | Regression | Each term returns the matching product |
| `test_search_for_a_non_existent_product_returns_no_results` | Negative | No products shown |
| `test_cart_total_matches_price_times_quantity` | Regression | Quantity, unit price and line total |
| `test_removing_the_only_item_empties_the_cart` | Regression | Item removed; empty-cart message shown |
| `test_adding_the_same_product_again_increases_quantity_and_total` | Regression | One cart row; quantity 1 + 2 = 3 and line total = price × 3 (the site has no quantity box in the cart) |
| `test_cart_is_kept_after_logout_and_login` | Edge | Same item and quantity after a new session |
| `test_guest_cannot_checkout_without_logging_in` | Negative | Register/Login prompt; stays on the cart |
| `test_back_and_forward_from_checkout_keep_the_order` | Edge | Cart intact after Back; order and total intact after Forward |

### Scenario coverage (brief, Task 3)

| # | Scenario | Covered by |
|---|---|---|
| 1 | User sign-up | Happy flow (`test_new_user_can_sign_up_buy_and_reach_checkout`) |
| 2 | Sign-up with invalid or duplicate data | `test_sign_up_with_invalid_data_is_blocked`, `test_sign_up_with_an_existing_email_is_rejected` |
| 3 | Valid login | `test_registered_user_can_log_in_and_log_out`, happy flow |
| 4 | Invalid login | `test_login_with_invalid_credentials_is_rejected` |
| 5 | Product search | `test_search_returns_the_matching_product` |
| 6 | Search with no results | `test_search_for_a_non_existent_product_returns_no_results` |
| 7 | Select a product | Happy flow |
| 8 | Add to cart | Happy flow, `test_cart_total_matches_price_times_quantity` |
| 9 | Modify quantity | `test_adding_the_same_product_again_increases_quantity_and_total` (the site has no quantity box in the cart) |
| 10 | Remove from cart | `test_removing_the_only_item_empties_the_cart` |
| 11 | Cart persistence | `test_cart_is_kept_after_logout_and_login` |
| 12 | Proceed to checkout | Happy flow |
| 13 | Validate checkout details | Happy flow (delivery address, items, total) |
| 14 | Checkout without required info | `test_guest_cannot_checkout_without_logging_in` (the site requires an account before checkout) |
| 15 | Back / forward navigation | `test_back_and_forward_from_checkout_keep_the_order` |

Minimum requirement met: one complete happy flow plus 9 negative/edge tests (7 negative, 2 edge; 3 required).
The suite has 17 tests in total.

## Continuous integration

`.github/workflows/tests.yml` runs the suite on GitHub Actions (Ubuntu, Python 3.12, headless Chromium):

- **Triggers:** every push to `main`, every pull request, and on demand (*Run workflow*). The on-demand run
  takes an optional pytest marker (for example `smoke`); empty runs the full suite.
- **Execution:** `pytest -n 2` (2 parallel workers, to stay under the demo site's throttling), 30-minute job timeout.
- **Reports:** the whole `reports/` folder (HTML report, Allure results, logs, screenshots, videos, traces)
  is uploaded as the `test-reports` artifact for 14 days, even when tests fail.

## Design decisions

- **Page Object Model + component + flows.** Pages hold locators and single-screen actions;
  the header is a shared component; `flows/` combines pages into business steps, so tests read as
  a short list of actions followed by their own assertions.
- **Stable locators.** `data-qa` attributes and ids are preferred over text or layout-based selectors.
- **No fixed sleeps for synchronisation; the only waits are retry backoff and CAPTCHA polling.** Playwright auto-waits and web-first `expect` assertions handle timing.
- **Script readiness.** The site binds buttons with jQuery, so handler-driven clicks wait for the page load and jQuery first (`ensure_scripts_ready`), reloading once if jQuery failed to load and failing with a clear `PageActionError` if it is still missing.
- **Busy-site handling.** The demo site answers 503 to the Add-to-cart and Remove AJAX calls under parallel load, and the page then silently does nothing. Those clicks wait for the response, retry a 5xx up to 3 times and fail with the HTTP status if it persists (`click_and_expect_response`).
- **Environment failures vs product defects.** Page loads that are safe to repeat (`BasePage.open()`, the search and logout, all GETs) are retried up to 2 more times with a 1 s / 2 s backoff when the site answers 5xx **or does not answer at all** (timeout); each retry is logged at WARNING (`Site returned HTTP 503 on <url> – retry 1/2`). Login creates no data, so it is retried once. Sign-up and create-account are never retried: a 5xx or a missing answer there raises `SiteUnavailableError` ("Site returned HTTP <code> on <method> <url>" or "Site did not respond within <n>s to <method> <url>", followed by "environment issue, not a product defect"). Element-not-found, not-visible and not-enabled problems are not environment issues and still raise `PageActionError`.
- **Independent, parallel-safe tests.** Each test gets a fresh browser context and its own unique user,
  so tests can run in any order and with `-n`.
- **API for setup, UI for what is tested.** Users needed only as a precondition are created and deleted
  through the site's account API; sign-up itself is tested through the UI in the happy flow.
- **Clear failures.** UI actions are wrapped so a timeout names the page and element
  (`PageActionError`; `SiteUnavailableError` for 5xx answers from the site); failures attach a screenshot, video and trace.
- **Safety.** `CheckoutPage` has no "Place Order" method, and `conftest.py` blocks any request to the
  payment pages and fails the test (`UnsafeActionError`) if one is attempted.
- **Third-party noise.** Ad and tracking hosts are blocked; they are not part of the system under test
  and are the main cause of pop-ups and flaky runs on this site.
- **Reruns only for environment failures:** a test that fails with `SiteUnavailableError` (the demo site returned 5xx or did not respond) is rerun once; assertion failures and locator errors are never rerun. The HTML report's Reruns counter shows any rerun.

## Known limitations

- The public demo site throttles under parallel load (HTTP 503/520). Safe page loads are retried and logged; other 5xx responses fail with `SiteUnavailableError` so environment issues are not mistaken for product defects. `-n 4` works when the site is not throttling.
- The site is a shared public demo, so its content (products, prices, messages) can change; test data
  lives in `test_data/` so it can be updated in one place.
- The tests depend on the live catalogue: product names used in `test_data/products.json` ("Blue Top",
  "Men Tshirt", "Sleeveless Dress") must exist, and prices are read from the page rather than hard-coded.
- Environment variables (`BASE_URL`, `API_BASE_URL`, `*_TIMEOUT_MS`) override `--env`; a warning is logged when one is active.
- The site is outside our control; an outage or slow response will fail tests with a clear timeout message.

---

## Amazon.in suite (additional, opt-in)

The repository holds **two suites**. They are kept separate on purpose:

| | Main suite (submission) | Amazon.in suite (additional) |
|---|---|---|
| Folder | `tests/` | `amazon/` |
| Application | automationexercise.com | amazon.in (live production site) |
| Runs with | `pytest` (default) and CI | only when asked: `pytest amazon/tests --headed --video off --tracing off` |
| Sign-up | Full new-user sign-up | Validation only (see below) |
| Login | New user created per test | Saved session from a one-time manual login (OTP typed by a person) |
| Parallel | Yes (`-n 2`) | No – one real account and cart; `-n` is refused with an error |
| CI | Yes | No – needs a personal session; never stored in the repo |

### Why the Amazon suite is limited
- **No new-user sign-up:** Amazon sends an OTP to a real mobile number. Automating it would message real people and
  break Amazon's terms of use, so the suite tests sign-up **validation** only: the create-account form is only ever submitted empty and never filled with data, because a filled form moves on to mobile verification (no OTP is requested).
- **Login uses a saved session:** `python -m amazon.auth_setup` opens a browser; you sign in and type the OTP yourself.
  The session is saved to `.auth/amazon_state.json`, which is **git-ignored** and must never be committed or shared.
  Tests that need a login are **skipped** with instructions if the session is missing or expired.
- **Real account safety:** tests add and remove only their own test product; they never empty the cart.
  If the account already has the test product in its cart, the test is skipped rather than touching it.
  An order guard is installed on every browser context the suite uses and blocks any "Buy Now" / "Place your order"
  request and fails the test; page objects have no such action. The suite stops at the checkout payment-method
  step: nothing is selected there and "Use this payment method" is never clicked.
- **Privacy of evidence:** the pages show your name, delivery address and payment methods, so
  **video and tracing are forced off** for Amazon tests (also enforced in `amazon/conftest.py`, whatever `pytest.ini`
  says; the only exception is the explicit `--amazon-record` opt-in below), failure screenshots **mask** the header identity, delivery address and payment blocks (`amazon/privacy.py`),
  the page "Aria snapshot" is removed from failure text, and report URLs have no query string. Evidence goes only to the
  git-ignored `reports/` folder. Delete `reports/` after a run you plan to share.
- **Fresh sign-in needed for checkout:** Amazon only lets a sign-in younger than about 15 minutes go through to
  checkout. Run `python -m amazon.auth_setup` right before the checkout and happy-flow tests (the end-to-end test,
  `test_amazon_back_and_forward_from_checkout_keep_the_cart`, and `-m smoke`). With an older session they fail with
  `ReauthenticationRequiredError` ("Amazon asks for the password again before checkout"), which is a session issue,
  not a product defect. The other Amazon tests work with an older session.
- **Robot checks:** Amazon may show a CAPTCHA to automated browsers. In a headed run the test waits (90 s) for you to
  solve it; otherwise it fails with `BotCheckError` ("environment issue, not a product defect").

### Run
```bash
python -m amazon.auth_setup                 # once, and again when the session expires
python -m pytest amazon/tests --headed --video off --tracing off      # all Amazon tests (13)
python -m pytest amazon/tests -m smoke --headed --video off --tracing off   # Amazon happy flow only
```
Never use pytest's own `--video`/`--tracing` for the Amazon suite (they are forced off), and do not use `-n`.

**Recording the Amazon happy flow (opt-in).** Videos are off by default because Amazon pages show your name, delivery
address and payment methods, so a recording contains account details. To record on purpose:

```bash
python -m pytest amazon/tests -m smoke --headed --slowmo 300 --amazon-record
```

`--amazon-record` records every selected Amazon test (signed-in and guest) and saves each video as
`reports/amazon/videos/<test_name>.webm` (a test that opens a second browser gets `_2`, …). Tracing stays off and
failure screenshots stay masked, but **the video is not masked**: keep it private, do not commit or share it, and
delete `reports/amazon/videos/` afterwards. `reports/` is git-ignored.

### Amazon scenario coverage

| # | Scenario | Amazon test |
|---|---|---|
| 1 | New user sign-up | Not automated – OTP to a real mobile number (covered in the main suite) |
| 2 | Sign-up with invalid data | `test_amazon_signup_requires_all_fields` (create-account form submitted empty), `test_amazon_signin_rejects_invalid_identifier` (empty / malformed email) |
| 3 | Login with valid credentials | `test_amazon_saved_session_is_signed_in` (session from manual login with OTP) |
| 4 | Login with invalid credentials | `test_amazon_login_with_unknown_email_is_rejected` |
| 5 | Search | `test_amazon_search_returns_relevant_results` |
| 6 | Search with a non-existing product | `test_amazon_search_with_nonsense_term_shows_no_results` |
| 7–8 | Select product, add to cart | `test_amazon_signed_in_user_can_add_to_cart_and_reach_checkout` |
| 9 | Modify cart quantity | `test_amazon_increasing_quantity_updates_the_cart` |
| 10 | Remove from cart | `test_amazon_remove_product_from_cart` |
| 11 | Cart persistence | `test_amazon_cart_persists_in_a_new_session` |
| 12–13 | Proceed to checkout, validate checkout | Amazon happy flow (delivery section, order total on the checkout/payment-method step; nothing is selected) |
| 14 | Checkout without required information | `test_amazon_guest_proceed_to_buy_requires_sign_in` |
| 15 | Back/forward during checkout | `test_amazon_back_and_forward_from_checkout_keep_the_cart` |
