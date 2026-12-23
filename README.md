# Gullak

**Small steps. Stronger credit.**

A personal credit-health application for Indian consumers, built for the Sure Financials Product Engineer / Full Stack Developer assignment.

Gullak turns a person's own credit statements into a clear set of actions: track outstanding balances, prioritise due payments, compare repayment budgets, reduce revolving credit utilisation and monitor actual bureau-reported scores. It does not create or estimate a credit bureau score.

## Run locally

Requirements: Python 3.12 (recommended; 3.11+), a modern browser, and internet access for the initial installation of dependencies. No API key is required. All normal application functions run locally after installation.

**Windows PowerShell**

From the extracted `gullak` directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn gullak.main:app --host 127.0.0.1 --port 8000
```

**macOS/Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn gullak.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Create your own username and password (at least 12 characters). The database is created automatically at `data/gullak.sqlite3`. It starts empty; no account, score, payment or lender records are preloaded.

To stop the server, press Ctrl+C in the terminal. Restart with the same launch command; your saved data remains in the database. Use your latest statements and credit reports, never account numbers, PAN, OTPs or financial credentials.

## User journey

1. **Overview:** see actual total balances, aggregate revolving credit use, unpaid obligations due through the next 30 days, overdue amounts, reported scores and prioritised guidance.
2. **Credit accounts:** enter card/loan labels, balances, credit limits where applicable, statement dates and remaining dues. Correct existing entries, download calendar events for due dates, record completed repayments with lender-confirmed updated balances, or remove inaccurate records.
3. **Repayment plan:** enter a budget available after essential expenses and a card-utilisation target. Get a transparent per-account allocation, projected utilisation and explicit shortfall or unallocated cash; save budget preferences for next time.
4. **Credit history:** log actual scores and report dates from participating Indian bureaus (CIBIL, Experian, Equifax and CRIF High Mark). Filter by bureau, chart scores over time, review credit reports and use links to authoritative guidance.
5. **Settings:** change the password (revoking other sessions), export the complete workspace as JSON, sign out or permanently delete the workspace.

## Engineering decisions

- **Frontend:** semantic HTML, modular modern JavaScript and responsive CSS; native dialogs, form validation, accessible navigation, Canvas score-history chart and HTML meters. No remote fonts, trackers, CDN dependencies or frontend build step.
- **Backend:** Python with FastAPI and Pydantic. JSON REST endpoints are same-origin; server, not the UI, validates requests and calculates results.
- **Database:** SQLite in WAL mode, transactional writes, indexed owner/date columns, foreign keys, owner-scoped access and an automatically created schema. It is an appropriate single-instance choice for the assignment.
- **Currency:** every amount is stored and processed as integer paise; frontend formats Indian rupees. Explicit conversions avoid floating-point rounding errors in money allocations.
- **Security:** scrypt password hashes with per-user random salts; cryptographically random session and CSRF tokens; only the session-token hash is stored. HttpOnly and SameSite=Strict session cookies, seven-day expiry, origin checks, authentication throttling, parameterised SQL, record version checks, idempotent repayment requests, security headers and no-store private responses. User data is never placed in localStorage.
- **Privacy:** users add only account labels and the amounts needed for the calculations. No external financial service receives their data. Export omits passwords, token hashes and CSRF values.
- **Scope:** the app works without privileged bureau or payment API access. It deliberately does not simulate a bank connection, initiate funds transfers, fabricate lending data or promise any score increase. Calendar reminders are downloadable events; Gullak does not send automated emails or SMS.

## How the repayment engine works

For cards with positive limits, combined revolving utilisation is:

```text
100 × sum(card outstanding balances) / sum(card credit limits)
```

This is a weighted ratio, not the mean of individual card percentages. Loans are excluded from revolving utilisation. A card over its limit can legitimately display above 100%.

Using today's date in Asia/Kolkata, the engine gathers all remaining dues on or before today + 30 days, including already overdue dues (strictly before today):

1. Sort by due date, then record id. Reserve available funds for each outstanding obligation up to its remaining due.
2. If there is a shortfall, no extra payment is allocated; the user sees the exact amount not covered.
3. If funds remain, order cards by individual utilisation after their reserved dues, highest first. Allocate additional funds until each reaches the selected target or the budget is exhausted.
4. Show unallocated cash instead of spending beyond the target. The invariant is **required allocation + extra allocation + unallocated funds = budget**.
5. Compute projected card balances from allocated amounts under the stated assumption that payments reduce card balances without new purchases, fees or credit-limit changes.

The default 30% target is an editable budgeting preference, not a credit-score cutoff, nor a guarantee. The system does not infer loan principal repayments from instalments or estimate the effect on an official score. The planner covers one 30-day horizon and uses the information available in the current snapshot.

## Architecture

```text
Browser (HTML / CSS / JS)
      |  same-origin HTTPS / JSON
      v
FastAPI route handlers
      |-- session / CSRF / ownership checks (security.py)
      |-- typed input validation (models.py)
      |-- budget and utilisation calculations (engine.py)
      v
SQLite (db.py)
      users -> sessions
      users -> accounts -> payment records
      users -> scores
      auth_attempts (throttling)
