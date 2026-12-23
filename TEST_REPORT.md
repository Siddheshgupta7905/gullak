# Gullak verification report

**Verification date:** 22 December 2026 (IST)  
**Execution environment:** Python 3.12.16, Node.js 24.24.0, SQLite via Python's standard library

## Verified checks

| Suite | Result |
|---|---|
| Python unit and API integration tests | 16 passed |
| Randomised calculation checks | 400 scenarios passed budget conservation, due coverage and non-negative projection invariants |
| JavaScript syntax check | Passed |
| Frontend JavaScript behavioural checks | Passed |
| Live HTTP and restart persistence check | Passed |

### Calculation coverage

Empty credit histories; no revolving cards; weighted utilisation; over-limit cards; dates exactly at the due horizon; overdue priority; partial funding; allocating surplus only after obligations are funded; per-account unfunded dues; integer-paise amounts; target and surplus limits; stale balances; and 400 deterministic random scenarios.

### API coverage

Registration, sign-in, sign-out, cookies, CSRF and same-origin checks; request and date validation; cross-user ownership isolation; authentication throttling; password changes and session revocation; card snapshot updates and stale version rejection; idempotent payment recording; repayment removal without changing recorded balance; score/date validation and duplicate rejection; report-review persistence; saved budget calculation; data export; and workspace deletion.

### Frontend and live server coverage

Node verifies the real currency parser/formatter, escaping, request-key generation, empty and populated page render functions, score filtering and event handler registration. A real Uvicorn HTTP process serves the HTML, CSS, script and favicon, performs authentication and account/plan operations, then restarts against the same SQLite file and verifies persistent data, session and exported file content.

The Chromium browser journey is provided in `tests/browser_e2e.py` but could not execute in the verification environment because no local Chromium browser binary was installed and the remote browser could not connect to the local server. A visual browser/mobile review and native interaction test are therefore still required on the target computer. This is not a claim of completed browser E2E validation. Run the documented Playwright command to perform that check before publishing to real users.

The Dockerfile is included; container deployment itself was not exercised in this environment. No public deployment or independent security audit has been conducted. The source starts with an empty database, and tests create only transient isolated records.

## Reproduce

```bash
python -m unittest discover -s tests -v
node --check gullak/static/app.js
node tests/test_frontend.mjs
python -m tests.smoke_http
```

Optional browser run after installing Playwright's Chromium:

```bash
python -m playwright install chromium
python -m tests.browser_e2e
```
