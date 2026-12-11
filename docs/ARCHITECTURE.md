# Architecture

## Layers

Dependencies point inwards: the domain model knows nothing about HTTP, files or
databases.

```mermaid
flowchart TB
  subgraph Browser
    UI[React + TypeScript]
  end
  subgraph Python
    API[api: routes, schemas, presenters]
    CLI[cli]
    SVC[services: Auth, Donor, Charity, Admin, Insight]
    UOW[UnitOfWork]
    DOM[domain: users, donations, requests, manager, reports]
    SEC[security: PasswordHasher, TokenService, LoginThrottle]
    STO[storage: StorageBackend]
  end
  DB[(JSON file or PostgreSQL)]
  UI -->|/api| API
  API --> SVC
  CLI --> SVC
  SVC --> UOW
  SVC --> SEC
  UOW --> DOM
  UOW --> STO
  STO --> DB
```

| Layer | Responsibility |
| --- | --- |
| `domain` | All business rules. Plain Python objects. |
| `services` | One use-case class per audience. Checks who may do what and opens a transaction. |
| `storage` | Saves and loads records. Three implementations of one abstract class. |
| `security` | Passwords, session tokens, throttling. |
| `api` | Translates HTTP to service calls and objects to JSON. No business rules. |
| `container.py` | Builds and connects the objects (composition root). |
| `frontend/src` | Presentation. Which actions are allowed comes from the API. |

## What happens on a write

Approving a request:

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API route
  participant S as AdminService
  participant U as UnitOfWork
  participant M as DonationManager
  participant T as Storage
  B->>A: POST /api/admin/requests/{id}/approve
  A->>S: approve_request(user_id, id)
  S->>U: write()
  U->>T: open exclusive session, load
  U->>M: rebuild objects, apply expiry
  S->>M: approve_request(admin, id)
  M->>M: FoodRequest.approve() checks rules
  U->>T: save (only if nothing raised)
  S-->>A: result, including requests closed automatically
  A-->>B: JSON
```

If any rule raises an exception, nothing is saved. Because the session is
exclusive (a file lock, or a PostgreSQL advisory lock), two simultaneous approvals
cannot both reserve the last portions.

## Storage

| Backend | Used for | Notes |
| --- | --- | --- |
| `JsonFileStorage` | Local use (default) | Atomic file replacement; one server process |
| `PostgresStorage` | Production | Transactions and an advisory lock; creates its tables |
| `MemoryStorage` | Tests | Nothing is kept |

Hosting on Render or Vercel **requires** PostgreSQL: its filesystem is temporary, and the
application refuses to start with JSON storage there rather than lose data
silently.

## Security

- Passwords: salted PBKDF2-SHA256, 600,000 iterations. Never stored in plain text
  or returned by the API.
- Sessions: signed token (HS256) in an `HttpOnly`, `SameSite=Lax` cookie, `Secure`
  in production. Changing the password invalidates older sessions.
- Cross-site requests: changes require the `X-FoodBridge-Client` header, which
  another site cannot send without a permission the API does not grant.
- Authorisation is checked on the server for every request. Route guards in the
  browser are only for navigation.
- Sign-in is limited to 8 failures per 15 minutes.
- CSV exports neutralise spreadsheet formulas.
- Secrets come from environment variables. Production will not start without a
  signing key of at least 32 characters.

## Front end

- `api/` holds the typed client and one hook per endpoint.
- `auth/` holds the session context and role guard.
- `components/`, `layout/`, `charts/` are reusable pieces; `pages/` has one file
  per screen.
- Client-side validation gives fast feedback; the server validates again and is
  the authority.
- List filters are kept in the address bar, so they survive reload and back.

## Decisions and deviations

- **Web interface instead of a desktop or console-only program.** The OOP domain
  is unchanged by this; the CLI (`python -m foodbridge`) uses the same services.
- **Records rather than an ORM.** `SnapshotMapper` converts objects to plain
  records, so the domain classes stay ordinary Python and the same code works for
  every backend.
- **No app-wide middleware.** Security headers are added by a custom route class,
  which lets the host serve the built frontend directly.