```

Account updates and payment creation are atomic. A version number prevents stale updates; a client-generated repayment request key prevents duplicate inserts when a request is retried. A previous repayment can be removed without silently altering the latest lender-statement balance. Removing a credit account retains its repayment history; removing a workspace deletes all owned records and sessions.

## API reference

Every protected endpoint uses the `gullak_session` HttpOnly cookie. For authenticated mutations, also send the `X-CSRF-Token` returned by register, login, password change or `GET /api/auth/me`. Money amounts are integer paise, dates ISO 8601 (YYYY-MM-DD), and validation errors use a JSON `detail` message.

| Method | Path | Behaviour |
|---|---|---|
| GET | /api/health | Database health |
| POST | /api/auth/register | Register and start a session |
| POST | /api/auth/login | Authenticate and start a session |
| GET | /api/auth/me | Current user and CSRF token |
| PUT | /api/auth/password | Verify and change password, revoke other sessions |
| POST | /api/auth/logout | Revoke current session |
| GET | /api/dashboard | Snapshot: accounts, scores, payments, metrics, actions, preferences |
| POST | /api/accounts | Create account |
| PUT | /api/accounts/{id} | Replace account snapshot with matching version |
| DELETE | /api/accounts/{id} | Delete owned account |
| POST | /api/accounts/{id}/payments | Record completed repayment and updated account state |
| DELETE | /api/payments/{id} | Remove an incorrect history record |
| POST | /api/plan | Calculate a plan without saving |
| PUT | /api/plan | Save budget and target, calculate plan |
| POST | /api/scores | Record score from a credit report |
| DELETE | /api/scores/{id} | Remove score entry |
| PUT | /api/review | Save or clear last credit-report review date |
| GET | /api/export | Download owned data as JSON |
| DELETE | /api/profile | Verify password, delete workspace and revoke sessions |

The source of the full request contracts is `gullak/models.py`. The app rejects unsupported fields, invalid values, future report/balance dates, mismatched account types, conflicting versions and unauthorised records. Duplicate report-date/bureau pairs are rejected.

## Test and verify

Install test dependencies using the same virtual environment:

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m tests.smoke_http
```

For the frontend JavaScript checks, use Node.js 20+:

```bash
node --check gullak/static/app.js
node tests/test_frontend.mjs
```

For a real Chromium end-to-end run (first install downloads the browser):

```bash
python -m playwright install chromium
python -m tests.browser_e2e
```

The browser test exercises the user journey and saves local screenshots/logs in `test-artifacts/`. It uses a temporary isolated database and test-only values; these are not real financial records. Use `CHROMIUM_PATH` for an explicitly installed compatible Chromium executable. See TEST_REPORT.md for verified results and testing limitations.

## Deployment

The included Dockerfile runs as a non-root user. To test a persistent container locally:

```bash
docker build -t gullak .
docker volume create gullak-data
docker run --rm --name gullak -p 127.0.0.1:8000:8000 -v gullak-data:/app/data gullak
```

For an HTTPS deployment on a single Python web-service instance (for example on Render, or behind an HTTPS reverse proxy):

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn gullak.main:app --host 0.0.0.0 --port $PORT`
- Mount a private, encrypted persistent disk and set `GULLAK_DB` to its writable database path.
- Set `GULLAK_SECURE_COOKIE=1`.
- Set `GULLAK_ORIGIN` to the deployment's actual HTTPS origin (scheme and hostname, without a trailing slash or path).
- Set `GULLAK_HOSTS` to the actual hostname(s), comma-separated without spaces.
- Configure the proxy to terminate TLS, preserve Host, supply the correct client IP through trusted forwarding configuration and never log request bodies. Use `/api/health` as a health check.
- Run a single application instance/worker on the disk; do not use separate ephemeral replicas with SQLite. Set the `PORT` environment value where required by the host.
- Retain private, encrypted backups using SQLite's online backup interface rather than copying a busy DB file. Apply retention and deletion policies to backups. Use a non-privileged service account and access-controlled disk.

The application is deployable source; a public hosting account and actual domain are not configured in this submission. For real consumer financial data, operating controls (TLS, encrypted storage, monitoring, privacy/compliance review, secure password recovery, performance testing and independent security assessment) must be in place. The application does not implement email-based recovery because it deliberately does not collect an email address.

## Financial guidance sources

- [TransUnion CIBIL — credit score and report FAQs](https://www.cibil.com/faq-brochure): repayment behaviour, credit use and report review.
- [TransUnion CIBIL — free score and report](https://www.cibil.com/freecibilscore): access to a bureau-reported score.
- [Reserve Bank of India — Financial Awareness Messages, Credit Scores](https://rbi.org.in/CommonPerson/images/FAME202426022024.pdf#page=11): credit scores, free annual credit reports and correction of errors.

Gullak uses general educational guidance from these sources; it does not reproduce a lender or bureau scoring model, make lending decisions or represent any of these organisations.

## Repository map

```text
gullak/
  README.md                 Run, architecture, API and deployment
  SUBMISSION.md             Assignment explanation and interview walkthrough
  TEST_REPORT.md            Test results and coverage
  requirements.txt          Runtime dependencies
  requirements-dev.txt      Testing dependencies
  Dockerfile                Container deployment
  gullak/
    main.py                 FastAPI routes and middleware
    security.py             Passwords, session, CSRF and throttling
    models.py               Request models and validation
    db.py                   Schema and connection management
    engine.py               Credit-health and budget calculations
    clock.py                Indian date handling
    static/                 Frontend and original favicon
  tests/                    Calculation, API, browser and smoke tests
```
