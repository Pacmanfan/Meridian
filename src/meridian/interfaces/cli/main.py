"""The ``meridian`` command line.

Everything here calls :mod:`meridian.data.service`. Output never contains
credentials, tokens or full account numbers; every message passes through the
redactor. Exit status: 0 success, 1 failure, 3 the E*TRADE sign-in is needed.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import webbrowser

from meridian.data.service import AcquisitionService
from meridian.platform.redaction import REDACTOR, install_log_redaction

EXIT_FAILURE = 1
EXIT_SIGN_IN = 3


def _print(data: object, as_json: bool) -> None:
    if as_json:
        text = json.dumps(data, indent=1, default=str)
    elif isinstance(data, dict):
        text = "\n".join(f"{k}: {json.dumps(v, default=str) if isinstance(v, (dict, list)) else v}"
                         for k, v in data.items())
    else:
        text = str(data)
    print(REDACTOR.redact(text))


def _env_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--env", default="sandbox", choices=("sandbox", "production"),
                        help="E*TRADE environment (default: sandbox)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="meridian", description="Meridian data acquisition")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("providers", help="list providers, datasets and limits")
    p = sub.add_parser("status", help="provider health, session and rate-limit state")
    p.add_argument("--provider", default="etrade")
    _env_arg(p)
    p = sub.add_parser("licences", help="licence and permission registry")
    p.add_argument("--provider", default="etrade")
    sub.add_parser("storage", help="disk use against the storage budget and the free-space floor")

    db = sub.add_parser("db", help="Meridian's PostgreSQL database").add_subparsers(
        dest="action", required=True)
    db.add_parser("up", help="start the database server; on first use create passwords, roles, "
                             "database and schema; apply pending migrations")
    db.add_parser("status", help="server state, version, size and schema revision")
    db.add_parser("migrate", help="apply pending schema migrations")
    db.add_parser("stop", help="stop the database server (the data is kept)")

    p = sub.add_parser("jobs", help="list acquisition jobs, or show one")
    p.add_argument("job_id", nargs="?")
    p.add_argument("--limit", type=int, default=20)

    acq = sub.add_parser("acquisition", help="pause or resume acquisition").add_subparsers(
        dest="action", required=True)
    p = acq.add_parser("pause", help="stop new provider requests (all providers unless --provider)")
    p.add_argument("--provider")
    p.add_argument("--reason", default="")
    p = acq.add_parser("resume")
    p.add_argument("--provider")
    acq.add_parser("status")

    et = sub.add_parser("etrade", help="E*TRADE (read-only)").add_subparsers(dest="action", required=True)
    p = et.add_parser("check", help="check the consumer key with E*TRADE (reads no account)")
    _env_arg(p)
    p = et.add_parser("login", help="sign in on E*TRADE's page and enter the verification code")
    _env_arg(p)
    p.add_argument("--no-browser", action="store_true", help="do not open the sign-in page")
    p.add_argument("--print-url", action="store_true",
                   help="print the sign-in URL (it contains the consumer key)")
    p = et.add_parser("verify", help="finish signing in with the verification code")
    _env_arg(p)
    p.add_argument("code")
    p = et.add_parser("session", help="session state: active, idle, expired")
    _env_arg(p)
    p = et.add_parser("renew", help="reactivate an idle session")
    _env_arg(p)
    p = et.add_parser("logout", help="revoke the session")
    _env_arg(p)
    p = et.add_parser("snapshot", help="read every account once (read-only) and archive it encrypted")
    _env_arg(p)
    p.add_argument("--history-days", type=int, default=729,
                   help="order and transaction history to read on the first run (max 729)")
    p = et.add_parser("show", help="show the latest account snapshot (balances and positions)")
    _env_arg(p)
    p = et.add_parser("quote", help="quotes for up to 25 symbols per request (not archived)")
    _env_arg(p)
    p.add_argument("symbols", nargs="+")
    return parser


def _login(service: AcquisitionService, args) -> int:
    url = service.begin_authorization("etrade", args.env)
    opened = False
    if not args.no_browser:
        try:
            opened = webbrowser.open(url)
        except webbrowser.Error:
            opened = False
    if args.print_url:
        print(url)
    elif opened:
        print("Opened E*TRADE's sign-in page in your browser.")
    else:
        print("Could not open a browser. Run again with --print-url to see the sign-in address.")
    print("Sign in, accept, and copy the verification code. It must be entered within 5 minutes.")
    if sys.stdin.isatty():
        code = input("Verification code: ").strip()
        _print(service.complete_authorization("etrade", args.env, code), args.json)
    else:
        print(f"Then run: meridian etrade verify --env {args.env} <code>")
    return 0


def _show(service: AcquisitionService, args) -> int:
    snapshot = service.latest_account_snapshot("etrade", args.env)
    if snapshot is None:
        print(f"No successful {args.env} snapshot yet: run 'meridian etrade snapshot --env {args.env}'.")
        return EXIT_FAILURE
    if args.json:
        _print(snapshot, True)
        return 0
    print(f"Snapshot {snapshot['job_id']} retrieved {snapshot['retrieved_at']} ({snapshot['environment']})")
    for account in snapshot["accounts"]:
        print(f"\n{account.get('description') or account.get('name') or 'Account'} "
              f"{account['account_number_masked']}  {account.get('type')}  {account.get('status')}")
        if account.get("skipped"):
            print(f"  skipped: {account['skipped']}")
            continue
        balance = account.get("balance", {})
        for label, key in (("total value", "total_account_value"), ("cash buying power", "cash_buying_power"),
                           ("margin buying power", "margin_buying_power"),
                           ("cash available to invest", "cash_available_for_investment")):
            if balance.get(key) is not None:
                print(f"  {label}: {balance[key]}")
        for position in account.get("positions", []):
            print(f"  {position.get('symbol')}: {position.get('quantity')} "
                  f"(market value {position.get('market_value')})")
        open_orders = [o for o in account.get("orders", []) if o.get("status") == "OPEN"]
        print(f"  orders: {len(account.get('orders', []))} ({len(open_orders)} open); "
              f"transactions: {len(account.get('transactions', []))}")
    for item in snapshot.get("validation", []):
        print(f"validation {item['dataset']}: {item['status']} ({item['records']} records"
              + (f"; {len(item['issues'])} issues" if item["issues"] else "") + ")")
    return 0


def run(args, service: AcquisitionService) -> int:
    if args.command == "providers":
        _print(service.list_providers(), True)
    elif args.command == "status":
        _print(service.provider_status(args.provider, args.env), args.json)
    elif args.command == "licences":
        _print(service.licence_status(args.provider), True)
    elif args.command == "storage":
        _print(service.storage_usage(), args.json)
    elif args.command == "db":
        result = {"up": service.database_up, "status": service.database_status,
                  "migrate": service.database_migrate, "stop": service.database_stop}[args.action]()
        _print(result, args.json)
        if args.action in ("up", "status") and not result.get("database", {}).get("reachable", True):
            return EXIT_FAILURE
    elif args.command == "jobs":
        _print(service.get_job(args.job_id) if args.job_id else service.list_jobs(args.limit), True)
    elif args.command == "acquisition":
        if args.action == "pause":
            service.pause(args.provider, args.reason)
        elif args.action == "resume":
            service.resume(args.provider)
        _print(service.pause_status(), args.json)
    elif args.command == "etrade":
        if args.action == "check":
            _print(service.validate_credentials("etrade", args.env), args.json)
        elif args.action == "login":
            return _login(service, args)
        elif args.action == "verify":
            _print(service.complete_authorization("etrade", args.env, args.code), args.json)
        elif args.action == "session":
            _print(service.provider_status("etrade", args.env)["session"], args.json)
        elif args.action == "renew":
            _print(service.renew_authorization("etrade", args.env), args.json)
        elif args.action == "logout":
            service.revoke_authorization("etrade", args.env)
            print("Signed out.")
        elif args.action == "snapshot":
            job = service.run_account_snapshot("etrade", args.env, args.history_days)
            _print(job, args.json)
            if job["status"] != "succeeded":
                return EXIT_SIGN_IN if "ReauthorizationRequired" in (job.get("error") or "") else EXIT_FAILURE
        elif args.action == "show":
            return _show(service, args)
        elif args.action == "quote":
            _print(service.get_quotes("etrade", args.env, args.symbols), True)
    return 0


def main(argv: list[str] | None = None, service: AcquisitionService | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    install_log_redaction()
    args = build_parser().parse_args(argv)
    try:
        return run(args, service or AcquisitionService())
    except KeyboardInterrupt:
        return EXIT_FAILURE
    except Exception as exc:  # report, redacted, without a traceback that could hold values
        name = type(exc).__name__
        print(REDACTOR.redact(f"error: {name}: {exc}"), file=sys.stderr)
        return EXIT_SIGN_IN if name == "ReauthorizationRequired" else EXIT_FAILURE


if __name__ == "__main__":
    raise SystemExit(main())
