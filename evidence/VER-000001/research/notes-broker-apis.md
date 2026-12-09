# Brokerage trading APIs for an individual US retail investor (US-listed equities), state as of 2026-12-08

Reading notes for the report writer:

- Every page was accessed on 2026-12-08 unless another date is given. Where a page carries its own "updated" stamp, or where the only readable copy was an archive snapshot, that date is shown next to the claim.
- "UNVERIFIED" means the claim was not confirmed on a primary source that could be read directly. It is not a guess that the claim is false.
- Three official sites refused automated reading: `developer.schwab.com`, `developer.etrade.com` and `investor.gov` (HTTP 403). Schwab facts therefore come mainly from the documentation of the maintained `schwab-py` library and are labelled as such. E*TRADE facts come from its public API reference host `apisb.etrade.com`, which was readable.
- Tradier moved its documentation to a JavaScript-only portal (`docs.tradier.com`) in 2026. It was read through Internet Archive snapshots (dates given per claim); order-endpoint details come from 2025 snapshots of the previous documentation site.
- Scope: individual US resident, personal account, US-listed equities. Options, futures and crypto are mentioned only in one-line availability notes.
- This is a factual comparison. It does not recommend a broker or that any account be opened.

## Key Question 1: What does each candidate broker API actually offer (accounts, architecture, authentication, orders, idempotency, events, paper trading, account data, limits, fees, market data, reliability)?

### Takeaway

Seven brokers have a real, documented, currently available trading API that an individual US resident can use on a personal account: Interactive Brokers, Alpaca, Tradier, Charles Schwab, tastytrade, Public and E*TRADE (Webull also qualifies and TradeStation appears to; both are covered only briefly). They differ most in three places that a unified adapter cannot hide: how a session stays alive without a human (static keys at Alpaca, Tradier, tastytrade and Public; a weekly manual login at Schwab; a daily one at E*TRADE and the IBKR Client Portal Gateway; a locally running, weekly re-authenticated gateway for the IBKR TWS API), whether order submission is safely retryable (only Public documents a server-side deduplicating client order id), and whether a paper environment exists with the same API shape (yes at IBKR, Alpaca, Tradier, tastytrade and Webull; none found for Schwab or Public; canned responses only at E*TRADE).

### Cited Findings

#### Candidate set and exclusions

