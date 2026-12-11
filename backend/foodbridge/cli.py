"""Command-line interface: ``foodbridge <command>`` or ``python -m foodbridge <command>``.

Commands
--------
serve         run the web application (API + built frontend)
seed          load the demonstration data (``--reset`` replaces existing data)
create-admin  create an administrator account (the only way to get one)
stats         print platform statistics, computed by ReportGenerator
check         validate the configuration and connect to the storage
showcase      a guided tour of the OOP concepts used in the domain model
"""

from __future__ import annotations

import argparse
import getpass
import logging
import sys
from collections.abc import Callable, Sequence

from foodbridge import __version__
from foodbridge.config import Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain.enums import DonationStatus, RequestStatus
from foodbridge.domain.exceptions import FoodBridgeError
from foodbridge.domain.reports import ReportGenerator

Command = Callable[[argparse.Namespace], int]


def _container() -> ServiceContainer:
    return ServiceContainer(Settings.from_env())


def _confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        print("Refusing to continue without confirmation (add --yes).", file=sys.stderr)
        return False
    return input(f"{question} [y/N] ").strip().lower() in {"y", "yes"}


# ------------------------------------------------------------------ commands --


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    container = _container()
    container.bootstrap()  # fail fast with a clear message if storage is unreachable
    settings = container.settings
    print(
        f"FoodBridge {__version__} | {settings.environment} | "
        f"storage: {container.storage.describe()}"
    )
    if not (settings.frontend_dist / "index.html").is_file():
        print("Note: frontend/dist not found. Build it with `npm run build` in frontend/,")
        print("      or run the Vite dev server (`npm run dev`) for the user interface.")
    print(f"Open http://{args.host}:{args.port}  (API docs: /api/docs)")
    uvicorn.run(
        "foodbridge.asgi:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )
    return 0


def cmd_seed(args: argparse.Namespace) -> int:
    container = _container()
    container.storage.initialize()
    if args.reset and not _confirm(
        f"Replace ALL data in {container.storage.describe()} with demo data?", args.yes
    ):
        return 1
    summary = container.seeder.seed(reset=args.reset, now=container.clock.now())
    if not summary.seeded:
        print("The store already contains data; nothing was changed. Use --reset to replace it.")
        return 0
    print(
        f"Demo data loaded: {summary.users} accounts, {summary.donations} donations, "
        f"{summary.requests} requests."
    )
    print("\nDemo sign-in accounts:")
    for account in container.seeder.demo_accounts():
        print(f"  {account.role.label:<14} {account.email:<28} {account.password}")
    print("(Every other @foodbridge.demo account uses the donor/charity password.)")
    return 0


def cmd_create_admin(args: argparse.Namespace) -> int:
    container = _container()
    container.bootstrap()
    name = args.name or input("Full name: ").strip()
    email = args.email or input("Email address: ").strip()
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Password (input hidden): ")
        if getpass.getpass("Repeat password: ") != password:
            print("The passwords do not match.", file=sys.stderr)
            return 1
    admin = container.auth.create_administrator(name=name, email=email, password=password)
    print(f"Administrator {admin.name} <{admin.email}> created ({admin.id}).")
    return 0


def cmd_stats(_: argparse.Namespace) -> int:
    container = _container()
    container.bootstrap()
    with container.uow.read() as manager:
        reports = ReportGenerator(manager)
        overview = reports.overview()
        performance = reports.request_performance()
        totals = reports.unit_totals()
        donors = reports.top_donors()

    print(f"FoodBridge statistics ({container.storage.describe()})\n")
    print(f"Accounts:  {overview.total_users}")
    for role, count in overview.users_by_role.items():
        print(f"  {role.label:<22}{count:>5}")
    print(f"\nDonations: {overview.total_donations}")
    for status in DonationStatus:
        print(f"  {status.label:<22}{overview.donations_by_status.get(status, 0):>5}")
    print(f"\nRequests:  {overview.total_requests}")
    for request_status in RequestStatus:
        print(
            f"  {request_status.label:<22}{overview.requests_by_status.get(request_status, 0):>5}"
        )
    if performance.approval_rate is not None:
        print(f"  Approval rate         {performance.approval_rate:>6.0%}")

    print("\nFood by unit             listed  delivered  available")
    for row in totals:
        print(f"  {row.unit.label:<22}{row.listed:>7}{row.delivered:>11}{row.available:>11}")
    if donors:
        print("\nTop donors (completed handovers)")
        for rank, leader in enumerate(donors, start=1):
            print(f"  {rank}. {leader.name} ({leader.city}): {leader.handover_count}")
    return 0


def cmd_check(_: argparse.Namespace) -> int:
    container = _container()
    settings = container.settings
    platform = f" ({settings.platform})" if settings.platform else ""
    print(f"Environment:   {settings.environment}{platform}")
    print(f"Storage:       {container.storage.describe()}")
    print(f"Demo mode:     {'on' if settings.demo_mode else 'off'}")
    print(f"Secure cookie: {'yes' if settings.cookie_secure else 'no (local HTTP)'}")
    print(f"Timezone:      {container.clock.timezone}")
    container.bootstrap()
    with container.uow.read() as manager:
        problems = manager.integrity_problems()
        print(
            f"Data:          {len(manager.all_users)} accounts, {len(manager.all_donations)} "
            f"donations, {len(manager.all_requests)} requests"
        )
        has_admin = manager.has_administrator()
    print(
        f"Administrator: {'present' if has_admin else 'none yet - run `foodbridge create-admin`'}"
    )
    if problems:
        print("Integrity problems:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("Everything looks fine.")
    return 0


def cmd_showcase(_: argparse.Namespace) -> int:
    from foodbridge.showcase import run

    run()
    return 0


# ------------------------------------------------------------------ parsing --


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="foodbridge", description="FoodBridge food donation management system."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    serve = commands.add_parser("serve", help="run the web application")
    serve.add_argument("--host", default="127.0.0.1", help="interface to listen on")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true", help="restart on code changes")
    serve.set_defaults(handler=cmd_serve)

    seed = commands.add_parser("seed", help="load the demonstration data")
    seed.add_argument("--reset", action="store_true", help="replace all existing data")
    seed.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    seed.set_defaults(handler=cmd_seed)

    admin = commands.add_parser("create-admin", help="create an administrator account")
    admin.add_argument("--name")
    admin.add_argument("--email")
    admin.add_argument(
        "--password-stdin",
        action="store_true",
        help="read the password from standard input (for scripts)",
    )
    admin.set_defaults(handler=cmd_create_admin)

    commands.add_parser("stats", help="print platform statistics").set_defaults(handler=cmd_stats)
    commands.add_parser("check", help="validate configuration and storage").set_defaults(
        handler=cmd_check
    )
    commands.add_parser("showcase", help="tour of the OOP concepts").set_defaults(
        handler=cmd_showcase
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # Windows consoles default to a legacy code page; make Unicode output safe.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    handler: Command = args.handler
    try:
        return handler(args)
    except FoodBridgeError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
