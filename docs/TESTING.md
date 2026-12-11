# Testing

## Run everything

```bash
# Backend (from the repository root, with .venv active)
pip install -e ".[dev,postgres-tests]"
pytest --cov
ruff check .
ruff format --check .
mypy

# Web app
cd frontend
npm run typecheck
npm run lint
npm run format:check
npm test
npx playwright install chromium     # once
npm run e2e
```

## Results

| Suite | Result |
| --- | --- |
| Backend tests (pytest) | 343 passed, 96% line coverage |
| Static checks (Ruff, mypy strict) | clean |
| Web unit and component tests (Vitest) | 39 passed |
| Browser tests (Playwright, Chromium) | 33 passed |
| TypeScript, ESLint, Prettier, production build | clean |

## What is covered

**Backend** (`backend/tests`)

| File | Covers |
| --- | --- |
| `test_users.py` | Registration rules, permissions, passwords, equality |
| `test_donations.py` | Validation, statuses, editing, deletion, expiry |
| `test_requests.py` | Requesting, approval, rejection, completion, quantity arithmetic |
| `test_reports.py` | Dashboards, analytics, exports |
| `test_services.py` | Role checks and transactions |
| `test_storage.py` | JSON, memory and PostgreSQL storage; rollback; concurrent writes |
| `test_security.py` | Hashing, tokens, throttling |
| `test_api.py` | HTTP endpoints, authorisation, cross-site protection, errors |
| `test_consistency.py` | Random sequences of operations never break the quantity rules |
| `test_cli.py` | Command-line tools |
| `test_config.py` | Environment settings and unsafe configurations |
| `test_deployment.py` | Serving the built web app, security headers, administrator settings |

The PostgreSQL tests use an embedded server from the `postgres-tests` extra, or
the database in `TEST_DATABASE_URL`. They are skipped when neither is available.
Point `TEST_DATABASE_URL` only at a disposable database.

**Web** (`frontend/src/**/*.test.ts*`): form validation, formatting, redirect
safety, API client, role guard, status badges, dialogs and administrator actions.

**Browser** (`frontend/e2e`), against the production build and the real backend:

| File | Covers |
| --- | --- |
| `workflow.spec.ts` | Register → list → request → approve → complete → reject → withdraw → change password, including 30 − 10 − 15 = 5 |
| `access.spec.ts` | Sign-in redirects, role restrictions, users, reports, CSV downloads, demo reset |
| `screenshots.spec.ts` | Every screen at 1440, 820 and 390 pixels wide, with no sideways scrolling; mobile menu and dialogs |
| `quality.spec.ts` | Every internal link for each role leads to a working page; expired sessions; the production Content-Security-Policy |

Every browser test also fails on any console error or warning. Screenshots are
written to `frontend/screenshots/`; a selection is kept in `docs/screenshots/`.

## Not covered

Browsers other than Chromium, automated accessibility auditing, load testing, and
a real deployment on Render or Vercel.
