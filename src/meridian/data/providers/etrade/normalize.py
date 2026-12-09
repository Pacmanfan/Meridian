"""Normalization and validation of E*TRADE responses (MER-ACQ-008).

Field names follow E*TRADE's API reference (account, balance, portfolio,
order, transaction and quote pages under https://apisb.etrade.com/docs/api/).
JSON container names are matched without regard to case and a single object is
accepted where a list is documented, because the reference's examples are XML
and its schema tables and examples disagree on capitalization.

Numbers are kept as decimal strings, times as ISO-8601 UTC. Account
identifiers never leave this module in clear: the adapter replaces them with
keyed references.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from meridian.data.provider import ValidationReport

NORMALIZATION_VERSION = 1


def ci_get(obj: object, *names: str, default: object = None) -> object:
    """Look up the first of ``names`` in a dict, ignoring case."""
    if not isinstance(obj, dict):
        return default
    lowered = {k.lower(): v for k, v in obj.items()}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return default


def ci_path(obj: object, *path: str) -> object:
    for name in path:
        obj = ci_get(obj, name)
        if obj is None:
            return None
    return obj


def as_list(value: object) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def number(value: object) -> str | None:
    if value is None or value == "":
        return None
    try:
        return str(Decimal(str(value)))
    except InvalidOperation:
        return None


def epoch_to_iso(value: object) -> str | None:
    """E*TRADE times are epoch seconds (quotes) or epoch milliseconds (orders,
    transactions, balances); values above 10^11 are taken as milliseconds."""
    if value in (None, "", 0, "0"):
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    if seconds > 1e11:
        seconds /= 1000.0
    return datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# -- accounts -----------------------------------------------------------------

def accounts(payload: dict) -> tuple[list[dict], ValidationReport]:
    report = ValidationReport("accounts")
    container = ci_path(payload, "AccountListResponse", "Accounts")
    if container is None:
        report.fatal = True
        report.issues.append("AccountListResponse.Accounts missing")
        return [], report
    records = []
    for raw in as_list(ci_get(container, "Account")):
        key = ci_get(raw, "accountIdKey")
        if not key:
            report.issues.append("account without accountIdKey skipped")
            continue
        account_id = str(ci_get(raw, "accountId", default="") or "")
        records.append({
            "_account_id_key": str(key),        # used for later requests, never stored
            "_account_id": account_id,          # masked by the adapter
            "mode": ci_get(raw, "accountMode"),
            "type": ci_get(raw, "accountType"),
            "description": ci_get(raw, "accountDesc"),
            "name": ci_get(raw, "accountName"),
            "institution_type": ci_get(raw, "institutionType"),
            "status": ci_get(raw, "accountStatus"),
            "closed_date": epoch_to_iso(ci_get(raw, "closedDate")),
        })
        if not ci_get(raw, "accountStatus"):
            report.issues.append("account without accountStatus")
    report.records = len(records)
    return records, report


# -- balance ------------------------------------------------------------------

def balance(payload: dict) -> tuple[dict, ValidationReport]:
    report = ValidationReport("balances")
    body = ci_get(payload, "BalanceResponse")
    if body is None:
        report.fatal = True
        report.issues.append("BalanceResponse missing")
        return {}, report
    computed = ci_get(body, "Computed", "computedBalance") or {}
    realtime = ci_get(computed, "RealTimeValues", "realTimeValues") or {}
    cash = ci_get(body, "Cash", "cash") or {}
    record = {
        "as_of": epoch_to_iso(ci_get(body, "asOfDate")),
        "account_type": ci_get(body, "accountType"),
        "account_mode": ci_get(body, "accountMode"),
        "option_level": ci_get(body, "optionLevel"),
        "quote_mode": ci_get(body, "quoteMode"),
        "day_trader_status": ci_get(body, "dayTraderStatus"),
        "cash_available_for_investment": number(ci_get(computed, "cashAvailableForInvestment")),
        "cash_available_for_withdrawal": number(ci_get(computed, "cashAvailableForWithdrawal")),
        "net_cash": number(ci_get(computed, "netCash")),
        "cash_balance": number(ci_get(computed, "cashBalance")),
        "settled_cash_for_investment": number(ci_get(computed, "settledCashForInvestment")),
        "unsettled_cash_for_investment": number(ci_get(computed, "unSettledCashForInvestment")),
        "cash_buying_power": number(ci_get(computed, "cashBuyingPower")),
        "margin_buying_power": number(ci_get(computed, "marginBuyingPower")),
        "day_trade_cash_buying_power": number(ci_get(computed, "dtCashBuyingPower")),
        "day_trade_margin_buying_power": number(ci_get(computed, "dtMarginBuyingPower")),
        "margin_balance": number(ci_get(computed, "marginBalance")),
        "total_account_value": number(ci_get(realtime, "totalAccountValue")),
        "net_market_value": number(ci_get(realtime, "netMv")),
        "money_market_balance": number(ci_get(cash, "moneyMktBalance")),
    }
    if not computed:
        report.issues.append("Computed balance missing")
    if record["total_account_value"] is None:
        report.issues.append("RealTimeValues.totalAccountValue missing")
    report.records = 1
    return record, report


# -- positions ----------------------------------------------------------------

def portfolio_total_pages(payload: dict) -> int:
    for portfolio in as_list(ci_path(payload, "PortfolioResponse", "AccountPortfolio")):
        total = ci_get(portfolio, "totalPages", "totalNoOfPages")
        try:
            return max(1, int(total))
        except (TypeError, ValueError):
            return 1
    return 1


def positions(pages: list[dict]) -> tuple[list[dict], ValidationReport]:
    report = ValidationReport("positions")
    records = []
    for payload in pages:
        if not payload:
            continue
        body = ci_get(payload, "PortfolioResponse")
        if body is None:
            report.fatal = True
            report.issues.append("PortfolioResponse missing")
            continue
        for portfolio in as_list(ci_get(body, "AccountPortfolio")):
            for raw in as_list(ci_get(portfolio, "Position")):
                product = ci_get(raw, "Product") or {}
                quick = ci_get(raw, "Quick") or {}
                record = {
                    "position_id": str(ci_get(raw, "positionId", default="") or "") or None,
                    "symbol": ci_get(product, "symbol"),
                    "security_type": ci_get(product, "securityType"),
                    "description": ci_get(raw, "symbolDescription"),
                    "position_type": ci_get(raw, "positionType"),
                    "quantity": number(ci_get(raw, "quantity")),
                    "price_paid": number(ci_get(raw, "pricePaid")),
                    "cost_per_share": number(ci_get(raw, "costPerShare")),
                    "total_cost": number(ci_get(raw, "totalCost")),
                    "market_value": number(ci_get(raw, "marketValue")),
                    "total_gain": number(ci_get(raw, "totalGain")),
                    "days_gain": number(ci_get(raw, "daysGain")),
                    "pct_of_portfolio": number(ci_get(raw, "pctOfPortfolio")),
                    "date_acquired": epoch_to_iso(ci_get(raw, "dateAcquired")),
                    "last_trade": number(ci_get(quick, "lastTrade")),
                    "quote_status": ci_get(quick, "quoteStatus") or ci_get(raw, "quotestatus"),
                    "quote_time": epoch_to_iso(ci_get(quick, "lastTradeTime") or ci_get(raw, "dateTimeUTC")),
                }
                if not record["symbol"]:
                    report.issues.append("position without Product.symbol")
                if record["quantity"] is None:
                    report.issues.append(f"position {record['symbol']} without numeric quantity")
                records.append(record)
    report.records = len(records)
    return records, report


# -- orders -------------------------------------------------------------------

def orders(pages: list[dict]) -> tuple[list[dict], ValidationReport]:
    report = ValidationReport("orders")
    records = []
    seen: set[str] = set()
    for payload in pages:
        if not payload:
            continue
        body = ci_get(payload, "OrdersResponse")
        if body is None:
            report.fatal = True
            report.issues.append("OrdersResponse missing")
            continue
        for raw in as_list(ci_get(body, "Order")):
            order_id = str(ci_get(raw, "orderId", default="") or "")
            if order_id in seen:
                report.issues.append("duplicate orderId across pages ignored")
                continue
            seen.add(order_id)
            for detail in as_list(ci_get(raw, "OrderDetail")) or [{}]:
                legs = []
                for instrument in as_list(ci_get(detail, "Instrument")):
                    product = ci_get(instrument, "Product") or {}
                    legs.append({
                        "symbol": ci_get(product, "symbol"),
                        "security_type": ci_get(product, "securityType"),
                        "action": ci_get(instrument, "orderAction"),
                        "quantity_type": ci_get(instrument, "quantityType"),
                        "ordered_quantity": number(ci_get(instrument, "orderedQuantity", "quantity")),
                        "filled_quantity": number(ci_get(instrument, "filledQuantity")),
                        "average_execution_price": number(ci_get(instrument, "averageExecutionPrice")),
                    })
                record = {
                    "order_id": order_id or None,
                    "order_type": ci_get(raw, "orderType"),
                    "status": ci_get(detail, "status"),
                    "placed_time": epoch_to_iso(ci_get(detail, "placedTime")),
                    "executed_time": epoch_to_iso(ci_get(detail, "executedTime")),
                    "order_term": ci_get(detail, "orderTerm"),
                    "price_type": ci_get(detail, "priceType"),
                    "limit_price": number(ci_get(detail, "limitPrice")),
                    "stop_price": number(ci_get(detail, "stopPrice")),
                    "market_session": ci_get(detail, "marketSession"),
                    "order_value": number(ci_get(detail, "orderValue")),
                    "legs": legs,
                }
                if not record["order_id"]:
                    report.issues.append("order without orderId")
                if not record["status"]:
                    report.issues.append(f"order {order_id} without status")
                records.append(record)
    report.records = len(records)
    return records, report


def orders_marker(payload: dict) -> str | None:
    marker = ci_path(payload, "OrdersResponse", "marker")
    return str(marker) if marker not in (None, "") else None


# -- transactions -------------------------------------------------------------

def transactions(pages: list[dict]) -> tuple[list[dict], ValidationReport]:
    report = ValidationReport("transactions")
    records = []
    seen: set[str] = set()
    for payload in pages:
        if not payload:
            continue
        body = ci_get(payload, "TransactionListResponse", "TransactionDetailsResponse")
        if body is None:
            report.fatal = True
            report.issues.append("TransactionListResponse missing")
            continue
        for raw in as_list(ci_get(body, "Transaction")):
            transaction_id = str(ci_get(raw, "transactionId", default="") or "")
            if transaction_id and transaction_id in seen:
                report.issues.append("duplicate transactionId across pages ignored")
                continue
            seen.add(transaction_id)
            brokerage = ci_get(raw, "brokerage") or {}
            product = ci_get(brokerage, "product", "Product") or {}
            record = {
                "transaction_id": transaction_id or None,
                "transaction_date": epoch_to_iso(ci_get(raw, "transactionDate")),
                "post_date": epoch_to_iso(ci_get(raw, "postDate")),
                "amount": number(ci_get(raw, "amount")),
                "transaction_type": ci_get(raw, "transactionType"),
                "description": ci_get(raw, "description"),
                "symbol": ci_get(product, "symbol"),
                "security_type": ci_get(product, "securityType"),
                "quantity": number(ci_get(brokerage, "quantity")),
                "price": number(ci_get(brokerage, "price")),
                "fee": number(ci_get(brokerage, "fee")),
                "settlement_date": epoch_to_iso(ci_get(brokerage, "settlementDate")),
            }
            if not record["transaction_id"]:
                report.issues.append("transaction without transactionId")
            if record["transaction_date"] is None:
                report.issues.append(f"transaction {transaction_id} without a valid transactionDate")
            records.append(record)
    report.records = len(records)
    return records, report


def transactions_marker(payload: dict) -> str | None:
    body = ci_get(payload, "TransactionListResponse", "TransactionDetailsResponse")
    more = ci_get(body, "moreTransactions")
    marker = ci_get(body, "marker")
    if more in (False, "false", "False") or marker in (None, ""):
        return None
    return str(marker)


# -- quotes -------------------------------------------------------------------

def quotes(pages: list[dict]) -> tuple[list[dict], list[str], ValidationReport]:
    report = ValidationReport("quotes")
    records, messages = [], []
    for payload in pages:
        body = ci_get(payload, "QuoteResponse")
        if body is None:
            report.fatal = True
            report.issues.append("QuoteResponse missing")
            continue
        for message in as_list(ci_get(ci_get(body, "Messages"), "Message")):
            messages.append(f"{ci_get(message, 'type')} {ci_get(message, 'code')}: "
                            f"{ci_get(message, 'description')}")
        for raw in as_list(ci_get(body, "QuoteData")):
            product = ci_get(raw, "Product") or {}
            detail = ci_get(raw, "All") or ci_get(raw, "Intraday") or {}
            record = {
                "symbol": ci_get(product, "symbol"),
                "security_type": ci_get(product, "securityType"),
                "quote_time": epoch_to_iso(ci_get(raw, "dateTimeUTC")),
                "quote_status": ci_get(raw, "quoteStatus"),
                "last_trade": number(ci_get(detail, "lastTrade")),
                "bid": number(ci_get(detail, "bid")),
                "ask": number(ci_get(detail, "ask")),
                "high": number(ci_get(detail, "high")),
                "low": number(ci_get(detail, "low")),
                "open": number(ci_get(detail, "open")),
                "previous_close": number(ci_get(detail, "previousClose")),
                "total_volume": number(ci_get(detail, "totalVolume")),
                "company_name": ci_get(detail, "companyName"),
            }
            if record["last_trade"] is not None and Decimal(record["last_trade"]) < 0:
                report.issues.append(f"{record['symbol']}: negative last trade")
            if record["total_volume"] is not None and Decimal(record["total_volume"]) < 0:
                report.issues.append(f"{record['symbol']}: negative volume")
            if record["quote_time"] is None:
                report.issues.append(f"{record['symbol']}: no quote time")
            records.append(record)
    report.records = len(records)
    return records, messages, report
