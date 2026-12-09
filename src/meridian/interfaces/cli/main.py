"""The ``meridian`` command line.

Everything here calls :mod:`meridian.data.service`. Output never contains
credentials, tokens or full account numbers; every message passes through the
redactor. Exit status: 0 success, 1 failure, 3 the E*TRADE sign-in is needed.
"""

from __future__ import annotations

import argparse
import getpass
import json
import logging
import sys
import webbrowser
from datetime import date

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


def _cot_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--report", default="legacy", choices=("legacy", "disaggregated", "tff", "cit"))
    parser.add_argument("--variant", default="futures_only", choices=("futures_only", "combined"))


def _job_exit(job: dict) -> int:
    return 0 if job["status"] == "succeeded" else EXIT_FAILURE


def _show_series(result: dict | None, as_json: bool) -> int:
    if result is None:
        print("No such series stored; run `meridian bls pull` first.")
        return EXIT_FAILURE
    if as_json:
        _print(result, True)
        return 0
    print(f"{result['source_series_id']}  {result.get('title') or ''}  [{result.get('units') or ''}]")
    for row in result["observations"]:
        value = row["value"] if row["value"] is not None else row["value_marker"]
        revised = f"  ({row['versions']} versions)" if row["versions"] > 1 else ""
        print(f"  {row['period_code']:<10} {value!s:>12}   seen {row['observed_at']:%Y-%m-%d}{revised}")
    return 0


def _show_cot(rows: list[dict], as_json: bool) -> int:
    if not rows:
        print("Nothing stored for that market; see `meridian cftc markets`.")
        return EXIT_FAILURE
    if as_json:
        _print(rows, True)
        return 0
    print(rows[0]["market_and_exchange_names"])
    header = "".join(f"{c['category'] + ' long':>25}{c['category'] + ' short':>25}" for c in rows[0]["headline"])
    print(f"  {'as of':<11}{'open interest':>15}{header}   released (est.)")
    for r in rows:
        cells = "".join(f"{_n(c['long']):>25}{_n(c['short']):>25}" for c in r["headline"])
        print(f"  {r['report_date']!s:<11}{_n(r['open_interest']):>15}{cells}   {r['available_at']:%Y-%m-%d %H:%M}Z")
    return 0


