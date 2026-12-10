# FoodBridge – Food Donation Management System

FoodBridge connects people who have surplus food with charities that can use it.
Donors list food, charities request a quantity, and an administrator approves,
rejects and completes requests. Every quantity and status is tracked.

It is an **Object-Oriented Programming semester project**: all business rules live
in a Python object model, which a web application (React + TypeScript) uses
through a JSON API.

![Landing page](docs/screenshots/desktop-landing.png)

## The problem

Restaurants, banquet halls, bakeries, grocers and households often throw away
good food while kitchens and shelters nearby need it. Informal phone calls and
chat messages cannot say reliably what is available, what has already been
promised, or what has expired.

## Objectives

- Give donors a quick way to list surplus food with a quantity and expiry date.
- Let charities find food and request exactly what they can use.
- Never promise the same food twice, and never hand out expired food.
- Keep an accountable history that an administrator can review and report on.
- Demonstrate object-oriented design in a working, tested application.

## Features

| Everyone | Donor | Charity | Administrator |
| --- | --- | --- | --- |
| Landing page with live impact figures | Dashboard | Dashboard | Dashboard of pending work |
| About and How it works | Create, edit, delete donations | Browse, search and filter food | Approve, reject (with reason), complete requests |
| Register as donor or charity | Withdraw food as expired | Request a quantity | Manage all donations |
| Sign in, profile, password | Incoming requests and history | Track requests and history | View users and their activity |
| | | Pickup contact after approval | Reports, charts, CSV export |

Donation statuses: **Available, Partially Requested, Fully Requested, Completed,
Expired**. Request statuses: **Pending, Approved, Rejected, Completed**.

Example: from 30 meals, approving requests for 10 and 15 leaves exactly 5.

## Technology

| Part | Technology |
| --- | --- |
| Domain model | Python 3.12 (standard library only) |
| API | FastAPI, Pydantic, PyJWT |
| Storage | JSON file (local) or PostgreSQL (production) |
| Web app | React 19, TypeScript, Vite, React Router, TanStack Query |
| Quality | pytest, mypy (strict), Ruff, Vitest, Testing Library, Playwright, ESLint |

## Architecture

```mermaid
flowchart LR
  UI[React web app] -->|JSON over HTTP| API[FastAPI routes]
  CLI[Command line] --> S
  API --> S[Services]
  S --> U[Unit of Work]
  U --> D[Domain model]
  U --> ST[(Storage: JSON / PostgreSQL / memory)]
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Project structure

```
backend/
  foodbridge/
    domain/     users, donations, requests, manager, reports  (the OOP core)
    services/   one service per role, run inside a unit of work
    storage/    interchangeable storage backends
    security/   password hashing, session tokens, sign-in throttling
    api/        HTTP routes and response models
    seed/       fictional demonstration data
    cli.py      command-line tools
  tests/        backend tests
  server.py     Vercel entry point
frontend/
  src/          React application
  e2e/          browser tests
docs/           project documentation
```

## Install and run

Requirements: **Python 3.12+** and **Node.js 20.19+**.

```bash
# 1. Python backend
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS / Linux
pip install -e ".[dev]"

# 2. Web app
cd frontend
npm install
npm run build
cd ..

# 3. Start
python -m foodbridge serve
```

Open **http://127.0.0.1:8000**. No configuration is needed: demonstration data is
loaded on first start. Development mode and other settings are described in
[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md).

## Demo accounts

Available while demo mode is on (the default outside production). All people and
organisations in the demo data are fictional.

| Role | Email | Password |
| --- | --- | --- |
| Donor | `donor@foodbridge.demo` | `Demo@1234` |
| Charity | `charity@foodbridge.demo` | `Demo@1234` |
| Administrator | `admin@foodbridge.demo` | `Admin@1234` |

Administrator accounts cannot be created through public registration. For a real
installation use `python -m foodbridge create-admin`.

## Screenshots

| Donor dashboard | Browse food (charity) |
| --- | --- |
| ![Donor dashboard](docs/screenshots/desktop-donor-dashboard.png) | ![Browse food](docs/screenshots/desktop-charity-browse.png) |

| Administrator dashboard | Reports |
| --- | --- |
| ![Administrator dashboard](docs/screenshots/desktop-admin-dashboard.png) | ![Reports](docs/screenshots/desktop-admin-reports.png) |

| Tablet | Mobile | Mobile menu | Mobile dialog |
| --- | --- | --- | --- |
| ![Tablet](docs/screenshots/tablet-donor-dashboard.png) | ![Mobile](docs/screenshots/mobile-donor-new-donation.png) | ![Menu](docs/screenshots/mobile-menu.png) | ![Dialog](docs/screenshots/mobile-dialog.png) |

## Object-oriented programming

The project demonstrates classes and objects, encapsulation, properties,
inheritance (single, hierarchical, multilevel, multiple), polymorphism,
abstraction, composition, class and static methods, custom exceptions, collections
and more. [docs/OOP_CONCEPTS.md](docs/OOP_CONCEPTS.md) shows where each one is and
why, and [docs/CLASS_DIAGRAM.md](docs/CLASS_DIAGRAM.md) shows how the classes
relate. To see them run:

```bash
python -m foodbridge showcase
```

## Testing

```bash
pytest                      # backend
cd frontend
npm test                    # components and helpers
npm run e2e                 # browser workflows and screenshots
```

See [docs/TESTING.md](docs/TESTING.md).

## Documentation

- [Project overview](docs/PROJECT_OVERVIEW.md)
- [Architecture](docs/ARCHITECTURE.md)
- [OOP concepts](docs/OOP_CONCEPTS.md)
- [Class diagram](docs/CLASS_DIAGRAM.md)
- [Use cases](docs/USE_CASES.md)
- [Setup and deployment](docs/SETUP_GUIDE.md)
- [Testing](docs/TESTING.md)
