# Setup and deployment guide

## Requirements

- Python 3.12 or newer
- Node.js 20.19 or newer (with npm)
- Git

## Local installation

```bash
git clone https://github.com/muhammadmilhan97/FoodBridge-Food-Donation-Management-System.git
cd FoodBridge-Food-Donation-Management-System

python -m venv .venv
.venv\Scripts\activate            # Windows PowerShell or cmd
source .venv/bin/activate         # macOS / Linux
pip install -e ".[dev]"

cd frontend
npm install
npm run build
cd ..

python -m foodbridge serve
```

Open http://127.0.0.1:8000. The API reference is at `/api/docs`.

On first start, demonstration data is saved to `backend/data/` (ignored by Git),
together with a generated development signing key.

## Development mode

Run these in two terminals; the web app reloads as you edit.

```bash
python -m foodbridge serve --reload     # API on port 8000
cd frontend && npm run dev              # web app on http://127.0.0.1:5173
```

## Command line

| Command | Does |
| --- | --- |
| `python -m foodbridge serve [--host H] [--port P] [--reload]` | Run the application |
| `python -m foodbridge seed [--reset] [--yes]` | Load demonstration data (`--reset` replaces everything) |
| `python -m foodbridge create-admin [--name N] [--email E] [--password-stdin]` | Create an administrator |
| `python -m foodbridge stats` | Print platform statistics |
| `python -m foodbridge check` | Check configuration and stored data |
| `python -m foodbridge showcase` | Tour of the OOP concepts |

## The first administrator

Public registration only creates donors and charities. Create an administrator in
one of two ways:

1. **Command line** (you are asked for the password):
   `python -m foodbridge create-admin --name "Your Name" --email you@example.com`
2. **Environment variables** (for hosting): set `FOODBRIDGE_ADMIN_EMAIL` and
   `FOODBRIDGE_ADMIN_PASSWORD`. The account is created at start-up if no
   administrator exists. Remove the password variable afterwards.

## Configuration

Copy `.env.example` to `.env`. Every setting is optional locally.

| Variable | Default | Meaning |
| --- | --- | --- |
| `FOODBRIDGE_ENV` | `development` (`production` on Vercel) | `development`, `production` or `test` |
| `FOODBRIDGE_DEMO_MODE` | on, except in production | Demo data, demo sign-in buttons and reset |
| `FOODBRIDGE_STORAGE` | `postgres` if a database URL is set, else `json` | `json`, `postgres` or `memory` |
| `FOODBRIDGE_DATA_FILE` | `backend/data/foodbridge.json` | JSON storage location |
| `DATABASE_URL` or `POSTGRES_URL` | – | PostgreSQL connection string |
| `FOODBRIDGE_SECRET_KEY` | generated locally | Session signing key, **required in production**, 32+ characters |
| `FOODBRIDGE_SESSION_HOURS` | `8` | Session lifetime |
| `FOODBRIDGE_COOKIE_SECURE` | on in production | Send the session cookie only over HTTPS |
| `FOODBRIDGE_PASSWORD_ITERATIONS` | `600000` | Password hashing cost |
| `FOODBRIDGE_ADMIN_EMAIL`, `_PASSWORD`, `_NAME` | – | First administrator |
| `FOODBRIDGE_TIMEZONE` | the computer's | IANA name, e.g. `Asia/Karachi`; decides when food expires |
| `FOODBRIDGE_FRONTEND_DIST` | `frontend/dist` | Built web app |

Generate a signing key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Deploying to Vercel

Nothing has been deployed. These are the steps for when you decide to.

**What is already configured**

- `pyproject.toml` → `[tool.vercel] entrypoint = "backend.server:app"`, and the
  Python dependencies.
- `.python-version` → Python 3.12.
- `vercel.json` → builds the web app, sets security headers, keeps tests and
  sources out of the function.

**Steps**

1. Push the code to a GitHub repository your Vercel account can access.
2. In Vercel choose *Add New → Project* and import the repository. Leave the root
   directory as the repository root. Do not deploy yet.
3. Create a PostgreSQL database (Vercel *Storage* → Neon, or any provider). Check
   the provider's current free-tier terms before choosing.
4. In *Project → Settings → Environment Variables* set:
   - `DATABASE_URL` – use the **pooled** connection string
   - `FOODBRIDGE_SECRET_KEY` – a new random value
   - `FOODBRIDGE_TIMEZONE` – e.g. `Asia/Karachi` (servers run on UTC)
   - `FOODBRIDGE_ADMIN_EMAIL`, `FOODBRIDGE_ADMIN_PASSWORD`, `FOODBRIDGE_ADMIN_NAME`
   - `FOODBRIDGE_DEMO_MODE=true` **only** for a classroom demonstration: it
     publishes the demo administrator password on the sign-in page
5. Deploy a **preview** first and check:
   - the build log shows the web app being built;
   - `/api/health` answers;
   - the pages load, and reloading `/how-it-works` works;
   - you can sign in and complete one request.
6. Promote to production. Then remove `FOODBRIDGE_ADMIN_PASSWORD`.

The configuration has been checked against Vercel's documentation but not run on
Vercel, so treat the preview in step 5 as the real test. The application refuses
to start there without PostgreSQL, because Vercel's filesystem does not keep
files.

## Other hosts

Any host that runs Python can serve the application: install the project, build
the web app, set the variables above and run
`uvicorn foodbridge.asgi:app --app-dir backend`. Put HTTPS in front of it.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| Pages show "Not Found" | Build the web app: `cd frontend && npm run build` |
| `FOODBRIDGE_SECRET_KEY must be set` | Set it (production) |
| Port 8000 in use | `python -m foodbridge serve --port 8010` |
| `foodbridge` module not found | Activate `.venv` and run `pip install -e .` |
