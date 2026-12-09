# E*TRADE adapter (read-only)

Reads the account holder's E*TRADE accounts through E*TRADE's API: account list and status,
balances and buying power, positions, open orders and order history, transactions, and quotes.
It cannot place, preview, change or cancel an order: every request passes a guard that admits only
GET requests to the documented read endpoints (`readonly.py`, MER-ACQ-010). Decision record:
[ADR-000204](../../../../../docs/decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md).

## Credentials

The consumer key and secret are read from the desktop keyring, entries "Meridian E*TRADE
sandbox|production consumer key|secret" (schema `org.meridian.Credential`, attributes
`service=meridian`, `provider=etrade`, `environment`, `item`), or from the environment variables
`MERIDIAN_SECRET_ETRADE_<ENV>_CONSUMER_KEY` / `..._CONSUMER_SECRET`. Never put them in a file in
this repository: it is public.

## Running

From the repository root, with the package on the path (or installed with `pip install -e .`):

```bash
export PYTHONPATH=src
python3 -m meridian etrade check                 # does E*TRADE accept the sandbox key? (reads no account)
python3 -m meridian etrade login                 # opens E*TRADE's sign-in page, asks for the code
python3 -m meridian etrade verify <code>         # if login could not ask (no terminal)
python3 -m meridian etrade session               # active / idle / expired / invalid / absent
python3 -m meridian etrade snapshot              # read every account once, archive it encrypted
python3 -m meridian etrade show                  # balances and positions from the latest snapshot
python3 -m meridian etrade quote AAPL MSFT       # quotes (shown, not archived)
python3 -m meridian etrade logout
python3 -m meridian acquisition pause            # stop all provider requests; resume to continue
```

Every command takes `--env sandbox` (default) or `--env production`. Exit status 3 means the holder
must sign in again.

## Session rules (E*TRADE API reference, authorization pages)

| Rule | Meridian's handling |
|---|---|
| Request token valid 5 minutes | `verify` after 5 minutes is refused locally; run `login` again |
| Access token ends at midnight US Eastern time | No request is sent after midnight; sign in again (`login`) |
| Inactive after 2 hours without requests | Renewed automatically before the next request (5-minute margin) |
| Token rejected (revoked) | Renewed once; if that fails, the session is marked invalid |

## Requests and limits

E*TRADE publishes no rate limit, so the shared limiter allows one request every two seconds, one in
flight, at most 2000 a day, for both environments together. HTTP 429 pauses all E*TRADE requests
for `Retry-After` (or 60 s) and halves the rate until 20 requests succeed. A snapshot makes one
request for the account list, then per active account one for balances and one per page of
positions (50), orders (100) and transactions (50). The first snapshot reads two years of order and
transaction history; later snapshots continue from the previous one, re-reading the last 7 days.

## Data kept

Under `~/.local/share/meridian/broker/etrade/<env>/`, encrypted with AES-256-GCM under the
"Meridian meridian local broker data key" keyring entry: the original responses, a provenance
manifest and a normalized snapshot document per run. Account numbers and keys are stored only
inside the encrypted responses; elsewhere they appear as `acct_…` references and `****1234`.
**Back up the keyring with the data**: without the key the archive cannot be read.

## Known limits

* The holder signs in daily, so account reads cannot run unattended.
* No push stream: state is read by polling.
* History reaches back two years.
* The production key awaits E*TRADE's approval.
* The sandbox answers with fixed 2012–2013 sample data for every account, ignores date filters and
  answers about one request in five with an HTML 404 page, which Meridian retries
  ([12.3](../../../../../docs/architecture/12-data-acquisition.md)). Its snapshots therefore carry
  validation warnings; that is expected.
