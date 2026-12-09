# 3. Data Providers, Licensing and Cost

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 9 (market data provider comparison), 10 (analyst data provider comparison), 11 (licensing and retention assessment), 12 (estimated data costs)
**Requirements:** MER-GOV-003, MER-GOV-004, MER-DATA-001, MER-DATA-009 ([platform.md](../requirements/platform.md))

## 3.1 How to read this document

Everything here was researched on **2026-12-08** from vendor pages, published terms and the
academic literature. Nothing was purchased, no account was opened and no data was downloaded
beyond public demonstration calls. The research notes, with a source link for every statement,
are stored with the evidence for this work.

Three labels are used throughout:

| Label | Meaning |
|---|---|
| *Read* (the default) | Taken from the provider's own page or terms on the research date |
| *Indication* | A third-party figure, typically for prices that vendors do not publish |
| *Unverified* | Could not be confirmed from a primary source; listed again in [3.9](#39-what-was-not-verified) |

Prices and terms in this market change often — several of the licence documents read had been
revised within the previous five weeks. Every figure is to be re-read before money is spent.

**This is a factual summary of published terms, not legal advice.** Where a licence is silent or
ambiguous on a use Meridian depends on, the recommendation is to ask the vendor in writing.

## 3.2 Historical market data

The requirement is daily prices for all US-listed common stocks **including those since
delisted**, with stable identifiers, corporate actions, and enough detail on delistings to compute
a final return.

| Provider (plan for an individual) | Price | Daily history | Delisted | Stable identifier | Prices delivered | Corporate actions | Bulk delivery |
|---|---|---|---|---|---|---|---|
| **Sharadar**, direct (Bundle, full history) | $69/month or $499/year; prices only $39/month or $299/year | From December 1997 | Yes: about 21,000 stock and 10,000 fund tickers | `permaticker`, with dated ticker and name changes | Open, high, low split-adjusted; close also as traded | Richest read: delisting date and reason, acquisition counterparties, cash and stock terms, spin-offs | Whole-table files |
| **Norgate Data** (Platinum / Diamond) | $630 / $787.50 per year | From 1990 / 1950 | Yes | `assetid`; no prior symbols, no delisting reason | Several adjustment variants including unadjusted | Folded into adjusted prices; terms not exposed as events | Local database |
| **Massive**, formerly Polygon (Individuals) | $0 / $29 / $79 / $199 per month for 2 / 5 / 10 / 20+ years | From September 2003 | Yes: 32,000+ tickers | FIGI and CIK; history not linked across renames; delisting date, no reason | As traded | Splits, dividends (special marked), ticker changes; no mergers or spin-offs | Daily flat files |
| **EODHD** (EOD Historical) | $19.99/month | Oldest US series from 1962 | Yes, with weaker detail for older delistings | Ticker-based | As traded plus events | Splits and dividends | Whole exchange per day |
| **Tiingo** | About $30/month | Long | Weak or unconfirmed | — | As traded plus events | Splits and dividends | Per symbol |
| Brokers' data APIs (Alpaca, Interactive Brokers) | With an account | Alpaca trades and quotes from 2016 | Weak or unconfirmed | — | As traded | Alpaca: merger terms and worthless removals | Per symbol |
| Free sources (Stooq, the unofficial Yahoo route) | Free | Varies | Dead names largely missing | None | Back-adjusted | — | — |

### Assessment

**Sharadar bought directly is the recommended primary source.** It is the only candidate that
combines history back to the late 1990s, delisted securities, a permanent identifier with dated
ticker changes, typed delisting events with deal terms, and — decisive in [3.5](#35-licensing-and-retention-assessment) —
a personal licence that expressly permits everything the platform intends to do.

Three caveats to carry into the pilot:

1. **Its open, high and low are split-adjusted, not as traded.** Only the close is delivered both
   ways. Meridian stores as-traded prices ([2.7](02-data-architecture.md)), so the adapter must
   reverse the split adjustment using the provider's own actions table, and the pilot must show
   that this reproduces known as-traded values.
2. **Sector labels are SIC-based**, with changes recorded as dated events. No source an individual
   can buy was found to supply true point-in-time GICS classification.
3. **No provider supplies a ready-made delisting return** of the kind the academic reference
   database computes. Sharadar's delisting reason and deal terms are enough to reconstruct one for
   mergers and acquisitions; for other delistings the stated-assumption rule of
   [2.7](02-data-architecture.md) applies.

**Massive is the alternative** if history from 2003 is enough and as-traded bars are wanted
without reconstruction. It is weaker on identifiers and corporate actions, and its licence is
less favourable. **Norgate** has the longest history and historical index membership, but exposes
neither events nor delisting reasons and requires deleting all content on cancellation.

### Benchmarks

| Benchmark | Finding |
|---|---|
| S&P 500 Total Return | No free, clearly licensed source was confirmed. A paid vendor series exists (Norgate carries a total-return S&P 500 index); the index owner's licensing pages could not be read |
| NASDAQ Composite and NASDAQ-100 Total Return | A public economic-data service carries both as daily series (from 2003 and 1999), marked as copyrighted. **Its terms prohibit storing or archiving the content and using it for machine-learning development**, so it cannot be a stored source |
| Practical route | **Total-return series computed locally from index-tracking funds** in the market-data subscription, labelled as proxies. They understate the index by the fund's costs and do not exist before the fund's launch |

Whether to accept fund proxies, or to pay for vendor index series, is the user's decision
([D-06](11-risks-and-decisions.md)). The three benchmarks stay separate instruments either way.

### Reference data and calendars

| Need | Source | Terms |
|---|---|---|
| Company identity and filings | The securities regulator's public filing system | Public information; a request-rate limit and a declared client identity apply |
| Instrument identifiers | The open FIGI service | Free for any purpose |
| Listed-symbol directory | The exchange operator's symbol files | One personal copy permitted |
| Trading sessions, holidays, early closes | A maintained open-source exchange-calendar library, cross-checked against the exchanges' published calendars | Open source |

None of the free sources is a point-in-time ticker history; they supplement the paid provider's
identifiers and are used to cross-check it.

### Intraday data

Not needed for the first research phases. If a later study requires it, Massive is the deepest
source priced for individuals (minute bars, trades and quotes from 2003, at the $79 to $199
tiers), and a full minute-bar history would not fit on the current disk
([2.9](02-data-architecture.md)).

## 3.3 Historical analyst data: institutional sources

These are the databases used in published research on analyst behaviour.

| Source | Content and history | Point-in-time consensus | Available to an unaffiliated individual | Cost |
|---|---|---|---|---|
| I/B/E/S (LSEG) | The deepest record: US consensus from 1976, analyst-level detail from the early 1980s, recommendations, price targets | Yes: monthly from 1976, daily from 2000 | No self-serve route found; sold by contract or through the academic data service | Not published |
| FactSet Estimates | Consensus, broker-level detail (25+ years), daily point-in-time consensus (about 10+ years) | Yes | By negotiated subscription only | *Indication:* low-to-mid five figures per year for one workstation |
| S&P Capital IQ Estimates | Marketed as snapshot data with every change dated; US history from about 1999 | Marketed as such; *unverified* | Enterprise delivery | Not published |
| Bloomberg | Analyst-level recommendations and targets; consensus estimates | Through a separate enterprise licence | A terminal can be bought, but extracted data may be used only on the terminal | *Indication:* about $32,000 per year |
| Visible Alpha | Detailed consensus; US history from 2017 | — | Institutional | Not published |
| Zacks | Broker-level detail (EPS from 1978, recommendations from 1985); consensus history by observation date | Yes | Direct: on request. Through one reseller: enterprise plan only, stated as $1,250 per month and up, plus a charge per year of history. Through a data marketplace: consensus tables exist, **price and licence *unverified*** | See left |
| Estimize | Crowdsourced EPS and revenue estimates from 2011/2012; not sell-side; no recommendations or targets | Yes | Institutional licence | On request |
| Academic data service (WRDS) | Access to several of the above | — | No: accounts only for faculty, staff and enrolled students of subscribing institutions | — |

### Assessment

**No canonical institutional source is attainable at low cost by an individual.** The only one
with a plausible route is Zacks consensus history through a data marketplace, and neither its
price nor its licence could be read.

A second finding matters as much as the first. **The institutional record is itself not a fixed
history.** A peer-reviewed study comparing downloads of the leading recommendations database
found that between 1.6 % and 21.7 % of matched records differed between vintages, through
alteration, addition, deletion and anonymization of broker and analyst identities. The vendor's
own notices document the removal of individual brokers' detailed records in 2018 and again in
2026, and state that no correction log exists. Buying the expensive database would therefore not
remove the need for Meridian's vintage-keeping design ([2.4](02-data-architecture.md)); it would
make it more necessary.

## 3.4 Historical analyst data: sources an individual can buy

### Rating and price-target events

| Source | Price | Record content | Analyst and firm identifiers | Timestamp | History |
|---|---|---|---|---|---|
| **Benzinga analyst ratings, resold by Massive** | $99/month, individual use only | Previous **and** new rating, previous **and** new target, action, in one record | Stable identifiers for both, with reference lists | Time of day; a record-level "last updated" field | Documented from 8 December 2011 |
| Benzinga, direct | By sales conversation | The same data | Yes | Yes | — |
| FMP, native grades | From $29/month | Rating only; thin for price targets | Firm name only | Date only | No stated start |
| FMP, third-party analyst add-on | Add-on | Rating collapsed to buy/hold/sell, target | Yes | Timestamp | 3 years unless on an enterprise plan |
| Finnhub | $75/month | Rating only | Firm name only | Date only | 10 or 20 years by plan |
| Twelve Data | $329/month tier | Rating and target, old and new | — | — | Undocumented |
| Unofficial Yahoo route | Free | Rating and target | Firm name only | Second-level | From about 2012, uneven; delisted names absent. **Its terms prohibit automated collection** |

**Benzinga's log through Massive is the most credible affordable source of event history**: it
is the only self-serve route that has a documented start date, both the old and the new value of
rating and target, identifiers for analyst and firm, a time of day and a field that reveals later
edits. The realistic study window is about 2012 to the present, with thinner early years.

Known weaknesses, all to be tested in the pilot:

* **The start date equals the research date minus exactly fifteen years.** It may be a fixed
  archive start or a rolling window; one query settles it.
* **The documentation contradicts itself on the time zone** of its timestamps. Until resolved,
  events near the open or the close cannot be assigned to a session with confidence, and the
  conservative availability rule applies.
* **Timestamps behave like the vendor's capture time,** not the broker's publication time. No
  retail source documents the latter.
* **No vendor documents retaining events for companies that were later delisted.** Survivorship
  bias in the event log must be assumed until measured against the delisted universe from the
  market-data provider.
* **Ratings are in each broker's own vocabulary** and need the normalization table of
  [2.5](02-data-architecture.md).

### Estimates and consensus

**No low-cost provider sells a true point-in-time history of consensus estimates** — dated
snapshots or a revision log going back years. What is sold cheaply is the current consensus
overwritten in place, a short trend (the value 7, 30, 60 and 90 days ago), and one frozen figure
per past fiscal period.

The only way for an individual to own a point-in-time consensus history is to **start collecting
daily snapshots now**. The research found this practical and cheap:

| Source | Price | What one daily pass over about 5,000 companies yields | Licence position on storage |
|---|---|---|---|
| Alpha Vantage | $49.99/month | EPS and revenue consensus per fiscal period with high, low, analyst counts, the short trend and revision counts; about 67 minutes at the plan's rate | Silent |
| EODHD (Fundamentals feed) | $59.99/month | Earnings trend and rating counts; uses half the daily call allowance | Personal storage and analysis expressly allowed; silent on what happens after cancellation |
| FMP (highest individual tier) | *Indication:* $139/month | Bulk files for rating-count consensus and price-target summary | Prohibits building a standalone archive and prohibits model training |

Such an archive becomes useful for backtesting only after years of collection. It is nevertheless
the one data asset that cannot be bought later at any price an individual would pay, which is the
argument for starting it early ([D-05](11-risks-and-decisions.md)).

## 3.5 Licensing and retention assessment

The specification requires that an API's ability to return data is never read as the right to
archive it, train on it, share it or trade on it automatically. The terms of thirteen providers
were read against eight questions. The four that matter most:

| Provider (personal plan) | Keep raw data after cancelling | Train a personal predictive model | Automated trading of own account | Send data to a hosted AI model |
|---|---|---|---|---|
| **Sharadar, direct** | **Yes, after twelve paid months** ("Retained Copy"); otherwise delete within 30 days | **Yes**; not a model that can reproduce the data | **Yes**, stated in its FAQ | Limited excerpts only; a model on a machine the user controls may process everything |
| **Massive** (and Benzinga data bought through it) | No: delete within 30 days, except data within the free plan's range | **No**: may not "train, fine-tune or distill" a machine-learning model unless expressly permitted | Not named | Yes, if the tool processes only on the user's behalf |
| Norgate | No: delete all content | Yes | Personal trading yes; "automated" not named | Only a private system or a business-tier instance |
| Tiingo (Power) | No: delete promptly | Yes, for internal purposes | Not named | With an approved provider, or own infrastructure |
| Intrinio (Individual) | No: delete within 30 days | Conditionally | Not named | Expressly allowed |
| FMP | No | **No**, even for a private model | Not named | Prompt and retrieval use, if the provider does not train on inputs |
| EODHD | Silent | Silent | Silent | Silent |
| Alpha Vantage | Silent | Silent | Silent | Silent |
| Finnhub | No | Silent | Silent | Ambiguous |
| Data-marketplace datasets (incl. Zacks) | Platform terms: cease and delete immediately; dataset terms *unverified* | Platform terms silent; the operator's AI policy says trained models may be fee-liable | Silent | Requires permission |
| Benzinga, direct | *Unverified* | *Unverified* | *Unverified* | *Unverified* |

### What this means

1. **Only one provider gives an individual an express right to keep what was downloaded.** For
   every other source the local archive is licensed only while the subscription runs.
   "Immutable and retained" is therefore a technical property of Meridian, not a legal one.
2. **Results generally survive; data does not.** Most terms let the user keep analyses, backtest
   results, statistics and models that cannot reconstruct the data. Three providers state that
   simply transformed series — rebased prices, indicator, label or ranking time series — remain
   licensed data. A table of per-date features is likely to be treated as data, not as a result.
3. **The model-training restriction falls on the analyst data.** Read literally, Massive's terms
   prohibit training any machine-learning model on its data on a personal plan, and no exception
   for a private predictive model was found. Phase 2 — event studies and statistics — is not
   affected. **Phase 3 is:** a prediction model with features built from Benzinga events bought
   through Massive needs the vendor's written confirmation first, or a different licence
   ([D-04](11-risks-and-decisions.md)).
4. **Hosted AI models are a separate permission.** A tool interface running on the user's own
   machine does not change the position if the model behind it is hosted: the data still travels
   to that provider. Statistics that cannot rebuild the data are what most terms tolerate. This is
   why the AI Gateway denies licensed data to hosted models until the right is recorded
   ([5.5](05-ai-architecture.md)).
5. **"Individual" means a natural person, in their own name.** Every provider and exchange policy
   that addresses the point treats a company, a trust or a fund as business or professional use,
   at different terms and prices. Holding the subscriptions through an entity would change the
   whole assessment.
6. **End-of-day history sits outside the exchanges' fee regime; real-time data sits inside it.**
   The consolidated-tape policies read treat delayed and end-of-day use as not fee-liable. A
   system that consumes real-time data for automated decisions is a different category
   (non-display use), to be examined when Phase 4 selects a live source.
7. **Two free sources are not usable as stores.** The economic-data service prohibits archiving
   and machine-learning use; the unofficial Yahoo route prohibits automated collection. Neither
   is used for acquisition.

### Consequences built into the design

| Mechanism | Purpose |
|---|---|
| `ingest.dataset_licence` holds one reviewed, dated record per dataset with each right as a field | The system can answer "may this be stored, trained on, traded on, sent to a hosted model?" from data, and MER-GOV-003 can be checked before an acquisition job starts |
| Every stored row, snapshot, feature set and model carries the datasets it came from | A deletion duty can be executed for exactly one source |
| A **licence purge** procedure | Removing a dataset's rows, raw payloads, snapshots, features and backups at licence end. It is an owner-level, audited maintenance operation — the application cannot do it — and it leaves the experiment records and their non-reconstructable results in place |
| Backup retention shorter than the shortest deletion period among active licences | Deletion duties in the terms read extend to caches and backups |
| A model version records the datasets in its training snapshot | Training is refused when any of them lacks the right |
| The data-sharing policy of the AI Gateway | Hosted-model disclosure is denied by default |

## 3.6 Recommended initial combination and cost

The recommendation follows the specification's instruction to favour a practical system and not
the most elaborate one.

| Role | Recommended source | Cost | Why |
|---|---|---|---|
| Prices, security master, corporate actions, delistings, fund prices for benchmark proxies | Sharadar Bundle, bought directly, full history | $69/month; $499/year | History to 1997, delisted names, permanent identifiers, deal terms, and the only licence that permits retention, personal models and automated own-account trading |
| Rating and price-target events | Benzinga analyst ratings through Massive | $99/month ($1,188/year; a 20 % annual discount is advertised) | The only affordable event log with old and new values, identifiers and time of day |
| Consensus snapshots, collected forward | EODHD Fundamentals feed, or Alpha Vantage | $59.99 or $49.99/month | The only route to owning a point-in-time consensus history |
| Identifiers, filings, calendars | Public and open sources | $0 | Cross-checks for the paid sources |

| Scenario | Per month | Per year |
|---|---|---|
| **Pilot**, one to two months on monthly billing: market data and analyst events | $168 | — |
| **Recommended**, after a successful pilot: all three, market data billed annually | About $200 | About $2,400 |
| The same three, every one on annual billing (the advertised analyst-data discount of 20 %; two months free on the consensus source) | — | About $1,950 |
| Minimum that still answers the Phase 2 question: market data and analyst events | About $140 | About $1,700 |
| Optional: vendor index total-return series and historical index membership (Norgate Platinum) | — | $630 |
| Optional later: intraday history (Massive, highest individual tier) | $199 | — |
| Not recommended: an institutional analyst database | — | Five figures |

Not included: hosted AI model usage, which is billed by volume and depends on the decision in
[D-08](11-risks-and-decisions.md); and a second storage device for backups
([D-12](11-risks-and-decisions.md)). Whether an annual commitment is worth its discount should
wait for the pilot. One consideration is specific to this project: twelve paid months is the
condition for Sharadar's retention right.

## 3.7 What the data cannot support

Stated plainly, because the specification asks that weaknesses be disclosed and not hidden
(MER-GOV-004):

| Limit | Effect on research |
|---|---|
| Analyst events begin about 2012 | No coverage of the 2000–2002 and 2008 markets; conclusions rest on roughly fourteen years |
| No individual analyst estimate revisions at low cost | "Upgrade plus EPS revision" studies cannot be done properly on history |
| No historical point-in-time consensus at low cost | Consensus-based signals can be studied only from the date snapshot collection starts, or with coarse substitutes that carry look-ahead risk and are flagged as such |
| Event timestamps are vendor capture times of uncertain zone | Same-day reaction studies are unreliable; the default entry is the next session |
| Survivorship in the event log is unmeasured | Must be measured before any result is trusted; if events for delisted companies are missing, results are biased upward |
| Sector labels are not point-in-time GICS | Sector analyses use SIC-based labels and say so |
| No ready-made delisting returns | Terminal returns rely on reconstruction and stated assumptions |
| Benchmarks are fund proxies unless index series are bought | Benchmark returns are slightly understated, which flatters strategies marginally; the proxy's cost is known and reported |
| Model training on the analyst data is not clearly licensed | Phase 3 may need a different source or written permission |

These limits narrow the first research question; they do not prevent it. Whether analyst
upgrades and target changes were followed by abnormal returns between 2012 and today, by firm,
analyst, sector and regime, can be answered with the recommended sources.

## 3.8 Verification pilot before any bulk acquisition

Phase 1 begins with a small paid pilot on monthly billing, a few hundred securities, whose only
purpose is to test what this document reports (MER-GOV-003):

| Check | Passes when |
|---|---|
| Delisted coverage | A sample of known delisted companies is present with final prices, dates and reasons |
| As-traded reconstruction | Reversing split adjustments reproduces independently known as-traded prices |
| Identifier stability | A recycled ticker resolves to different securities by date |
| Analyst history start | A query before December 2011 shows whether the start is fixed or rolling |
| Time zone | Known events around the open and close settle the zone of the timestamps |
| Edit visibility | Re-downloading after a week shows what the "last updated" field captures |
| Survivorship in events | The share of delisted companies that have analyst events is measured |
| Consensus payload | A week of daily snapshots shows that changes are captured and what one pass costs in calls |
| Licence questions | Written answers received for the items below |

**Questions to put to vendors in writing before relying on the data:**

1. Massive: does the prohibition on training machine-learning models cover a private statistical
   prediction model used only by the subscriber? Are automated trading decisions based on the data
   covered by personal use? What does the free plan's range allow to be kept after cancellation?
   Is a base plan required in addition to the analyst dataset?
2. Massive or Benzinga: is the analyst-ratings history a fixed archive or a rolling window, and
   which time zone do the timestamps use?
3. Sharadar: confirmation that the Bundle on monthly billing counts toward the twelve paid
   periods, and which tables the prices-only plan includes.
4. The consensus-snapshot source: may daily snapshots be stored, and kept after cancellation?
5. The index owners, if index series are wanted: the terms for storing index levels privately.

## 3.9 What was not verified

| Item | Why | Consequence |
|---|---|---|
| Price, history depth and licence of Zacks tables on the data marketplace | The site renders in a browser only; an automated read of its internal interface was refused by this environment's access controls and was not pursued | The one plausible affordable institutional-grade consensus history remains an open inquiry for the user |
| Benzinga's direct terms | The vendor's pages refused automated access; only a reseller's business schedule was seen | Benzinga data is assessed under the reseller's terms only |
| FMP prices | Pricing pages refused automated access | FMP figures are indications |
| S&P and Nasdaq index licensing for private storage | Pages refused automated access or required a browser | The fund-proxy route is recommended; whether a fund's price history needs an index licence is an inference, not a sourced fact |
| S&P Capital IQ Estimates content | Pages unreadable | Statements rest on search summaries |
| Whether Norgate carries the Nasdaq total-return indices, and the start of its S&P 500 total-return series | Not found | Verify before buying it for benchmarks |
| Event counts for the analyst log | Not published | Storage estimate for events is a guess until the pilot |
| Current institutional contract terms on model training | No current template was read | Not relevant unless an institutional source is pursued |