- IBKR documents three API families: a REST and WebSocket "Web API", the socket-based "TWS API" that connects through Trader Workstation or IB Gateway, and FIX. FIX is aimed at "Professional Traders, Organizations, or Institutions" — [IBKR API home](https://www.interactivebrokers.com/docs/llms.txt)
- Public states that its "Individual API is for your own personal, non-commercial use" and that the API is free to use — [Public API landing page](https://public.com/api)
- Webull documents a Trading API "designated for natural persons" with HTTP, MQTT (market data) and gRPC (order events), a sandbox, and official SDKs for Python, Java, Go and TypeScript — [Webull Trading API application](https://developer.webull.com/apis/docs/authentication/IndividualApplicationAPI); [Webull OpenAPI overview](https://developer.webull.com/apis/docs/about-open-api); [Webull FAQ](https://developer.webull.com/apis/docs/faq)
- TradeStation publishes per-resource rate limits (for example 320 requests per 5 minutes for accounts, order details, balances and positions; up to 40 concurrent order streams) — [TradeStation rate limiting](https://api.tradestation.com/docs/fundamentals/rate-limiting/rate-limiting-overview)
- TradeStation's developer site says individual brokerage clients can get Trading API access for personal use (read as a search extract; eligibility conditions UNVERIFIED) — [TradeStation developer site](https://developer.tradestation.com/)
- Robinhood's documented self-serve API covers crypto only. Its equity automation is an "agentic trading" programme launched in beta on 2026-05-27; whether that amounts to a general documented REST API for individuals was not confirmed (UNVERIFIED), so Robinhood is excluded — [Robinhood crypto API](https://robinhood.com/us/en/support/articles/crypto-api/); [Robinhood newsroom, 2026-05-27](https://robinhood.com/us/en/newsroom/robinhood-is-now-open-to-agents/)

#### Interactive Brokers (IBKR)

Account and access

- Both the TWS API and the Web API require "a funded and opened IBKR Pro account". IBKR Lite is therefore not usable for API trading — [TWS API requirements](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/requirements); [Web API access for individuals](https://www.interactivebrokers.com/docs/web-api/trading/getting-started/trading-access-for-individuals)
- IBKR's pricing page advertises "no added spreads, ticket charges, platform fees, or account minimums" — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- No separate approval step for API or algorithmic trading is described for individuals; the listed requirements are the account type, funding, and a current TWS or IB Gateway release — [TWS API requirements](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/requirements)
- Two-factor authentication is required for all users. IB Key, phone apps, SMS and the DSC+ card are supported with the API; printed code cards are not — [Supported 2FA](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/supported-two-factor-authentication-2-fa)

Architecture: TWS API (through Trader Workstation or IB Gateway)

- The TWS API is a TCP socket message protocol to a locally running, logged-in TWS or IB Gateway process. IBKR ships client code in Python, Java, C++, C# and Visual Basic — [TWS API introduction](https://www.interactivebrokers.com/docs/tws-api/doc/introduction)
- The API contains no logic beyond message integrity. Validation happens in TWS and on IBKR servers, and "if a certain feature or operation is not available in the TWS, it will not be available on the API side either" — [TWS API limitations](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/tws-api-limitations)
- Up to 32 API clients can connect to one TWS or IB Gateway instance, distinguished by client ID — [TWS API architecture](https://www.interactivebrokers.com/docs/tws-api/doc/architecture)
- Current TWS API releases: Stable 10.50.02 (released 2026-09-09) and Latest 10.53.01 (released 2026-11-25). The download page shows them as "1050.02" and "1053.01" and recommends TWS or IB Gateway 10.50.02 or higher — [TWS API download page](https://download2.interactivebrokers.com/installers/tws-api/index.html)
- Minimum supported language versions: Python 3.11, Java 21, C++14 — [TWS API requirements](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/requirements)
- TWS API 10.49 and later is released under the GNU GPL (changelog entry dated 2026-08-03) — [TWS API changelog 2026-08-03](https://www.interactivebrokers.com/docs/tws-api/changelog/2026/8/3)
- IBKR states the TWS API is "only available through the interactivebrokers.github.io MSI or ZIP file" and that pip, NuGet or other repositories are "not hosted, endorsed, supported, or connected to Interactive Brokers" — [TWS API download notes](https://www.interactivebrokers.com/docs/tws-api/doc/download-the-tws-api)
- The `ibapi` package on PyPI is at 9.81.1.post1, uploaded 2020-12-06, which is consistent with IBKR not publishing there — [ibapi on PyPI](https://pypi.org/project/ibapi/)
- Community library `ib_async` (successor to `ib_insync`): version 3.1.0 on PyPI, uploaded 2026-12-07, Python 3.11+. Its README says IBKR "will require TWS / IB Gateway 10.51 or later for API connections" in December 2026 and that 3.x uses IBKR's protobuf wire protocol. That requirement is the library's statement and was not found on an IBKR page (UNVERIFIED against IBKR) — [ib_async README](https://github.com/ib-api-reloaded/ib_async); [ib_async on PyPI](https://pypi.org/project/ib_async/)
- The older `ib-insync` is at 0.9.86, last uploaded 2023-07-02 — [ib-insync on PyPI](https://pypi.org/project/ib-insync/)

Session behaviour: TWS API

- IBKR recommends API users set "Never lock Trader Workstation" and "Auto restart" under Lock and Exit, so the application restarts daily without a new login — [Daily and weekly reauthentication](https://www.interactivebrokers.com/docs/tws-api/doc/tws-settings/daily-weekly-reauthentication)
- A manual login is still needed weekly: "The weekly authentication cycle starts on every Monday", and a failed soft-token message means "you need to manually login again to complete the weekly reauthentication task" — [Daily and weekly reauthentication](https://www.interactivebrokers.com/docs/tws-api/doc/tws-settings/daily-weekly-reauthentication)
- One username can be logged in to only one trading application at a time. A second username can be created for simultaneous use, and market data subscriptions are billed separately per live username — [Logging into multiple applications](https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/logging-into-multiple-applications)
- If the username in TWS or IB Gateway is also used to log in to Client Portal during the session, the application "will not be able to automatically reconnect to the server after the next disconnection (such as the server reset)" — [Logging into multiple applications](https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/logging-into-multiple-applications)
- A lost socket surfaces differently by language (error 507 in Java, -1 in C#); `connectionClosed` is the hook for reconnection logic — [Broken API socket connection](https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/broken-api-socket-connection)
- The community tool IBC, long used to automate TWS and Gateway login and restarts, "has been retired, as of 1 September 2026", with its repository archived. Its last release is 3.24.2 (2026-08-21) — [IBC README](https://github.com/IbcAlpha/IBC)

Architecture and session behaviour: Web API (Client Portal)

- For "retail and individual clients", Web API authentication is "managed using the Client Portal Gateway, a small java program used to route local web requests" — [Web API getting started](https://www.interactivebrokers.com/docs/web-api/getting-started)
- OAuth 1.0a and OAuth 2.0 are listed for advisor, broker, proprietary trading group, fund and third-party developer account types. Individual accounts appear only under the Client Portal Gateway — [Web API authentication introduction](https://www.interactivebrokers.com/docs/web-api/authentication/introduction)
- Gateway limits: the user "must log in through the browser on the same machine", all API calls must come from that machine, and remote-desktop use is not supported — [Client Portal Gateway limitations](https://www.interactivebrokers.com/docs/web-api/authentication/cpgw/limitations-of-the-client-portal-gateway)
- "Interactive Brokers does not support an automated authentication process for Client Portal Gateway", and clients must re-authenticate daily — [Client Portal Gateway FAQ](https://www.interactivebrokers.com/docs/web-api/authentication/cpgw/client-portal-gateway-faq)
- A session "can remain authenticated for up to 24 hours, resetting at midnight" in the connected region. It times out after about 6 minutes without requests; `/tickle` should be called roughly every minute — [Web API authentication FAQ](https://www.interactivebrokers.com/docs/web-api/authentication/faq)
- Sessions are two-tiered: a read-only session, then a "brokerage session" needed for all `/iserver` endpoints (orders and market data). A username can hold only one brokerage session across all IBKR platforms — [Trading sessions in the Web API](https://www.interactivebrokers.com/docs/web-api/authentication/trading)
- After `POST /iserver/auth/ssodh/init` the client should wait 2 seconds and then confirm a non-empty `GET /iserver/accounts` response before using the session — [Trading sessions in the Web API](https://www.interactivebrokers.com/docs/web-api/authentication/trading)
- Maintenance: brokerage functionality is "briefly unavailable each evening at approximately 0100 local time by region" (01:00 US/Eastern for North America), and the Web API itself is maintained on Saturday evenings — [Scheduled server maintenance](https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/scheduled-server-maintenance); the older v1 page instead gives a reset at 00:00 US/Eastern — [Regular server maintenance (v1)](https://www.interactivebrokers.com/docs/web-api/v1/regular-server-maintenance)
- Community tools for the Web API: IBeam (keeps the Client Portal Gateway logged in headlessly by injecting stored credentials; v0.6.0, 2026-11-08; its README calls this "not so secure" and "not built, maintained, or endorsed by the Interactive Brokers") and the `ibind` Python client (0.2.3, 2026-11-08) — [IBeam README](https://github.com/Voyz/ibeam); [ibind on PyPI](https://pypi.org/project/ibind/)

Orders

- Web API order types documented for the REST interface: limit, market, stop, stop-limit, trailing stop, trailing stop-limit, limit-if-touched, market-if-touched, limit-on-close, limit-on-open, market-on-close, market-on-open, relative, plus IB and third-party algos (Adaptive, TWAP, VWAP and others) — [Web API documentation index](https://www.interactivebrokers.com/docs/web-api/llms.txt)
- Web API `tif` values in the order schema: DAY, IOC, GTC, OPG, PAX. Other fields include `outsideRTH`, `allOrNone`, `auxPrice`, `trailingAmt`, `trailingType`, `cashQty` (dollar-amount orders) and `isSingleGroup` (one-cancels-all group) — [Submit new order reference](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order)
- Brackets in the Web API are submitted as an array in one request; a child sets `parentId` equal to the parent's `cOID` — [Submit new order reference](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order)
- Session change effective 2026-12-06: NYSE and NASDAQ extend trading "to a 23 hours schedule from 21:00 - 20:00 (T+1) US/Eastern". IBKR adds an `EARLY` venue for 20:00 to 21:00 with new TIF values `ERL` and `EPD`. The former `OVERNIGHT` venue and its `OVT` and `OND` values stop working after 2026-12-06 02:00 ET — [Web API new order example](https://www.interactivebrokers.com/docs/web-api/trading/orders/new-order-example)
- In the TWS API the same change means `Order.includeEarly` and `Contract.exchange = "EARLY"` replace the overnight fields from API 10.53.01; orders using the overnight fields on 10.53.01 or later are rejected — [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order)
- Modification, TWS API: call `placeOrder` again with the same `orderId` and changed fields. IBKR advises changing only price, size and (DAY to IOC) time in force, and cancelling and re-creating for anything else — [TWS API modifying orders](https://www.interactivebrokers.com/docs/tws-api/doc/orders/modify-order)
- Modification, Web API: `POST /iserver/account/{accountId}/order/{orderId}` with the complete original ticket and only the changed values different — [Web API modifying orders](https://www.interactivebrokers.com/docs/web-api/trading/orders/modifying-orders)
- For commission purposes, "modified orders will be treated as the cancellation and replacement of an existing order with a new order" — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- Cancellation is a request, not a result: a successful Web API `DELETE` "indicates our request to cancel ... was received, but not that the order ticket itself has been canceled" — [Web API canceling orders](https://www.interactivebrokers.com/docs/web-api/trading/orders/canceling-orders)
- TWS API orders are bound to the submitting client ID. Only that client can modify or cancel them individually; `reqGlobalCancel` cancels everything — [TWS API cancel order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/cancel-order); [TWS API open orders](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/open-orders)
- Short selling: `orderStatus.whyHeld` returns `locate` while IBKR is locating shares for a short sale. The TWS API also supports pre-borrowing shares (security type `SBL`, exchange `PREBORROW`) — [TWS API order status](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/order-status); [TWS API pre-borrow](https://www.interactivebrokers.com/docs/tws-api/doc/orders/short-borrow)
- Fractional shares are supported; fractional trades carry the same commission rates with a USD 0.01 minimum — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- TWS precautionary settings can block or hold API orders until acknowledged in the application. They can be relaxed in Global Configuration presets — [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order)
- Web API equivalent: a submission may return an "order reply message" that must be confirmed with `POST /iserver/reply/{id}` before the order works. These prompts can be suppressed per session — [Order reply messages](https://www.interactivebrokers.com/docs/web-api/trading/orders/order-reply-messages)

Idempotency and order identifiers

- TWS API: the order ID is "a client-managed identifier" that "must be strictly increasing". `nextValidId` supplies the next usable value on connection — [TWS API OrderId](https://www.interactivebrokers.com/docs/tws-api/doc/quick-start/order-id)
- `placeOrder(id, ...)` "places or modifies an order". A new order with an ID less than or equal to a previous one raises an error — [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order)
- The API order ID "may not be unique to an account". `permId` is the identifier TWS assigns that identifies an order uniquely, and `orderRef` is "a user-customizable string" kept with the order for its lifetime — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details); [TWS API modifying orders](https://www.interactivebrokers.com/docs/tws-api/doc/orders/modify-order)
- Recovery after an uncertain submission, TWS API: `reqOpenOrders` or `reqAllOpenOrders` for working orders, `reqCompletedOrders` for the day's filled, rejected and cancelled orders, `reqExecutions` for fills — [TWS API open orders](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/open-orders); [TWS API completed orders](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/completed-orders)
- Web API: optional `cOID`, a "client-configurable order identifier. The value must be unique for a 24 hour span" and at most 64 characters. It is echoed back as `order_ref` on orders and trades — [Submit new order reference](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order); [Web API trades endpoint](https://www.interactivebrokers.com/docs/web-api/v1/endpoints/order-monitoring/trades)
- The Web API assigns the working `order_id` and returns it in the submission response — [Web API new order example](https://www.interactivebrokers.com/docs/web-api/trading/orders/new-order-example)
- "Developers should not attempt to place another order until the previous order has been fully acknowledged, that is, when no further warnings are received deferring the client to the reply endpoint" — [Web API place order (v1)](https://www.interactivebrokers.com/docs/web-api/v1/endpoints/orders/place-order)

Order and account events

- TWS API pushes `openOrder` and `orderStatus` for every change. "Often there are duplicate orderStatus messages" — [TWS API order status](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/order-status)
- TWS statuses: Inactive, PendingSubmit, PreSubmitted, Submitted, Filled, PendingCancel, PreCancelled, Cancelled, WarnState. Cancelled "could occur unexpectedly when the destination has rejected your order" — [TWS API order status](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/order-status)
- Each partial fill arrives as a separate `execDetails` with its own `ExecId`, followed by a commission report. A corrected execution arrives as a new `execDetails` whose `ExecId` differs only after the final period — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details); [Commission and fees report](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/commission-and-fees-report)
- Rejections arrive through `error` (for example 201 for size, 202 with a cancelled status for price checks) and warnings through `openOrder` — [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order)
- By default a client sees only its own orders and trades. A configured Master Client ID, or client ID 0, also sees orders from TWS and other clients — [Master Client ID](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/master-client-id)
- `reqExecutions` returns executions since midnight by default, and "the IB Gateway is limited to only executions from the current trading day" — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details)
- Web API WebSocket topics: `sor` (live order updates, carrying status, filled and remaining quantity and `order_ref`) and `str` (executions, with history for a chosen number of days) — [WebSocket order updates](https://www.interactivebrokers.com/docs/web-api/ws/order-updates); [WebSocket trades](https://www.interactivebrokers.com/docs/web-api/ws/trades)
- A filtered REST call to `/iserver/account/orders` can stop order details arriving on the `sor` topic until a follow-up call with `force=true` — [Web API live orders](https://www.interactivebrokers.com/docs/web-api/v1/endpoints/order-monitoring/live-orders)

Paper trading

- A paper account is available only after the live account is approved and funded. It starts with USD 1,000,000 of paper equity and uses the same permissions and market data as the live account — [About paper trading accounts](https://www.ibkrguides.com/clientportal/aboutpapertradingaccounts.htm)
- Documented simulator differences: "fills are simulated from the top of the book; no deep book access"; stops and complex order types "are always simulated"; no VWAP, auction, RFQ or pegged-to-market orders; the remainder of a partially filled exchange-directed market order is rejected — [About paper trading accounts](https://www.ibkrguides.com/clientportal/aboutpapertradingaccounts.htm)
- IBKR warns that paper "order execution behavior is not indicative of real world trading conditions" and should be used "exclusively for understanding how tools function" — [Web API order limitations](https://www.interactivebrokers.com/docs/web-api/order-types/limitations)
- Same API shape in both environments. The Web API distinguishes them by a separate paper username and password, with no live/paper switch — [Using a paper account](https://www.interactivebrokers.com/docs/web-api/authentication/paper)
- A paper session will not receive market data if it shares data from a live user who is logged in to Client Portal — [Logging into multiple applications](https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/logging-into-multiple-applications)

Positions, balances and history

- TWS API has documented requests for positions, account updates, account summary and profit and loss — [TWS API positions](https://www.interactivebrokers.com/docs/tws-api/doc/accounts/positions); [TWS API account updates](https://www.interactivebrokers.com/docs/tws-api/doc/accounts/updates)
- Web API `/iserver/account/trades` returns trades "for current day and six previous days", including commission per trade — [Web API trades endpoint](https://www.interactivebrokers.com/docs/web-api/v1/endpoints/order-monitoring/trades)
- Statements and raw activity (the route to dividends, fees and corporate-action adjustments) are served by Flex Queries, which the Flex Web Service can automate — [IBKR API home](https://www.interactivebrokers.com/docs/llms.txt)

Rate limits and pacing

- TWS API: requests per second are limited to market data lines divided by 2, so 50 per second with the default 100 lines. Beyond that TWS either paces requests or, if set to reject, returns error 100 and disconnects after three violations — [TWS API pacing limitations](https://www.interactivebrokers.com/docs/tws-api/doc/pacing-limitations)
- Historical data pacing: no identical request within 15 seconds, fewer than six requests for the same contract in 2 seconds, and at most 60 requests in any 10 minutes — [TWS API market data limitations](https://www.interactivebrokers.com/docs/tws-api/doc/md/market-data-limitations)
- Web API: 10 requests per second per username, with stricter per-endpoint limits (for example `/iserver/orders` and `/iserver/trades` at 1 request per 5 seconds, `/pa/transactions` at 1 per 15 minutes). Excess returns HTTP 429 and the IP may sit in a penalty box for 10 minutes — [Web API pacing limitations](https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/pacing-limitations); the v1 page says 15 minutes — [Web API pacing limitations (v1)](https://www.interactivebrokers.com/docs/web-api/v1/pacing-limitations)
- IBKR also applies a firm-wide "Order Efficiency Ratio" that can affect systems that "submit thousands of orders without regular execution" — [Web API order limitations](https://www.interactivebrokers.com/docs/web-api/order-types/limitations)

Commissions and fees (US stocks and ETFs)

- IBKR Pro Fixed: USD 0.005 per share, USD 1.00 minimum per order, maximum 1% of trade value — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- IBKR Pro Tiered: USD 0.0035 per share up to 300,000 shares a month (lower tiers above that), USD 0.35 minimum, maximum 1% of trade value, plus exchange, clearing and regulatory fees — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- "Directed API orders cannot use the Tiered fee structure. SmartRouted API orders can use either" — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- Third-party fees listed: SEC transaction fee USD 0.0000206 times sale value; FINRA trading activity fee USD 0.00 during a "fee holiday" from 2026-10-01 to 2026-12-31; FINRA CAT fee USD 0.000003 per share; NSCC and DTC clearing USD 0.00020 per share — [IBKR stock commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)
- The Web API is "available to all IBKR clients free of cost" — [Web API introduction](https://www.interactivebrokers.com/docs/web-api/introduction)

Market data

- "Unless requesting Delayed Watchlist Data, a paid data subscription is required to receive market data through the API" — [TWS API market data limitations](https://www.interactivebrokers.com/docs/tws-api/doc/md/market-data-limitations)
- API market data requirements: an IBKR Pro account, USD 500 of equity beyond subscription costs, and "Market Data API access" enabled in Client Portal — [Market data requirements](https://www.interactivebrokers.com/docs/market-data/requirements)
- IBKR clients get "free real-time streaming market data on all US-listed stocks and ETFs from Cboe One and IEX. (Non-consolidated)", which "does not show the NBBO" — [IBKR market data pricing](https://www.interactivebrokers.com/en/pricing/market-data-pricing.php)
- Consolidated top-of-book data needs the Network A, B and C subscriptions, or the "US Securities Snapshot and Futures Value Bundle" (USD 10.00 a month, waived at USD 30.00 of monthly commissions, plus USD 0.01 per snapshot) together with the "US Equity and Options Add-On Streaming Bundle" (USD 4.50 non-professional, USD 125.00 professional) — [IBKR market data pricing](https://www.interactivebrokers.com/en/pricing/market-data-pricing.php)
- A non-professional subscriber is "any individual not registered with financial regulatory bodies, not acting as an investment advisor, and not employed by financial institutions performing registration-exempt functions" — [IBKR market data pricing](https://www.interactivebrokers.com/en/pricing/market-data-pricing.php)
- Every user has at least 100 simultaneous market data lines, shared between TWS and all API clients — [Market data lines](https://www.interactivebrokers.com/docs/market-data/market-data-lines)

Reliability and pitfalls

- User report: IBeam's README tells users to "prepare for breaks in connectivity to IBKR servers" — [IBeam README](https://github.com/Voyz/ibeam)
- User reports (forums and vendor blogs, seen only as search summaries): gateways disconnecting when a remote-desktop session ends, old Gateway versions failing at the daily restart, and the weekly two-factor login described as following a Sunday reset (IBKR's own page says the cycle starts Monday) — [NinjaTrader forum thread](https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1110880-how-to-auto-manage-ib-gateway-daily-restart-without-causing-nt8-to-stop-working?p=1181599); [MultiCharts forum, 2026-05-26](https://www.multicharts.com/discussion/viewtopic.php?p=152460)

#### Alpaca

Account and access

- Alpaca Securities supports individual taxable brokerage accounts and "at this time, we do not support retirement accounts". "All accounts are opened as margin accounts", and USD 2,000 or more of equity gives access to margin and short selling — [Alpaca trading account](https://docs.alpaca.markets/us/docs/account-plans) (updated 2026-11-24)
- A paper-only account needs just an email address and is open to "anyone globally" — [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading) (updated 2026-07-07)
- Markets: "Alpaca only supports trading of listed U.S. stocks and select cryptocurrencies" on this page; options exist in the order schema — [Alpaca trading account](https://docs.alpaca.markets/us/docs/account-plans); [Create an order](https://docs.alpaca.markets/us/reference/postorder)

Architecture, SDKs and authentication

- REST Trading API on `api.alpaca.markets` (live) and `paper-api.alpaca.markets` (paper), market data on `data.alpaca.markets`, and WebSocket streams — [Alpaca authentication](https://docs.alpaca.markets/us/docs/authentication) (updated 2026-11-24)
- Authentication for the Trading API uses a key ID and secret sent as `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY` headers or HTTP Basic. "The Client Credentials authentication flow is not yet available for Trading API" — [Alpaca authentication](https://docs.alpaca.markets/us/docs/authentication)
- Live and paper have separate credentials: "you cannot use your live account's credentials for paper trading, or vice versa" — [Alpaca authentication](https://docs.alpaca.markets/us/docs/authentication)
- Official SDKs: Python (`alpaca-py`), .NET, Node, Go and Java, plus published OpenAPI specifications — [Alpaca SDKs and tools](https://docs.alpaca.markets/us/docs/sdks-and-tools)
- `alpaca-py` is at 0.45.0, released 2026-11-05, Python 3.10+ — [alpaca-py on PyPI](https://pypi.org/project/alpaca-py/)

Orders

- Equity order types: market, limit, stop, stop_limit, trailing_stop. Order classes: simple, bracket, oco, oto — [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- Time in force for equities: day, gtc, opg, cls, ioc, fok. The order guide's table marks some of these with an asterisk and says "please contact the sales team for any TIF marked with a **" — [Create an order](https://docs.alpaca.markets/us/reference/postorder); [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca) (updated 2026-11-24)
- Opening and closing auction orders are expressed through `opg` and `cls`, with cut-offs (opg rejected between 9:28 am and 7:00 pm ET; cls rejected between 3:50 pm and 7:00 pm ET) — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- GTC orders are cancelled automatically 90 days after creation; `expires_at` shows the date — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- Extended hours: set `extended_hours: true`; only limit orders with day or gtc are accepted. Sessions are overnight 8:00 pm to 4:00 am ET, pre-market 4:00 to 9:30 am, after-hours 4:00 to 8:00 pm. Bracket orders do not support extended hours — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- Fractional and notional orders: market, limit, stop and stop-limit with `time_in_force` day only; from USD 1; `qty` to 9 decimals. Notional orders cannot be replaced — [Fractional trading](https://docs.alpaca.markets/us/docs/fractional-trading); [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- Trailing stops are single orders only, do not trigger outside regular hours, and cannot be a bracket leg — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- Price increments: two decimals at USD 1.00 and above, four below; excess precision is rejected — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca)
- Short selling: easy-to-borrow names carry "$0 locate and borrow fees"; hard-to-borrow names need an approved locate in round lots of 100, which is single-use and non-refundable, plus a daily borrow fee — [Margin and short selling](https://docs.alpaca.markets/us/docs/margin-and-short-selling)
- Replace is `PATCH /v2/orders/{id}` and creates a new order linked by `replaces` and `replaced_by`. "A success return code from a replaced order does NOT guarantee the existing open order has been replaced"; if the original fills first, the replacement is rejected and the outcome arrives on the stream — [Replace order](https://docs.alpaca.markets/us/reference/patchorderbyorderid-1)
- Pre-trade rejections return HTTP 403, including a wash-trade check that rejects an order that could cross the account's own open order on the other side — [User protection](https://docs.alpaca.markets/us/docs/user-protection); [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- The 2026-12-06 move of exchanges to overnight trading needs "no new fields, TIF values, or breaking parameter changes" at Alpaca — [NMS exchanges 23/5 overnight](https://docs.alpaca.markets/us/docs/nms-exchanges-235-overnight-dec-6-2026)

Idempotency and order identifiers

- `client_order_id`: "A unique identifier for the order. Automatically generated if not sent. (<= 128 characters)" — [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- An order can be fetched by it: `GET /v2/orders:by_client_order_id` — [Get order by client order ID](https://docs.alpaca.markets/us/reference/getorderbyclientorderid)
- Alpaca has a general `Idempotency-Key` header for `POST` and `PATCH` "endpoints that list it in the API reference", recognised "for at least 7 days", with HTTP 422 if the key is reused with a different body — [Alpaca idempotency](https://docs.alpaca.markets/us/docs/idempotency) (updated 2026-12-04)
- The Create an Order reference, as read on 2026-12-08, contains no mention of that header, and does not say what happens when a `client_order_id` is reused — [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- User report, seen only as a search summary: a forum thread titled "Getting 422 when trying to supply client_order_id" describes an order with a numeric `client_order_id` failing with HTTP 422 while the same order without the field succeeded; the cause was not shown. That a duplicate ID is rejected, and with which status, is UNVERIFIED — [Alpaca forum thread](https://forum.alpaca.markets/t/getting-422-when-trying-to-supply-client-order-id/12223)

Order and account events

- One WebSocket stream, `trade_updates`, at `wss://api.alpaca.markets/stream` (live) or `wss://paper-api.alpaca.markets/stream` (paper) — [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)
- Events: new, fill, partial_fill, canceled, expired, done_for_day, replaced, and less commonly accepted, rejected, pending_new, stopped, pending_cancel, pending_replace, calculated, suspended, order_replace_rejected, order_cancel_rejected — [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)
- Fill events carry price, quantity, timestamp and resulting `position_qty`, plus the full order object — [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)
- The streaming page documents no replay or sequencing for missed events — [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)
- Dividends, fees, deposits and similar entries are read from the account activities API (types include FILL, DIV, FEE, CSD, CSW, INT, JNL, ACATS), not pushed on the stream described above — [Account activities](https://docs.alpaca.markets/us/docs/account-activities)

Paper trading

- "The API spec is the same between the paper trading and live accounts"; only the key and host change. The default balance is USD 100,000 — [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading)
- Fill simulation: orders are matched against the NBBO; quantity "is not checked against the NBBO quantities", so an order larger than real liquidity fills; eligible orders get "partial fills for a random size 10% of the time" — [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading)
- Not simulated: market impact, information leakage, latency slippage, queue position, price improvement, regulatory fees and dividends — [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading)
- Locates are unavailable in paper trading — [Alpaca idempotency](https://docs.alpaca.markets/us/docs/idempotency)

Rate limits

- The Trading API is "throttled, currently 200 requests per minute, per account", returning HTTP 429. The article is dated December 2022 and no current Trading API rate-limit page was found in the documentation index, so the figure is the latest published one rather than a confirmed 2026 value — [Alpaca support article](https://alpaca.markets/support/usage-limit-api-calls)
- Market data history calls: 200 per minute on the free plan, 10,000 per minute on the paid plan — [About Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api)

Fees

- "Alpaca Securities does not charge commissions, except" for index options, use of the Elite Smart Router, "and order flow determined to be non-retail in nature" (fee schedule titled 2026-11-17) — [Alpaca brokerage fee schedule](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf)
- Pass-through equity fees: SEC fee USD 0.0000206 times sale value; FINRA trading activity fee USD 0 per share; CAT fee USD 0.000003 per share. Each fee type is summed per day and rounded up to the next cent — [Alpaca brokerage fee schedule](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf)
- Margin interest 6.50% a year by default, charged only on overnight debit balances — [Alpaca brokerage fee schedule](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf); [Margin and short selling](https://docs.alpaca.markets/us/docs/margin-and-short-selling)

Market data

- The free Basic plan gives real-time data from the IEX exchange only (single venue), 30 WebSocket symbols, and history excluding the latest 15 minutes. "Algo Trader Plus" at USD 99 a month gives "All US Stock Exchanges", fed by the CTA and UTP tapes — [About Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api)
- The trading-account page separately says a brokerage account holder will "receive real-time consolidated market data", which conflicts with the plan table above — [Alpaca trading account](https://docs.alpaca.markets/us/docs/account-plans); contradicted by [About Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api)

Reliability and pitfalls

- 2026-05-21: "a subset of overnight fractional limit orders received duplicate executions", for orders placed between 8:00 pm ET on May 20 and about 8:58 am ET on May 21; buying power was also affected — [Alpaca incident report](https://status.alpaca.markets/incidents/wy443l1k5rrz)
- 2026-05-22: a partial Trading API outage of about five minutes at 10:06 pm ET — [Alpaca incident report](https://status.alpaca.markets/incidents/1y00m5mxhv2v)
- Other 2026 incidents listed on the status site include orders left pending or not delivered to venues (March 12) and a brief order-processing disruption (September 30); these two were seen only as search summaries of the status site — [Alpaca status page](https://status.alpaca.markets/)

#### Tradier

Account and access

- API use requires a Tradier Brokerage account (or partner or advisor status) — [Tradier endpoints, archived 2025-08-11](https://web.archive.org/web/20250811075131/https://documentation.tradier.com/brokerage-api/overview/endpoints)
- Account minimum USD 0 for Tradier Brokerage. Individual cash, margin and IRA accounts are mentioned — [Tradier pricing](https://tradier.com/individuals/pricing); [Tradier streaming, archived 2026-10-04](https://web.archive.org/web/20261004214212/https://docs.tradier.com/docs/streaming-data)
- "We don't charge Tradier Brokerage account holders for API access", and API access is listed as included in all three plans — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq); [Tradier pricing](https://tradier.com/individuals/pricing)
- Unless the user is a Tradier Partner, the APIs "are entitled for personal use only" — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)

Architecture and authentication

- REST over HTTPS (JSON or XML) at `api.tradier.com/v1`, sandbox at `sandbox.tradier.com/v1`, plus HTTP and WebSocket streaming — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order); [Tradier streaming, archived 2026-10-04](https://web.archive.org/web/20261004214212/https://docs.tradier.com/docs/streaming-data)
- An individual developer does not need OAuth: "all API calls can be made with your API Token (or Sandbox Token) found in your API Settings" — [Tradier authentication, archived 2026-10-04](https://web.archive.org/web/20261004214257/https://docs.tradier.com/docs/authentication)
- For individuals "your tokens never expire". The 24-hour expiry applies to partner OAuth tokens, and refresh tokens are for approved partners only — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)
- No official Python SDK was found. Community packages are old: `uvatradier` 0.4.7 (2024-10-15) and `tradier-python` 0.1.3 (2021-11-07) — [uvatradier on PyPI](https://pypi.org/project/uvatradier/); [tradier-python on PyPI](https://pypi.org/project/tradier-python/)

Orders

- Equity order parameters: `side` one of buy, buy_to_cover, sell, sell_short; `type` one of market, limit, stop, stop_limit; `duration` one of day, gtc, pre, post — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order)
- Extended hours are reached by sending the `pre` or `post` duration — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)
- Separate endpoints exist for one-triggers-other and one-triggers-one-cancels-other orders — [Tradier OTO order, archived 2025-09-09](https://web.archive.org/web/20250909160141/https://documentation.tradier.com/brokerage-api/trading/place-oto-order); [Tradier OTOCO order, archived 2025-09-09](https://web.archive.org/web/20250909152707/https://documentation.tradier.com/brokerage-api/trading/place-otoco-order)
- Modify is `PUT /v1/accounts/{account_id}/orders/{order_id}` and its documented parameters are only type, duration, price and stop. Quantity is not among them — [Tradier modify order, archived 2025-09-11](https://web.archive.org/web/20250911191328/https://documentation.tradier.com/brokerage-api/trading/change-order)
- The documented equity type list has no trailing stop, market-on-close or limit-on-close, and `quantity` is described as "the number of shares ordered" with no fractional option — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order)

Idempotency and order identifiers

- The only client-supplied field is `tag`, an optional order tag of at most 255 characters whose "valid characters are letters, numbers and -". It is not described as unique or as a duplicate check — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order)
- The tag is returned on order events ("Order tag if available"), so it can be used to find an order after an uncertain submission — [Tradier account streaming response, archived 2025-09-09](https://web.archive.org/web/20250909153749/https://documentation.tradier.com/brokerage-api/reference/response/account-streaming)
Order and account events

- Account events stream over WebSocket at `wss://ws.tradier.com/v1/accounts/events`. The only supported event type is `order`. The API was labelled Beta, "only available to Tradier Brokerage account holders" — [Tradier account WebSocket, archived 2025-08-11](https://web.archive.org/web/20250811071406/https://documentation.tradier.com/brokerage-api/streaming/wss-account-websocket)
- A streaming session ID must be created first and used within 5 minutes; "it is not permitted to open more than one session at a time" (one market stream and one account stream) — [Tradier create account session, archived 2025-08-11](https://web.archive.org/web/20250811083209/https://documentation.tradier.com/brokerage-api/streaming/create-account-session); [Tradier streaming, archived 2026-10-04](https://web.archive.org/web/20261004214212/https://docs.tradier.com/docs/streaming-data)
- Order event fields: id, parent_id, account, status (open, partially_filled, filled, expired, canceled, pending, rejected, calculated, accepted_for_bidding, error, held), avg_fill_price, executed_quantity, last_fill_quantity, remaining_quantity, tag — [Tradier account streaming response, archived 2025-09-09](https://web.archive.org/web/20250909153749/https://documentation.tradier.com/brokerage-api/reference/response/account-streaming)- An account stream covers live or sandbox accounts, not both together — [Tradier streaming, archived 2026-10-04](https://web.archive.org/web/20261004214212/https://docs.tradier.com/docs/streaming-data)

Paper trading (sandbox)

- Every brokerage account holder can create a paper account and call the same endpoints with the `sandbox.tradier.com/v1` prefix and a separate sandbox token — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)
- Sandbox market data is delayed 15 minutes, and "we do not offer a delayed streaming endpoint for paper trading" — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)
- Account history is "only available for live accounts (sandbox history not available)" — [Tradier account history, archived 2026-08-10](https://web.archive.org/web/20260810173945/https://docs.tradier.com/reference/brokerage-api-accounts-get-account-history)

Positions, balances and history

- Account history entry types: trade, option, ach, wire, dividend, fee, tax, journal, check, transfer, adjustment — [Tradier account history, archived 2026-08-10](https://web.archive.org/web/20260810173945/https://docs.tradier.com/reference/brokerage-api-accounts-get-account-history)

Rate limits

- Per access token, per minute: standard endpoints (accounts, orders read, watchlists) 120 in production and 60 in sandbox; market data 120 and 60; trading 60 in both. Responses carry `X-Ratelimit-Allowed`, `-Used`, `-Available` and `-Expiry` headers — [Tradier rate limiting, archived 2026-06-18](https://web.archive.org/web/20260618142000/https://docs.tradier.com/docs/rate-limiting)
- Tradier says it will "most likely not" raise limits for an application — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)

Fees

- Stocks per trade: USD 0.35 on the free Lite plan, USD 0.00 on Pro (USD 10 a month) and Pro Plus (USD 35 a month) — [Tradier pricing](https://tradier.com/individuals/pricing)
- Inactivity fee USD 50 a year for fewer than two trades a year; margin interest 9.75%; SEC fee USD 0.00002060 per dollar sold; trading activity fee USD 0.00 from 2026-10-01 to 2026-12-31; "Trade Reporting & Processing" fee USD 0.000054 per equivalent share — [Tradier pricing](https://tradier.com/individuals/pricing)

Market data

- "We offer Level 1 data only", for US equities and options — [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq)

Reliability and pitfalls

- User reports (Wealth-Lab forum threads, seen only as search summaries): a Tradier order that filled at the broker while the client's status stayed "placed", a status stuck on cancel-pending, and a streaming connection failing with HTTP 502 in February 2025 — [Wealth-Lab discussion 11967](https://wealth-lab.com/Discussion/Tradier-fill-not-syncing-with-Order-Manager-11967); [Wealth-Lab discussion 11366](https://wealth-lab.com/Discussion/11366)
- Third-party report: paper fills are simulated against the 15-minute delayed data — [PickMyTrade help page](https://pickmytrade.io/help/brokers/tradier-paper-quote-delay/)

#### Charles Schwab (Trader API, Individual)

Most facts here come from the documentation of `schwab-py` (version 1.6.0, released 2026-11-15), a widely used community library, because Schwab's developer portal could not be read.

Account and access

- A developer registers at developer.schwab.com, creates an app and selects the "Accounts and Trading Production" product. A new app shows "Approved - Pending" and is usable only once it reads "Ready For Use", which "can take up to a few days" — [schwab-py getting started](https://schwab-py.readthedocs.io/en/latest/getting-started.html)
- Third-party guide, seen only as a search summary: the developer registers on the Schwab Developer Portal, requests access to the "Trader API, Individual" product, creates an app and logs in through OAuth (UNVERIFIED on a Schwab page) — [QuantVPS Schwab API guide](https://www.quantvps.com/blog/schwab-api-thinkorswim-guide)

Authentication and unattended operation

- OAuth 2.0 with a browser login and a registered callback URL; the library recommends `https://127.0.0.1:8182` — [schwab-py getting started](https://schwab-py.readthedocs.io/en/latest/getting-started.html)
- "Tokens are only good for seven days". Requests using a refresh token older than seven days "are rejected with an invalid_client error", and "there is currently no way to make a refresh token last longer than seven days" — [schwab-py authentication](https://schwab-py.readthedocs.io/en/latest/auth.html)
- "The access token is only valid for thirty minutes at a time"; the library renews it automatically while the refresh token is valid (library documentation; not read on a Schwab page) — [schwab-py authentication](https://schwab-py.readthedocs.io/en/latest/auth.html)
- Third-party report, seen only as a search summary: QuantConnect notes that some brokers need weekly re-authentication and that missing the window disconnects the algorithm from the brokerage — [QuantConnect announcement](https://www.quantconnect.com/announcements/19751/new-approach-to-authentication-refresh/)

Architecture and SDKs

- REST endpoints plus a streaming WebSocket. Accounts are addressed by an account hash obtained from the API, not by account number — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- No official SDK was found (UNVERIFIED that none exists). Community Python libraries: `schwab-py` 1.6.0 (2026-11-15) and `schwabdev` 4.0.0 (2026-08-09) — [schwab-py on PyPI](https://pypi.org/project/schwab-py/); [schwabdev on PyPI](https://pypi.org/project/schwabdev/)

Orders

- Order types in the library's enums include market, limit, stop, stop-limit, trailing stop, trailing stop-limit and market-on-close. Durations include day and good-till-cancel. Sessions are NORMAL, AM (pre-market), PM (4:00 to 8:00 pm ET) and SEAMLESS — [schwab-py order builder](https://schwab-py.readthedocs.io/en/latest/order-builder.html)
- Composite orders (one-cancels-other, first-triggers-second) are built by nesting order specifications — [schwab-py order builder](https://schwab-py.readthedocs.io/en/latest/order-builder.html)
- Replace: "the existing order will be replaced by the new order. Once replaced, the old order will be canceled and a new order will be created" — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- An order-preview call exists — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)

Idempotency and order identifiers

- A successful placement returns no JSON body. The new order's ID is carried in the response and extracted with a helper (`Utils.extract_order_id`) — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- Third-party SDK documentation, seen only as a search summary, says the API has no client-controllable idempotency key, that the order ID is the last path segment of the `Location` header, and that an interrupted response can leave an order placed without the client knowing (UNVERIFIED on a Schwab page) — [schwab-sdk order source](https://docs.rs/schwab-sdk/0.4.1/src/schwab_sdk/orders.rs.html); [Schwabdev orders guide](https://tylerebowers.github.io/Schwabdev/pages/orders.html)
- Orders are listed by entered-time window: at most 5,000 results, a window no longer than one year, default 60 days back — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)

Events, paper trading, history, limits

- The streaming client offers an "Account Activity" subscription delivering account, message type and message data fields — [schwab-py streaming](https://schwab-py.readthedocs.io/en/latest/streaming.html)
- No paper or sandbox product was found for the Trader API. A search summary of a third-party guide says Schwab's Trader API pages list only production products and none mention the paperMoney simulator (UNVERIFIED on a Schwab page) — [QuantVPS Schwab API guide](https://www.quantvps.com/blog/schwab-api-thinkorswim-guide)
- Transactions can be filtered by type: TRADE, RECEIVE_AND_DELIVER, DIVIDEND_OR_INTEREST, ACH and wire movements, JOURNAL, MARGIN_CALL and others, over a window of at most one year — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- The app's "order limit" is "the number of order-related requests your app will be permitted to place each minute"; the library recommends setting it to 120 — [schwab-py getting started](https://schwab-py.readthedocs.io/en/latest/getting-started.html)
- Quotes through the API are delayed if the account is limited to delayed quotes — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)

#### tastytrade

Account and access

- Every request uses OAuth2. The legacy `POST /sessions` login was "decommissioned" in release 20260211 — [tastytrade OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2)
- An individual creates a personal OAuth application in account settings; it is "restricted to your account only". Customers must have two-factor authentication enabled to grant `read` and `trade` scopes — [tastytrade OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2)
- Market data endpoints "are available to funded account holders" — [tastytrade market data](https://developer.tastytrade.com/docs/concepts/market-data)

Architecture, SDKs and authentication

- REST and JSON at `api.tastyworks.com`, an account-streamer WebSocket at `streamer.tastyworks.com`, and a separate DXLink WebSocket for quotes — [tastytrade sandbox](https://developer.tastytrade.com/docs/sandbox); [tastytrade streaming](https://developer.tastytrade.com/docs/concepts/streaming)
- A personal grant yields a refresh token; "refresh tokens are long-lived and do not expire" and are not rotated. Access tokens are JWTs valid for 15 minutes — [tastytrade OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2)
- Every request must send a `User-Agent` of the form product/version or it is rejected with HTTP 401 — [tastytrade FAQ](https://developer.tastytrade.com/docs/faq)
- API versions are selected with an `Accept-Version` header. Order-API version 20250813 is deprecated and "will be removed on or after 12 April 2027" — [tastytrade release notes](https://developer.tastytrade.com/docs/release-notes)
- Python packages: community `tastytrade` 13.2.3 (2026-08-07) and `tastytrade-sdk` 1.2.0 (2025-05-20); which, if either, is official was not confirmed (UNVERIFIED) — [tastytrade on PyPI](https://pypi.org/project/tastytrade/); [tastytrade-sdk on PyPI](https://pypi.org/project/tastytrade-sdk/)

Orders

- Order types: Limit, Market, Stop, Stop Limit, plus Notional Market for a dollar amount of eligible equities. Market orders cannot be GTC — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types)
- Time in force: Day, GTC, GTD (with a date). The concept page says some venues also support immediate-or-cancel and extended-hours values and defers to the reference — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types)
- Equity legs use actions Buy to Open, Sell to Open, Buy to Close, Sell to Close; an equity order has one leg with a whole-number quantity — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types)
- Complex orders (OTOCO, OCO, OTO) go to a separate endpoint, `POST /accounts/{account_number}/complex-orders` — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types)
- A dry-run endpoint with the same body returns buying-power effect, fees and warnings; a failed pre-submission check returns HTTP 422 — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types)
- Replace is a single request: the original goes to "Replace Requested", the replacement waits as "Contingent", and it is routed only after the exchange confirms the original is cancelled — [tastytrade order lifecycle](https://developer.tastytrade.com/docs/concepts/order-lifecycle)

Idempotency and order identifiers

- "tastytrade does not provide a generic Idempotency-Key header", and "order placement is not idempotent. The API does not deduplicate retried submissions" — [tastytrade idempotency and retries](https://developer.tastytrade.com/docs/guides/idempotency-and-retries)
- `external-identifier` is a client-generated field in the order body that is echoed back. It "is not a server-enforced idempotency key ... a repeated id does not stop a second order from being placed" — [tastytrade idempotency and retries](https://developer.tastytrade.com/docs/guides/idempotency-and-retries)
- Documented recovery: after a timeout or 5xx, list orders (`GET /accounts/{account_number}/orders` with a start date, or `/orders/live`) and look for the identifier before resubmitting — [tastytrade idempotency and retries](https://developer.tastytrade.com/docs/guides/idempotency-and-retries)
- From order-API version 20261012, order searches require `start-date` or `start-at`; requests without one return HTTP 400 — [tastytrade release notes](https://developer.tastytrade.com/docs/release-notes)

Order and account events

- The account streamer pushes orders, balances and positions. Each notification contains "the full object — never a partial or differential update" — [tastytrade stream account updates](https://developer.tastytrade.com/docs/guides/stream-account-updates)
- The client must send a heartbeat every 2 seconds to 1 minute, and include a currently valid access token in every message it sends — [tastytrade stream account updates](https://developer.tastytrade.com/docs/guides/stream-account-updates)
- Statuses: Received, Routed, In Flight, Contingent, Live, Cancel Requested, Replace Requested, then terminal Filled, Cancelled, Rejected, Expired, Removed, Partially Removed — [tastytrade order lifecycle](https://developer.tastytrade.com/docs/concepts/order-lifecycle)
- An order can read as Filled before all of its individual fills have been processed; the documentation says to re-fetch after a short delay — [tastytrade order lifecycle](https://developer.tastytrade.com/docs/concepts/order-lifecycle)

Paper trading (sandbox)

- The sandbox at `api.cert.tastyworks.com` has "same paths, same payloads" as production but separate OAuth applications and credentials; using the wrong environment returns an uninformative `invalid_credentials` — [tastytrade sandbox](https://developer.tastytrade.com/docs/sandbox)
- Sandbox orders go to a market simulator: fills at the quote mid rounded to the tick, larger orders filled in steps each one tick worse, and a fixed list of tickers with scripted outcomes (for example `NAT` rejects, `TK` rests forever, `SWBI` fills immediately) — [tastytrade sandbox](https://developer.tastytrade.com/docs/sandbox)
- Sandbox limits: REST market data returns HTTP 502 on every route, and "the environment resets every 24 hours, clearing trades, transactions and positions" — [tastytrade sandbox](https://developer.tastytrade.com/docs/sandbox)

Positions and balances

- One balance object per account, including cash balance, net liquidating value, equity buying power, day-trading buying power and maintenance requirement; balance snapshots are captured twice daily — [tastytrade positions and balances](https://developer.tastytrade.com/docs/concepts/positions-and-balances)
- Positions carry quantity, direction and average open price; closed positions are purged overnight. A Transactions endpoint group exists — [tastytrade positions and balances](https://developer.tastytrade.com/docs/concepts/positions-and-balances)

Rate limits

- REST throttling is by "reasonable thresholds rather than a published per-endpoint quota"; HTTP 429 carries no rate-limit headers — [tastytrade rate limits and backoff](https://developer.tastytrade.com/docs/guides/rate-limits-and-backoff)
- Too many failed logins blocks the IP for about 8 hours, during which requests time out — [tastytrade rate limits and backoff](https://developer.tastytrade.com/docs/guides/rate-limits-and-backoff)
- Quote streamer caps: 5 concurrent sessions, 25,000 subscriptions per session, 10,000 subscription changes a minute — [tastytrade rate limits and backoff](https://developer.tastytrade.com/docs/guides/rate-limits-and-backoff)

Fees and market data

- Stock and ETF commissions: USD 0 to open and USD 0 to close, fractional shares USD 0; exchange, clearing and regulatory fees still apply — [tastytrade pricing](https://tastytrade.com/pricing/)
- Production REST quotes are real-time; streaming quotes come from dxFeed over DXLink with a quote token that expires after 24 hours — [tastytrade market data](https://developer.tastytrade.com/docs/concepts/market-data); [tastytrade streaming](https://developer.tastytrade.com/docs/concepts/streaming)
- The status page "does not report API or sandbox availability separately" — [tastytrade FAQ](https://developer.tastytrade.com/docs/faq)
- One-line availability note: cryptocurrency trading "has been disabled through the API until further notice" since release 20260629 — [tastytrade release notes](https://developer.tastytrade.com/docs/release-notes)

#### Public (Public.com)

Account and access

- The API works with "cash, margin, IRA, or business accounts", and multiple brokerage accounts can be created to separate strategies — [Public API landing page](https://public.com/api); [Public API changelog](https://public.com/api/docs/changelog)
- "The Public trading API is free to use, and there are no fees for accessing or making calls" — [Public API landing page](https://public.com/api)

Architecture, SDKs and authentication

- REST at `api.public.com` plus a read-only WebSocket for order and trade events on the same host — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)
- A long-lived, revocable secret key is generated in account settings and exchanged for an access token whose validity is chosen by the caller: "validityInMinutes can be 5 to 1,440 and defaults to 15" — [Public create access token](https://public.com/api/docs/resources/authorization/create-personal-access-token)
- Official Python SDK `publicdotcom-py` is at 0.2.2, released 2026-12-07 (first release 2025-10-17); a command-line tool and Postman collections also exist — [publicdotcom-py on PyPI](https://pypi.org/project/publicdotcom-py/); [Public API FAQ](https://public.com/api/docs/faq)

Orders

- Order types: MARKET, LIMIT, STOP, STOP_LIMIT, MARKET_ON_CLOSE, LIMIT_ON_CLOSE. Time in force: DAY or GTD (up to 90 days) — [Public API FAQ](https://public.com/api/docs/faq)
- Sessions through `equityMarketSession`: CORE, EXTENDED (4:00 am to 8:00 pm ET) or TWENTY_FOUR_HOURS. Extended-hours orders must be DAY and whole shares — [Public place order](https://public.com/api/docs/resources/order-placement/place-order); [Public API FAQ](https://public.com/api/docs/faq)
- Brackets through `orderClass` BRACKET, OCO or OTO with `takeProfit` and `stopLoss`; the stop leg can trail by amount or percentage. Bracket classes need whole shares and the CORE session — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- Fractional or dollar-amount market and limit orders, USD 5 minimum and USD 250,000 maximum in regular hours — [Public API FAQ](https://public.com/api/docs/faq)
- Short selling from a margin account: check `shortingAvailability` and `hardToBorrowPercentageRate` on the instrument; an optional `locateId` can be supplied for hard-to-borrow names — [Public API FAQ](https://public.com/api/docs/faq); [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- Replace is a `PUT` that supplies the `orderId` being replaced and a new UUID as `requestId`; quantity, order type and expiration must be resubmitted unchanged — [Public API FAQ](https://public.com/api/docs/faq)
- `useMargin: false` evaluates an order against cash-only buying power, and `taxLotMatchingInstructions` selects lots when closing — [Public API FAQ](https://public.com/api/docs/faq)

Idempotency and order identifiers

- `orderId` is required and client-generated: an RFC 4122 UUID that "must be globally unique over time". "This value serves as the deduplication key; if reused on the same account, the operation is idempotent." After a timeout the documentation says to resend the identical body with the same `orderId` — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- "Order placement is asynchronous. The returned result confirms submission, not execution or visibility"; status is read with `GET .../order/{orderId}` — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)

Order and account events

- The order channel pushes the complete order on every change (accepted, partially filled, filled, cancelled, rejected, expired, replaced) with an increasing `version`; a trade channel (added 2026-11-11) pushes each execution with price, quantity, venue and order ID, "and again if it is cancelled" — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates); [Public API changelog](https://public.com/api/docs/changelog)
- "Delivery is at-most-once with no replay"; after a server restart already-sent events "can be sent again, including older versions". State must be reloaded from REST after every connect — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)
- An idle connection closes after 10 minutes and any connection after 2 hours — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)
- WebSocket orders and REST orders have different shapes (REST has `trades`, `closedAt`, `filledAt`; WebSocket has `version`, `editable`, `cancellable`) — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)

Account data, limits, fees

- "There is no endpoint that lists every order on an account": open orders come from the portfolio endpoint, one order from Get order, and up to 500 orders of the last 30 days from Search orders — [Public order lifecycle](https://public.com/api/docs/additional-info/order-lifecycle)
- History rows carry no order ID and must be matched by symbol, side, quantity and timestamp; fees appear in history only after they post — [Public order lifecycle](https://public.com/api/docs/additional-info/order-lifecycle); [Public API FAQ](https://public.com/api/docs/faq)
- Rate limit: 10 requests per second per account across all endpoints, HTTP 429 beyond that — [Public API FAQ](https://public.com/api/docs/faq)
- Equity trades through the API are described as commission-free; "standard trading fees may still apply", such as regulatory fees — [Public API landing page](https://public.com/api)
- No paper or sandbox environment is mentioned in the FAQ, quickstart, order or streaming pages read — [Public API FAQ](https://public.com/api/docs/faq)

#### E*TRADE (from Morgan Stanley)

Account and access

- An individual consumer key is tied to one user ID and "will only work with your E*TRADE account". A live key requires completing the API Developer Agreement and a user-intent survey (read as search extracts of the developer site, which blocked direct reading) — [E*TRADE getting started](https://developer.etrade.com/getting-started)

Architecture and authentication

- REST only, with Authorization, Accounts, Alerts, Market and Order modules; no order-event streaming module appears in the API reference navigation — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- OAuth 1.0a: every call carries the access token with consumer key, timestamp, nonce and signature — [E*TRADE get access token](https://apisb.etrade.com/docs/api/authorization/get_access_token.html)
- "The production access token expires by default at midnight US Eastern time", after which "no further requests will be processed until the user logs in again" — [E*TRADE get access token](https://apisb.etrade.com/docs/api/authorization/get_access_token.html); [E*TRADE renew access token](https://apisb.etrade.com/docs/api/authorization/renew_access_token.html)
- After two hours without requests the token is inactivated and must be reactivated with the Renew Access Token call — [E*TRADE renew access token](https://apisb.etrade.com/docs/api/authorization/renew_access_token.html)
- Community Python library `pyetrade` is at 2.1.1, last released 2024-11-06 — [pyetrade on PyPI](https://pypi.org/project/pyetrade/)

Orders and identifiers

- Placement is two-step: Preview Order, then Place Order with the returned `previewId` and matching parameters. Changes use "Change Previewed Order" then "Place Changed Order" — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- `priceType` values include MARKET, LIMIT, STOP, STOP_LIMIT, trailing-stop variants, MARKET_ON_OPEN, MARKET_ON_CLOSE, LIMIT_ON_OPEN, LIMIT_ON_CLOSE. `orderTerm` values: GOOD_UNTIL_CANCEL, GOOD_FOR_DAY, GOOD_TILL_DATE, IMMEDIATE_OR_CANCEL, FILL_OR_KILL. `marketSession`: REGULAR, EXTENDED — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- `orderAction` for equities: BUY, SELL, BUY_TO_COVER, SELL_SHORT — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- `clientOrderId`: "a reference ID generated by the developer that is used to ensure that a duplicate order is not being submitted", at most 20 alphanumeric characters, unique within the account. "This field does not appear in any API responses" — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- List Orders filters by status (OPEN, EXECUTED, CANCELLED, INDIVIDUAL_FILLS, CANCEL_REQUESTED, EXPIRED, REJECTED), date range and symbol, 25 per page by default; "history is available for two years" — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- Sandbox and live use different hosts, `apisb.etrade.com` and `api.etrade.com` — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- Third-party report, seen only as a search summary: an aggregator describes E*TRADE's API as enforcing a strict rate limit per connection; no published figure was found — [SnapTrade E*TRADE FAQ](https://support.snaptrade.com/E-Trade-830ffc2d25154ae3aa536d9859de7386)

#### Webull (brief)

- API applications are "typically reviewed within 1–2 business days"; the sandbox key is separate and each user gets one sandbox account per account type — [Webull FAQ](https://developer.webull.com/apis/docs/faq)
- Stock order types: MARKET, LIMIT, STOP_LOSS, STOP_LOSS_LIMIT, TRAILING_STOP_LOSS. Sessions are set with `support_trading_session` (CORE, ALL, NIGHT); stop orders work only in regular hours; fractional orders are regular-hours DAY only — [Webull Trading API FAQ](https://developer.webull.com/apis/docs/trade-api/faq)
- `client_order_id` is required, "must be unique across all your orders", and is used to track, modify and cancel orders — [Webull Trading API FAQ](https://developer.webull.com/apis/docs/trade-api/faq)
- Rate limits are per endpoint and per app key, for example place, replace and cancel at 600 per 60 seconds in production and 30 per 60 seconds in sandbox; order queries at 2 per 2 seconds — [Webull rate limits](https://developer.webull.com/apis/docs/rate-limits)
- Rejected submissions return HTTP 417 with an error code — [Webull Trading API FAQ](https://developer.webull.com/apis/docs/trade-api/faq)
- When two-factor authentication is enabled, a token must be created and then approved in the Webull phone app before API calls work — [Webull token](https://developer.webull.com/apis/docs/authentication/token)
- Individual keys "are for the account owner only" and must not be stored on third-party or hosted platforms; market data for the API is bought separately — [Webull FAQ](https://developer.webull.com/apis/docs/faq)
- Official Python SDK `webull-openapi-python-sdk` is at 3.1.2, released 2026-11-24 — [webull-openapi-python-sdk on PyPI](https://pypi.org/project/webull-openapi-python-sdk/)

### Inferences

- For fully unattended operation on a personal account, the documented credential models fall into three groups. Non-expiring or self-renewing secrets: Alpaca keys, Tradier individual token, tastytrade refresh token, Public secret key. Periodic human login: Schwab every 7 days, E*TRADE every day, IBKR Client Portal Gateway every day, IBKR TWS or Gateway weekly. Human approval on a phone: Webull with 2FA, IBKR weekly.
- IBKR's TWS API has become harder to keep running hands-off in late 2026: the IBC automation tool was retired on 2026-09-01, the overnight routing fields changed on 2026-12-06, and the main community Python library moved to a new wire protocol in the same month. An adapter for IBKR should expect version pinning between TWS or Gateway, the API and the client library.
- IBKR is the only candidate where the client, not the server, numbers orders (TWS API integer `orderId`), and where the same call both creates and modifies an order. A retried `placeOrder` with the same ID on a still-open order behaves as a modification rather than a duplicate, which is a form of retry safety but only within one client ID and session.
- Only Public documents server-side deduplication on a client-supplied order ID. E*TRADE documents a duplicate check but hides the ID from every response, so it cannot be used to look an order up. Alpaca, IBKR Web API, Tradier, tastytrade and Webull echo a client identifier that supports find-before-retry; Schwab offers nothing, so recovery there means matching on symbol, side, quantity and time.
- Paper environments are weakest exactly where an execution system needs realism: Alpaca ignores displayed size, IBKR fills from top of book and simulates stops, Tradier's sandbox runs on 15-minute delayed data without market streaming, and tastytrade's sandbox resets daily and serves no REST quotes. None is a substitute for small live orders when validating fill handling.
- Free market data bundled with an account is single-venue at IBKR (Cboe One and IEX) and Alpaca Basic (IEX). A system that needs the consolidated national best bid and offer should budget for a paid feed at either broker or a separate data vendor.
- Tradier's free Lite plan charges USD 0.35 per stock trade; the zero-commission figure applies only to its paid plans.

### Gaps

- Schwab primary documentation (developer.schwab.com) could not be read. Unconfirmed there: exact rate limits, access-token lifetime, absence of a sandbox, absence of a client order ID, the Account Activity message catalogue, market-data entitlements through the API, and API terms on automated trading.
- E*TRADE's developer guides (developer.etrade.com) could not be read. Unconfirmed: published rate limits, how the sandbox behaves (canned responses is the commonly reported behaviour, UNVERIFIED), the live-key approval steps for individuals, and whether any push notification of fills exists.
- Tradier's current order-endpoint reference pages were not readable; order parameters come from 2025 archive snapshots. Whether Tradier has since added fractional shares, trailing stops or closing-auction types is unknown. The HTTP status returned on rate-limit breach was not confirmed (one search summary claimed 400 rather than 429).
- Whether Tradier's real-time quotes for account holders are consolidated or single-venue was not found.
- Alpaca: the current Trading API rate limit (the 200 per minute figure dates from 2022), the exact response to a duplicate `client_order_id`, whether `Idempotency-Key` applies to order creation, and who may use the FIX interface.
- IBKR: whether the complimentary Cboe One and IEX stream is delivered through the API without a paid subscription (the API documentation says a paid subscription is required; the pricing page lists the stream as complimentary); whether delayed US equity data is still served through the API (the TWS API page says yes, the pricing page says IBKR LLC clients no longer receive it); the API fields for shortable-share counts and borrow rates; default socket ports (7496/7497 for TWS, 4001/4002 for Gateway are the commonly cited values, UNVERIFIED on a page read here); and what the Web API does when a `cOID` is reused within 24 hours.
- tastytrade: the full time-in-force and extended-hours enumerations and short-sale locate behaviour are in the reference pages, which were not read.
- Public: no statement either way on a paper environment was found; market-data source (consolidated or not) and equity short-borrow fees were not read.
- Corporate-action handling in order and position streams was not documented on any of the streaming pages read, apart from Alpaca noting that an order can be marked `replaced` after a corporate action.
- No reliable source was found on whether Fidelity or Vanguard offer a retail trading API; none was identified.
- Operational pitfall evidence is thin and uneven: official incident pages for Alpaca, a handful of forum posts for IBKR, Tradier and Schwab, and nothing dated 2026 for tastytrade, Public, E*TRADE or Webull.

## Key Question 2: Which regulatory and account rules must an automated retail system respect (pattern day trader rule status, T+1, cash-account violations, Regulation SHO, broker terms on automation)?

### Takeaway

The pattern day trader rule was replaced in 2026: the SEC approved FINRA's intraday margin standard on 2026-04-14, effective 2026-06-04, with brokers allowed until 2027-10-20 to switch, so the USD 25,000 minimum and day-trade counting may or may not still apply depending on the broker and date. Settlement is T+1, cash accounts still face a 90-day restriction for selling unpaid-for securities, short sales still need a locate and are price-restricted after a 10% drop, and most retail API terms limit use to the account owner's personal trading.

### Cited Findings

Pattern day trader rule and its replacement

- On 2026-04-14 the SEC approved SR-FINRA-2025-017, replacing FINRA Rule 4210's day-trading margin provisions with intraday margin standards — [FINRA Regulatory Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10); [SEC rulemaking page SR-FINRA-2025-017](https://www.sec.gov/rules-regulations/self-regulatory-organization-rulemaking/sr-finra-2025-017)
- Regulatory Notice 26-10 was published 2026-04-20. The effective date is 2026-06-04, and "members that need more time may phase in implementation until October 20, 2027" — [FINRA Regulatory Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10)
- The new standards replace "the day trade count requirements for designating a customer as a 'pattern day trader'" and the "$25,000 pattern day trader minimum equity requirement" — [FINRA Regulatory Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10)
- Mechanics: for each margin account, on any day with a transaction that reduces the intraday margin level, the firm determines an "intraday margin deficit", which the customer must satisfy "as promptly as possible" — [FINRA Regulatory Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10)
- A customer who makes a practice of not satisfying deficits, and leaves one unmet by the close of the fifth business day, must be prevented for 90 calendar days from creating or increasing a short position or debit balance. Deficits not above the lesser of 5% of equity or USD 1,000 do not count toward that practice — [FINRA Regulatory Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10)
- USD 2,000 remains "the minimum equity required to engage in leveraged trading"; below it an account may trade only unleveraged. Maintenance margin of 25% must be held "throughout the entire trading day", and a firm "has the authority to impose higher requirements" — [FINRA investor insight on intraday margin](https://www.finra.org/investors/insights/intraday-margin-requirements)
- During the transition a firm "might continue operating under the old day trading margin requirements", and afterwards may monitor in real time and "proactively block trades that would create deficits", compute at end of day and issue calls, or combine both — [FINRA investor insight on intraday margin](https://www.finra.org/investors/insights/intraday-margin-requirements)
- Alpaca's documentation states that the pattern day trader designation "has been eliminated", day trades are unlimited, a deficit triggers a margin call due "within two business days", and an unmet deficit at the fifth business day brings a 90-day freeze — [Alpaca intraday margin rule](https://docs.alpaca.markets/us/docs/the-intraday-margin-rule) (updated 2026-11-24)
- Schwab stopped counting day trades in margin accounts on 2026-06-08 and planned to introduce "Intraday Margin Buying Power" on 2026-07-13 for margin accounts with at least USD 2,000 (read as a search extract of Schwab's page, which blocked direct reading) — [Schwab day-trading rule update](https://www.schwab.com/learn/story/schwab-changes-rules-around-day-trading)
- tastytrade's balance object still exposes a `day-trading-buying-power` field — [tastytrade positions and balances](https://developer.tastytrade.com/docs/concepts/positions-and-balances)

Settlement cycle

- A broker or dealer may not enter a contract for a security that provides for payment and delivery "later than the first business day after the date of the contract" unless expressly agreed (T+1) — [17 CFR 240.15c6-1](https://www.ecfr.gov/current/title-17/section-240.15c6-1)
- The compliance date for the T+1 amendments was 2024-05-28 (read as a search extract) — [SEC staff T+1 FAQ](https://www.sec.gov/exams/educationhelpguidesfaqs/t1-faq)

Cash accounts: free-riding and good-faith violations

- Regulation T: if a security in a cash account "is sold or delivered to another broker or dealer without having been previously paid for in full by the customer, the privilege of delaying payment beyond the trade date shall be withdrawn for 90 calendar days" — [12 CFR 220.8](https://www.ecfr.gov/current/title-12/section-220.8)
- A creditor must obtain full cash payment within one payment period and "promptly cancel or otherwise liquidate" a transaction not paid in time; sums up to USD 1,000 may be disregarded — [12 CFR 220.8](https://www.ecfr.gov/current/title-12/section-220.8)
- During the 90-day freeze the investor may still buy but must fully pay on the trade date (read as a search extract of the SEC bulletin) — [SEC investor bulletin on cash accounts](https://www.investor.gov/additional-resources/news-alerts/alerts-bulletins/updated-investor-bulletin-trading-cash-accounts)
- Public's API lets an order be checked against cash-only buying power with `useMargin: false` — [Public API FAQ](https://public.com/api/docs/faq)

Regulation SHO

- Sell orders must be marked long, short or short exempt — [SEC key points about Regulation SHO](https://www.sec.gov/investor/pubs/regsho.htm)
- Locate: a broker may not accept a short sale order unless it has borrowed the security, arranged to borrow it, or has "reasonable grounds to believe that the security can be borrowed", and has documented this — [17 CFR 242.203](https://www.ecfr.gov/current/title-17/section-242.203)
- Price test: when a covered security falls 10% or more from the prior day's close, trading centres must prevent short sales "at a price that is less than or equal to the current national best bid" for the rest of that day and the following day — [17 CFR 242.201](https://www.ecfr.gov/current/title-17/section-242.201)
- Close-out: a short-sale delivery failure must be closed out by the start of regular trading hours on the settlement day after the settlement date; until then the firm may not make further short sales in that security without borrowing. The SEC page was last modified 2022-05-31 and still describes T+2 — [SEC key points about Regulation SHO](https://www.sec.gov/investor/pubs/regsho.htm)
- A broker-dealer with a 13-day delivery failure in a threshold security may not accept short sale orders in it without a borrow — [17 CFR 242.203](https://www.ecfr.gov/current/title-17/section-242.203)

Broker terms and controls that bear on automated trading

- IBKR prohibits using the TWS API "as a means of disseminating information, including market data" to third parties without written approval — [TWS API download page](https://download2.interactivebrokers.com/installers/tws-api/index.html)
- IBKR's Order Efficiency Ratio limits accounts that submit many orders without executions — [Web API order limitations](https://www.interactivebrokers.com/docs/web-api/order-types/limitations)
- Alpaca charges commissions on "order flow determined to be non-retail in nature", restricts an account to closing transactions when a position exceeds 600% of equity, and rejects potential wash trades with HTTP 403 — [Alpaca brokerage fee schedule](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf); [Alpaca user protection](https://docs.alpaca.markets/us/docs/user-protection)
- Personal-use limits: Public ("your own personal, non-commercial use"), Tradier ("personal use only" unless a partner), tastytrade (personal app "restricted to your account only"), Webull (keys "for the account owner only", not to be stored on hosted platforms), E*TRADE (individual key works only with the owner's account) — [Public API landing page](https://public.com/api); [Tradier FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq); [tastytrade OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2); [Webull FAQ](https://developer.webull.com/apis/docs/faq); [E*TRADE getting started](https://developer.etrade.com/getting-started)
- Market structure change on 2026-12-06: five exchanges (NASDAQ, Cboe EDGX, NYSE Arca, MEMX and 24X) join overnight sessions, the trade date for reporting moves to an 8:00 pm to 8:00 pm ET day, and there is a daily pause from 8:00 to 9:00 pm ET — [Alpaca NMS 23/5 overnight notice](https://docs.alpaca.markets/us/docs/nms-exchanges-235-overnight-dec-6-2026)

### Inferences

- Until 2027-10-20 an automated system cannot assume one rule for day trading. It should read each broker's own buying-power and restriction fields, and treat "day-trade count" and "intraday margin deficit" as two possible regimes selected per broker.
- Under the new regime the constraint that matters intraday is margin excess after each purchase or short sale, not the number of round trips. A pre-trade check that estimates post-trade maintenance excess is the natural control, and brokers that monitor in real time will reject the order instead.
- With T+1 settlement and the unchanged Regulation SHO text, a short-sale close-out falls due at the open two business days after the trade. This is derived from the rule wording, not stated on the SEC page, which still describes T+2.
- "Good-faith violation" is broker terminology for selling a position bought with unsettled funds before those funds settle; the regulatory hook is the Regulation T 90-day restriction quoted above. A cash-account adapter needs a settled-cash figure, which the brokers expose under different names.
- The 8:00 pm to 8:00 pm trade date from 2026-12-06 means "today's orders" and "today's executions" queries no longer align with a calendar day in Eastern time for overnight activity.

### Gaps

- The rule text of FINRA Rule 4210 as amended (Attachment A to Notice 26-10) was not read, so whether it expressly preserves stricter house rules and exactly how cash accounts are treated is not confirmed beyond FINRA's investor summary.
- How IBKR, Tradier, tastytrade, Public, E*TRADE and Webull have each implemented or scheduled the intraday margin change was not found. E*TRADE's page on the change did not load.
- The SEC cash-account bulletin and T+1 bulletin could not be read directly (HTTP 403); the claims attributed to them rest on search extracts.
- No broker's full customer agreement or API licence was read end to end, so clauses on automated order volume, liability for runaway algorithms, or termination were not checked.
- FINRA Rule 4210 maintenance figures for short positions and concentrated accounts were not researched.

## Key Question 3: Which API behaviours differ enough that a unified interface must model them explicitly?

### Takeaway

Eight behaviours leak through any common interface: who assigns the order identifier, whether submission is acknowledged synchronously, whether retries are deduplicated, how modification works, how fills are reported, what the event stream guarantees, how sessions expire, and how the trading session and time in force are expressed. Each needs an explicit field or capability flag in the adapter contract; none can be normalised away.

### Cited Findings

Order-identifier assignment

- IBKR TWS API: client assigns a strictly increasing integer per client ID; server assigns `permId` — [TWS API OrderId](https://www.interactivebrokers.com/docs/tws-api/doc/quick-start/order-id)
- Public: client assigns the primary order ID (a UUID) — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- Alpaca: server assigns `id`; client may add `client_order_id` and can query by it — [Get order by client order ID](https://docs.alpaca.markets/us/reference/getorderbyclientorderid)
- Schwab: server assigns the ID and returns it outside the body — [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- A TWS API order ID "may not be unique to an account", and the same order can have different API order IDs for different users — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details); [TWS API modifying orders](https://www.interactivebrokers.com/docs/tws-api/doc/orders/modify-order)

Acknowledgement timing

- Public: placement "confirms submission, not execution or visibility" — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- IBKR Web API: a submission can return a question that must be answered before the order exists as working — [Order reply messages](https://www.interactivebrokers.com/docs/web-api/trading/orders/order-reply-messages)
- IBKR TWS API: there is no response to `placeOrder`; acknowledgement is the later `openOrder` and `orderStatus` callbacks, and requests sent before `nextValidId` "could be dropped" — [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order); [Establishing an API connection](https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/establishing-an-api-connection)
- E*TRADE: a preview call must precede every placement — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- Alpaca: an HTTP 200 returns the order object, while pre-trade rejections come back as 403 and later rejections as stream events — [Create an order](https://docs.alpaca.markets/us/reference/postorder); [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)

Retry safety

- Server-side deduplication documented: Public — [Public place order](https://public.com/api/docs/resources/order-placement/place-order)
- Explicitly none: tastytrade — [tastytrade idempotency and retries](https://developer.tastytrade.com/docs/guides/idempotency-and-retries)
- Duplicate check on a write-only ID: E*TRADE — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- Uniqueness stated but rejection behaviour not documented: IBKR Web API `cOID` (24 hours) and Alpaca `client_order_id` — [Submit new order reference](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order); [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- Free-form tag only: Tradier — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order)

Modification semantics

- In place, same ID: IBKR (both APIs) and Tradier (price, stop, type and duration only) — [TWS API modifying orders](https://www.interactivebrokers.com/docs/tws-api/doc/orders/modify-order); [Tradier modify order, archived 2025-09-11](https://web.archive.org/web/20250911191328/https://documentation.tradier.com/brokerage-api/trading/change-order)
- New order replaces old, new ID: Alpaca, Schwab, Public, tastytrade — [Replace order](https://docs.alpaca.markets/us/reference/patchorderbyorderid-1); [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html); [Public API FAQ](https://public.com/api/docs/faq); [tastytrade order lifecycle](https://developer.tastytrade.com/docs/concepts/order-lifecycle)
- A replace can lose the race with a fill: Alpaca says success "does NOT guarantee the existing open order has been replaced" — [Replace order](https://docs.alpaca.markets/us/reference/patchorderbyorderid-1)
- Field restrictions differ: Alpaca notional orders cannot be replaced; Public requires quantity, type and expiration unchanged; Tradier cannot change quantity — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca); [Public API FAQ](https://public.com/api/docs/faq); [Tradier modify order, archived 2025-09-11](https://web.archive.org/web/20250911191328/https://documentation.tradier.com/brokerage-api/trading/change-order)

Partial-fill and execution reporting

- Per-execution events with their own IDs: IBKR `execDetails`, Alpaca `partial_fill` with `execution_id`, Public trade channel — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details); [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming); [Public API changelog](https://public.com/api/docs/changelog)
- Whole-order snapshots with cumulative quantities: tastytrade, Tradier, Public order channel — [tastytrade stream account updates](https://developer.tastytrade.com/docs/guides/stream-account-updates); [Tradier account streaming response, archived 2025-09-09](https://web.archive.org/web/20250909153749/https://documentation.tradier.com/brokerage-api/reference/response/account-streaming); [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)
- Executions can be corrected after the fact (IBKR) or duplicated in error and later reversed (Alpaca incident, 2026-05-21) — [TWS API execution details](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details); [Alpaca incident report](https://status.alpaca.markets/incidents/wy443l1k5rrz)
- Commission arrives separately from the fill at IBKR, at end of day at Alpaca, and only in posted history at Public — [Commission and fees report](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/commission-and-fees-report); [Alpaca regulatory fees](https://docs.alpaca.markets/us/docs/regulatory-fees); [Public API FAQ](https://public.com/api/docs/faq)

Event-stream guarantees

- No replay, at-most-once, possible re-sends of old versions: Public — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates)
- Duplicate status messages are normal: IBKR — [TWS API order status](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/order-status)
- No replay or sequencing documented: Alpaca — [WebSocket streaming](https://docs.alpaca.markets/us/docs/websocket-streaming)
- Connection lifetime caps: Public 2 hours; Tradier session ID valid 5 minutes to connect and one stream at a time; tastytrade heartbeat required — [Public order updates WebSocket](https://public.com/api/docs/streaming/order-updates); [Tradier create account session, archived 2025-08-11](https://web.archive.org/web/20250811083209/https://documentation.tradier.com/brokerage-api/streaming/create-account-session); [tastytrade stream account updates](https://developer.tastytrade.com/docs/guides/stream-account-updates)
- No stream at all in the reference: E*TRADE — [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html)
- Visibility scope: an IBKR client sees only its own orders unless it is the master client or client 0 — [Master Client ID](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/master-client-id)

Session expiry and maintenance

- Daily hard expiry: E*TRADE at midnight ET; IBKR Web API at the regional midnight reset plus a brief nightly outage near 01:00 ET — [E*TRADE get access token](https://apisb.etrade.com/docs/api/authorization/get_access_token.html); [Web API authentication FAQ](https://www.interactivebrokers.com/docs/web-api/authentication/faq); [Scheduled server maintenance](https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/scheduled-server-maintenance)
- Idle expiry: E*TRADE 2 hours; IBKR Web API about 5 to 6 minutes without a keep-alive — [E*TRADE renew access token](https://apisb.etrade.com/docs/api/authorization/renew_access_token.html); [Web API authentication FAQ](https://www.interactivebrokers.com/docs/web-api/authentication/faq)
- Weekly human login: Schwab (7-day refresh token), IBKR TWS or Gateway — [schwab-py authentication](https://schwab-py.readthedocs.io/en/latest/auth.html); [Daily and weekly reauthentication](https://www.interactivebrokers.com/docs/tws-api/doc/tws-settings/daily-weekly-reauthentication)
- Short access tokens renewed from a durable secret: tastytrade 15 minutes, Public 5 to 1,440 minutes — [tastytrade OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2); [Public create access token](https://public.com/api/docs/resources/authorization/create-personal-access-token)
- Exclusive sessions: one IBKR brokerage session per username across all platforms — [Trading sessions in the Web API](https://www.interactivebrokers.com/docs/web-api/authentication/trading)

Trading session, time in force and order-type vocabulary

- Session is a boolean at Alpaca (`extended_hours`), a duration value at Tradier (`pre`, `post`), an enum at Public (`equityMarketSession`), Schwab (`session`) and E*TRADE (`marketSession`), and a combination of TIF and routing fields at IBKR (`outsideRTH`, `ERL`, `EPD`, `includeEarly`) — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca); [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order); [Public place order](https://public.com/api/docs/resources/order-placement/place-order); [schwab-py order builder](https://schwab-py.readthedocs.io/en/latest/order-builder.html); [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html); [Web API new order example](https://www.interactivebrokers.com/docs/web-api/trading/orders/new-order-example)
- Closing-auction orders are a TIF at Alpaca (`cls`), an order type at Public, E*TRADE and IBKR, and absent from Tradier's documented list — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca); [Public API FAQ](https://public.com/api/docs/faq); [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html); [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order)
- "GTC" is not open-ended: Alpaca cancels at 90 days, Public offers only GTD up to 90 days — [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca); [Public API FAQ](https://public.com/api/docs/faq)
- Short sales are a distinct side at Tradier (`sell_short`, `buy_to_cover`) and E*TRADE (`SELL_SHORT`, `BUY_TO_COVER`), a position-effect action at tastytrade (`Sell to Open`), an open/close indicator at Public, and an ordinary sell at Alpaca with optional `position_intent` — [Tradier place equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order); [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html); [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types); [Public place order](https://public.com/api/docs/resources/order-placement/place-order); [Create an order](https://docs.alpaca.markets/us/reference/postorder)
- Instruments are addressed by ticker at most brokers but by numeric contract ID (`conid`) at IBKR, and accounts by a hash at Schwab — [Web API new order example](https://www.interactivebrokers.com/docs/web-api/trading/orders/new-order-example); [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html)
- Bracket orders are one request with a class field at Alpaca and Public, an array with parent linkage at IBKR, a separate endpoint at tastytrade and Tradier, and nested order specifications at Schwab — [Create an order](https://docs.alpaca.markets/us/reference/postorder); [Public place order](https://public.com/api/docs/resources/order-placement/place-order); [Submit new order reference](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order); [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types); [Tradier OTOCO order, archived 2025-09-09](https://web.archive.org/web/20250909152707/https://documentation.tradier.com/brokerage-api/trading/place-otoco-order); [schwab-py order builder](https://schwab-py.readthedocs.io/en/latest/order-builder.html)

Pre-trade checks and rejection channels

- Dry-run or preview exists at tastytrade, E*TRADE (mandatory), Schwab, Public (preflight) and Webull; Public warns that "a successful preflight is not a guarantee that placement will succeed" — [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types); [E*TRADE Order API reference](https://apisb.etrade.com/docs/api/order/api-order-v1.html); [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html); [Public order lifecycle](https://public.com/api/docs/additional-info/order-lifecycle); [Webull rate limits](https://developer.webull.com/apis/docs/rate-limits)
- Rejections arrive by different routes and codes: HTTP 403 (Alpaca), 422 (tastytrade preflight), 400 (Public), 417 (Webull), error callbacks 201 and 202 or a Cancelled status (IBKR TWS) — [Create an order](https://docs.alpaca.markets/us/reference/postorder); [tastytrade orders and order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types); [Public place order](https://public.com/api/docs/resources/order-placement/place-order); [Webull Trading API FAQ](https://developer.webull.com/apis/docs/trade-api/faq); [TWS API place order](https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order)
- Broker-side self-trade prevention can reject an otherwise valid order: Alpaca's wash-trade check — [Alpaca user protection](https://docs.alpaca.markets/us/docs/user-protection)

### Inferences

- The adapter contract should carry two identifiers on every order: an adapter-generated correlation key that is mapped to whatever the broker accepts (UUID `orderId`, `client_order_id`, `cOID`, `external-identifier`, `tag`, `orderRef`), and the broker's own identifier, which may arrive later and may change on replace. Schwab needs a fallback match on order attributes.
- "Submit" should return a state of submitted-unconfirmed rather than accepted, with acknowledgement delivered as an event. That fits IBKR TWS, Public and Schwab without special cases, and costs nothing at the brokers that answer synchronously.
- Retry policy belongs in the adapter, declared per broker as one of: safe to resend (Public), find-then-resend by client identifier (Alpaca, IBKR, tastytrade, Tradier, Webull), or find-by-attributes (Schwab, E*TRADE).
- "Modify" should be modelled as replace-with-possible-new-identifier and possible failure because the original filled, with a per-broker list of which fields may change. Brokers that modify in place are the simpler special case.
- Fill handling should accept both per-execution events and cumulative snapshots, derive executions from cumulative deltas when only snapshots exist, be idempotent on execution ID where one is given, and allow later corrections and busts.
- Every stream should be treated as lossy: reconcile from REST after each connect, on a timer, and whenever an order stays unacknowledged too long. Public and tastytrade say this outright; IBKR's duplicate messages and per-client visibility make the same discipline necessary there.
- Session health is a first-class adapter state (connected, read-only, needs-human-login, maintenance window), because three of the seven candidates (IBKR, Schwab and E*TRADE) will stop working on a schedule regardless of code quality.
- Session and time in force need a normalised pair in the common model (for example regular, extended, overnight, all crossed with day, GTC, GTD, IOC, FOK, at-open, at-close) plus a per-broker capability table, since the same intent maps to a boolean, a TIF, an order type or a venue depending on the broker.
- Capability discovery should be data, not code: order types, sessions, fractional support, shorting and replaceable fields per broker, so the strategy layer can ask before it sends.

### Gaps

- The exact error returned for a reused client identifier at Alpaca, IBKR Web API and Webull was not confirmed, so the "find-then-resend" classification for those rests on the lookup capability, not on a documented rejection.
- Schwab's Account Activity message types and whether they include acknowledgements, partial fills and rejections individually were not read.
- Ordering guarantees between order events and trade events were found only for Public (explicitly none); the others are silent.
- Behaviour of open orders across each broker's maintenance window or forced re-login (whether working orders persist and how missed fills are recovered) was not documented on the pages read, apart from IBKR Gateway limiting execution history to the current day.
- How each API reports corporate-action adjustments to open orders and positions was not found.

## Key Question 4: Compact comparison matrix across the candidates

### Takeaway

No candidate leads on every axis. Alpaca, Tradier, tastytrade and Public can run unattended with static credentials; IBKR offers the widest order-type and venue control but needs a managed local gateway and periodic human login; Schwab and E*TRADE have broad order types but mandatory recurring manual authentication; no paper environment was found for Schwab, and the behaviour of E*TRADE's sandbox host was not confirmed.

### Cited Findings

Each cell restates a finding cited under Key Question 1; the last row of each table links the main source pages. "n/f" means not found on the pages read. "UNV" means UNVERIFIED on a primary source.

Access, architecture and authentication

| | IBKR | Alpaca | Tradier | Schwab | tastytrade | Public | E*TRADE |
|---|---|---|---|---|---|---|---|
| Account needed | Funded IBKR Pro (not Lite) | Individual taxable; opened as margin | Brokerage account; cash, margin, IRA | Schwab account plus developer app | Funded account for data | Cash, margin, IRA | E*TRADE account plus key |
| Stated minimum | None | n/f (USD 2,000 for margin) | USD 0 | n/f | n/f | n/f | n/f |
| API approval step | None described | None described | None (token in settings) | App review, "up to a few days" | Self-service OAuth app | Self-service key | Agreement and survey for live key |
| Transport | TCP socket via local TWS or Gateway; or REST and WebSocket via local Client Portal Gateway; FIX for institutions | REST and WebSocket | REST; HTTP and WebSocket streaming | REST and WebSocket | REST and two WebSockets | REST and WebSocket | REST only |
| Credential | Username, password, 2FA | Key ID and secret | Bearer token | OAuth 2.0 | OAuth 2.0 refresh token | Secret key to bearer token | OAuth 1.0a |
| Token lifetime | Session up to 24 h (Web API); weekly login (TWS) | No expiry stated | Never expires (individual) | Refresh 7 days; access 30 min (per schwab-py docs) | Refresh never; access 15 min | Access 5 to 1,440 min | Midnight ET; idle 2 h |
| Unattended operation | Partly: auto-restart daily, human weekly; CP Gateway login not automatable officially | Yes | Yes | No: weekly browser login | Yes | Yes | No: daily login |
| Official Python SDK and version | TWS API 10.50.02 stable, 10.53.01 latest (not on PyPI) | alpaca-py 0.45.0 | None found | None found | UNV | publicdotcom-py 0.2.2 | None found |
| Main community Python library | ib_async 3.1.0 | — | uvatradier 0.4.7 | schwab-py 1.6.0 | tastytrade 13.2.3 | — | pyetrade 2.1.1 |
| Sources | [TWS requirements](https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/requirements); [Web API auth](https://www.interactivebrokers.com/docs/web-api/authentication/introduction) | [Authentication](https://docs.alpaca.markets/us/docs/authentication) | [FAQ, archived 2026-05-19](https://web.archive.org/web/20260519133501/https://docs.tradier.com/docs/faq) | [schwab-py auth](https://schwab-py.readthedocs.io/en/latest/auth.html) | [OAuth2](https://developer.tastytrade.com/docs/authentication/oauth2) | [Access token](https://public.com/api/docs/resources/authorization/create-personal-access-token) | [Access token](https://apisb.etrade.com/docs/api/authorization/get_access_token.html) |

Orders

| | IBKR | Alpaca | Tradier | Schwab | tastytrade | Public | E*TRADE |
|---|---|---|---|---|---|---|---|
| Market, limit, stop, stop-limit | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Trailing stop | Yes | Yes (single order, regular hours) | Not in documented list | Yes | n/f | On bracket stop leg | Yes |
| Bracket / OCO / OTO | Yes (parent and OCA group) | Yes (`order_class`) | Yes (separate endpoints) | Yes (nested) | Yes (complex-orders endpoint) | Yes (`orderClass`) | n/f |
| Closing-auction orders | MOC, LOC types | `cls` TIF | Not in documented list | MOC type | n/f | MOC, LOC types | MOC, LOC types |
| Time in force | DAY, IOC, GTC, OPG, PAX, ERL, EPD | day, gtc (90 days), opg, cls, ioc, fok | day, gtc, pre, post | Day, GTC and others | Day, GTC, GTD | DAY, GTD (90 days) | Day, GTC, GTD, IOC, FOK |
| Extended hours | Yes; 23-hour model from 2026-12-06 | Yes; limit orders only; overnight | Yes (`pre`, `post`) | AM, PM, SEAMLESS | Reference only (n/f) | EXTENDED, TWENTY_FOUR_HOURS | EXTENDED |
| Fractional or dollar orders | Yes (`cashQty`) | Yes (day only) | Not documented | n/f | Notional Market | Yes (regular hours) | n/f |
| Short selling and locate info | Yes; `whyHeld=locate`; pre-borrow | Yes; easy-to-borrow free, locates for hard-to-borrow | `sell_short` side | n/f | `Sell to Open` | Yes; availability and borrow rate fields; `locateId` | `SELL_SHORT` |
| Modify | In place, same ID | Replace, new ID | In place; not quantity | Replace, new ID | Replace, new order after cancel | Replace, new request ID | Preview-change then place-change |
| Sources | [Submit order](https://www.interactivebrokers.com/docs/web-api/api-reference/trading/trading-orders/submit-new-order) | [Placing orders](https://docs.alpaca.markets/us/docs/orders-at-alpaca) | [Equity order, archived 2025-06-20](https://web.archive.org/web/20250620080314/https://documentation.tradier.com/brokerage-api/trading/place-equity-order) | [Order builder](https://schwab-py.readthedocs.io/en/latest/order-builder.html) | [Order types](https://developer.tastytrade.com/docs/concepts/orders-and-order-types) | [Place order](https://public.com/api/docs/resources/order-placement/place-order) | [Order API](https://apisb.etrade.com/docs/api/order/api-order-v1.html) |

Idempotency, events and paper trading

| | IBKR | Alpaca | Tradier | Schwab | tastytrade | Public | E*TRADE |
|---|---|---|---|---|---|---|---|
| Client order identifier | TWS: integer `orderId` (client-assigned) and `orderRef`; Web: `cOID`, 64 chars, unique 24 h | `client_order_id`, 128 chars | `tag`, 255 chars | None (UNV) | `external-identifier` | `orderId` UUID (required) | `clientOrderId`, 20 chars |
| Server deduplicates retries | Not documented | Not documented | No | No (UNV) | No (stated) | Yes (stated) | Duplicate check stated |
| Look up by client identifier | Via order lists (`order_ref`) | Dedicated endpoint | Via order list or event `tag` | No | Via order list | Yes, it is the order ID | No; never returned |
| Pushed order events | orderStatus, openOrder, execDetails, commission, error; Web: `sor`, `str` | new, fill, partial_fill, canceled, expired, replaced, rejected and more | `order` event (Beta) | Account Activity | Order, balance, position objects | ORDER_UPDATE and trade events | None |
| Stream caveats | Duplicate statuses; per-client visibility | No replay documented | One session at a time | n/f | Heartbeat required; full objects | At-most-once; 2 h cap | Polling only |
| Paper environment | Yes, after live funding | Yes, email only | Yes (sandbox) | None found (UNV) | Yes (sandbox) | None found | Sandbox host (behaviour UNV) |
| Same API shape as live | Yes; separate username or port | Yes; separate host and keys | Yes; separate host and token | — | Yes; separate host and OAuth app | — | Separate host |
| Documented unrealistic behaviour | Top-of-book fills; simulated stops | Ignores size; random 10% partials; no fees or dividends | 15-min delayed data; no market streaming; no history | — | Mid-price fills; scripted tickers; daily reset; no REST quotes | — | n/f |
| Sources | [Order ID](https://www.interactivebrokers.com/docs/tws-api/doc/quick-start/order-id); [Paper](https://www.ibkrguides.com/clientportal/aboutpapertradingaccounts.htm) | [Streaming](https://docs.alpaca.markets/us/docs/websocket-streaming); [Paper](https://docs.alpaca.markets/us/docs/paper-trading) | [Account WebSocket, archived 2025-08-11](https://web.archive.org/web/20250811071406/https://documentation.tradier.com/brokerage-api/streaming/wss-account-websocket) | [schwab-py client](https://schwab-py.readthedocs.io/en/latest/client.html) | [Idempotency](https://developer.tastytrade.com/docs/guides/idempotency-and-retries); [Sandbox](https://developer.tastytrade.com/docs/sandbox) | [Order updates](https://public.com/api/docs/streaming/order-updates) | [Order API](https://apisb.etrade.com/docs/api/order/api-order-v1.html) |

Limits, costs and market data

| | IBKR | Alpaca | Tradier | Schwab | tastytrade | Public | E*TRADE |
|---|---|---|---|---|---|---|---|
| Rate limit | TWS 50 requests/s; Web 10 requests/s plus per-endpoint; 429 and IP penalty box | 200/min per account (2022 figure) | 120/min standard, 60/min trading; sandbox 60 | 120 order requests/min (library guidance) | Unpublished thresholds; 429 | 10 requests/s per account | Unpublished; reported strict |
| US equity commission | Fixed USD 0.005/share, min USD 1.00; Tiered USD 0.0035/share, min USD 0.35 | USD 0 for retail flow | USD 0.35/trade (Lite); USD 0 on USD 10 or USD 35/month plans | n/f | USD 0 | USD 0 | n/f |
| API fee | None | None | None | n/f | n/f | None | n/f |
| Bundled equity data | Cboe One and IEX, non-consolidated (API delivery unconfirmed) | IEX only (single venue) | Level 1 (consolidation n/f) | n/f | Real-time via dxFeed | Real-time quotes (source n/f) | n/f |
| Consolidated feed | Paid: about USD 4.50 to 14.50/month non-professional | USD 99/month | n/f | n/f | n/f | n/f | n/f |
| Account history endpoint | Trades for 7 days via API; Flex Queries for statements | Activities (fills, dividends, fees, cash) | History (trade, dividend, fee, ach, journal); live only | Transactions by type, 1-year window | Transactions | History (no order IDs); tax lots | Transactions |
| Sources | [Pacing](https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/pacing-limitations); [Commissions](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php); [Data pricing](https://www.interactivebrokers.com/en/pricing/market-data-pricing.php) | [Fee schedule](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf); [Market data](https://docs.alpaca.markets/us/docs/about-market-data-api) | [Pricing](https://tradier.com/individuals/pricing); [Rate limiting, archived 2026-06-18](https://web.archive.org/web/20260618142000/https://docs.tradier.com/docs/rate-limiting) | [schwab-py getting started](https://schwab-py.readthedocs.io/en/latest/getting-started.html) | [Rate limits](https://developer.tastytrade.com/docs/guides/rate-limits-and-backoff); [Pricing](https://tastytrade.com/pricing/) | [FAQ](https://public.com/api/docs/faq); [Landing page](https://public.com/api) | [Order API](https://apisb.etrade.com/docs/api/order/api-order-v1.html) |

### Inferences

- For a paper-first, then controlled-live path, the brokers with both a paper environment in the same API shape and credentials that survive unattended are Alpaca, Tradier and tastytrade. IBKR has the paper environment but not the unattended credentials; Public has the credentials but no paper environment was found.
- A single adapter interface that covers all seven must treat streaming as optional (E*TRADE has none), preview as optional-or-mandatory, and client identifiers as ranging from 20 alphanumeric characters (E*TRADE) to a required UUID (Public). No single key format satisfies every broker: Public requires a hyphenated UUID, E*TRADE allows at most 20 alphanumeric characters, and the TWS API wants an increasing integer. A hyphenated UUID fits Alpaca, IBKR Web API, Tradier and Public; the adapter has to keep a mapping table for the others.
- Cost comparisons for small automated orders turn on minimums rather than per-share rates: IBKR's USD 0.35 or USD 1.00 minimum and Tradier Lite's USD 0.35 per trade apply to every order, while Alpaca, tastytrade and Public charge no commission on retail equity orders.

### Gaps

- Cells marked "n/f" or "UNV" in the tables are open questions, concentrated at Schwab and E*TRADE because their developer portals could not be read.
- Webull and TradeStation are left out of the matrix. Webull's documentation was read only in part (overview, FAQs, rate limits, token); TradeStation's only for rate limits. Both would need the same depth of reading before being compared cell for cell.
- Stated account minimums, margin rates and regulatory pass-through fees were not collected uniformly across brokers.
- No measured latency, uptime or fill-quality data was found for any broker; the reliability picture rests on incident pages and scattered user reports.