def _n(value) -> str:
    return "-" if value is None else f"{int(value):,}" if float(value).is_integer() else str(value)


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

    cf = sub.add_parser("cftc", help="CFTC Commitments of Traders (public)").add_subparsers(
        dest="action", required=True)
    p = cf.add_parser("pull", help="fetch reports and store what is new (default: since the latest stored "
                                   "report, else the last --weeks)")
    _cot_args(p)
    p.add_argument("--since", type=date.fromisoformat, help="first report date, YYYY-MM-DD")
    p.add_argument("--weeks", type=int, default=52)
    p = cf.add_parser("markets", help="stored contract markets, optionally filtered by name")
    _cot_args(p)
    p.add_argument("--search")
    p = cf.add_parser("show", help="recent reports of one contract market")
    _cot_args(p)
    p.add_argument("code", help="CFTC contract market code, e.g. 088691 (gold)")
    p.add_argument("--limit", type=int, default=12)

    bl = sub.add_parser("bls", help="Bureau of Labor Statistics (public)").add_subparsers(
        dest="action", required=True)
    p = bl.add_parser("pull", help="fetch series (default: Meridian's starter set) and store what is new")
    p.add_argument("--series", nargs="+")
    p.add_argument("--start-year", type=int)
    p.add_argument("--end-year", type=int)
    p = bl.add_parser("show", help="stored observations of one series")
    p.add_argument("series")
    p.add_argument("--limit", type=int, default=24)

    of = sub.add_parser("openfigi", help="OpenFIGI ticker to FIGI mapping (public)").add_subparsers(
        dest="action", required=True)
    p = of.add_parser("map", help="look up tickers and store the answers")
    p.add_argument("tickers", nargs="+")
    p.add_argument("--exchange", default="US", help="OpenFIGI exchange code (default US: composite)")
    p = of.add_parser("show", help="the latest stored answer for a ticker")
    p.add_argument("ticker")
    p.add_argument("--exchange", default="US")

    se = sub.add_parser("sec", help="SEC EDGAR filings and XBRL facts (public; needs your declared "
                                     "User-Agent)").add_subparsers(dest="action", required=True)
    p = se.add_parser("pull", help="fetch filers by ticker or CIK: filings and XBRL facts")
    p.add_argument("identifiers", nargs="+")
    p.add_argument("--no-facts", action="store_true", help="filings only")
    p.add_argument("--all-pages", action="store_true", default=None,
                   help="also fetch the older filing-history pages (done automatically on a filer's first pull)")
    p = se.add_parser("filings", help="stored filings of a filer")
    p.add_argument("identifier")
    p.add_argument("--form", help="e.g. 10-K, 10-Q, 8-K")
    p.add_argument("--limit", type=int, default=20)
    p = se.add_parser("facts", help="one XBRL concept per period: value known as of a time, first reported value")
    p.add_argument("identifier")
    p.add_argument("tag", help="e.g. Revenues, NetIncomeLoss, Assets")
    p.add_argument("--taxonomy", default="us-gaap")
    p.add_argument("--unit", default="USD")
    p.add_argument("--as-of", help="ISO time; only what was public then (default: everything stored)")
    p.add_argument("--limit", type=int, default=12)

    keys = sub.add_parser("keys", help="data-provider keys in the desktop keyring").add_subparsers(
        dest="action", required=True)
    keys.add_parser("list", help="which provider keys are stored (never their values)")
    p = keys.add_parser("set", help="store a provider key; it is read from a hidden prompt or standard input, "
                                    "never from the command line")
    p.add_argument("provider")
    p.add_argument("item", nargs="?", default="api_key")

    terms = sub.add_parser("terms", help="provider terms that bind by use").add_subparsers(
        dest="action", required=True)
    terms.add_parser("show", help="which providers' terms bind by use, and whether you accepted them")
    p = terms.add_parser("accept", help="record that YOU accept a provider's terms (read them first)")
    p.add_argument("provider")

    data = sub.add_parser("data", help="what the database holds").add_subparsers(dest="action", required=True)
    data.add_parser("summary", help="row counts and date ranges of the stored public data")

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
    elif args.command == "cftc":
        if args.action == "pull":
            job = service.cot_pull(args.report, args.variant, args.since, args.weeks)
            _print(job, True)
            return _job_exit(job)
        if args.action == "markets":
            _print(service.cot_markets(args.report, args.variant, args.search), True)
        elif args.action == "show":
            return _show_cot(service.cot_history(args.code, args.report, args.variant, args.limit), args.json)
    elif args.command == "bls":
        if args.action == "pull":
            job = service.bls_pull(args.series, args.start_year, args.end_year)
            _print(job, True)
            return _job_exit(job)
        return _show_series(service.bls_series(args.series, args.limit), args.json)
    elif args.command == "openfigi":
        if args.action == "map":
            job = service.figi_map(args.tickers, args.exchange)
            _print(job, True)
            return _job_exit(job)
        rows = service.figi_show(args.ticker, args.exchange)
        if not rows:
            print("No answer stored for that ticker; run `meridian openfigi map` first.")
            return EXIT_FAILURE
        _print(rows, True)
    elif args.command == "sec":
        if args.action == "pull":
            job = service.sec_pull(args.identifiers, not args.no_facts, args.all_pages)
            _print(job, True)
            return _job_exit(job)
        if args.action == "filings":
            company, rows = service.sec_filings(args.identifier, args.form, args.limit)
        else:
            company, rows = service.sec_facts(args.identifier, args.tag, args.taxonomy, args.unit, args.as_of,
                                              args.limit)
        if company is None:
            print("Nothing stored for that filer; run `meridian sec pull` first.")
            return EXIT_FAILURE
        if args.json:
            _print({"company": company, "rows": rows}, True)
            return 0
        print(f"{company['name']}  CIK {company['cik']}  {' '.join(company['tickers'])}")
        if args.action == "filings":
            for r in rows:
                accepted = f"{r['accepted_at']:%Y-%m-%d %H:%M}Z" if r["accepted_at"] else "-"
                print(f"  {r['filing_date']!s:<11}{r['form']:<10}{r['accession_number']:<22}accepted {accepted:<18}"
                      f"{r['report_date'] or ''}")
        else:
            print(f"  {'period':<23}{'value':>20}{'first reported':>20}{'filings':>8}  available from")
            for r in rows:
                period = f"{r['period_start'] or ''}..{r['period_end']}"
                basis = "" if r["available_basis"] == "published" else " (est.)"
                print(f"  {period:<23}{_n(r['value']):>20}{_n(r['first_reported']):>20}{r['reports']:>8}  "
                      f"{r['available_at']:%Y-%m-%d %H:%M}Z {r['form']}{basis}")
        return 0 if rows else EXIT_FAILURE
    elif args.command == "keys":
        if args.action == "list":
            _print(service.key_status(), args.json)
        else:
            item = "user_agent" if args.provider == "sec" and args.item == "api_key" else args.item
            if item == "user_agent":
                print("SEC asks automated clients to declare a name and a contact e-mail, for example "
                      "\"Sample Company Name AdminContact@example.com\". It is sent to the SEC with every request.")
            value = getpass.getpass(f"{args.provider} {item} (input hidden): ")
            args.item = item
            _print(service.set_key(args.provider, args.item, value), args.json)
    elif args.command == "terms":
        if args.action == "show":
            _print(service.terms_status(), True)
        else:
            _print(service.accept_terms(args.provider), True)
    elif args.command == "data":
        _print(service.data_summary(), args.json)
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
