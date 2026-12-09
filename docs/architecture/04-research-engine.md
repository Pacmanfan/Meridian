# 4. Research, Prediction and Backtesting Architecture

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers:** specification Part IV (sections 10–13) and section 39; supports section 45 items 1, 24 and 25
**Requirements:** MER-RES-001..011, MER-DATA-005, MER-ARCH-005 ([platform.md](../requirements/platform.md))

The research engine is the centre of gravity of Phases 2 and 3. It is a library of deterministic
functions over dataset snapshots, plus a runner that turns a declarative specification into an
experiment record. It has no dependency on any AI component: an agent can *request* an experiment
and *read* its result, and that is all (MER-ARCH-005).

## 4.1 Rules the engine is built on

1. **One door to the data.** All event and price access goes through `research.pit`, which
   requires a market time and a system time ([2.3](02-data-architecture.md)). There is no
   function that returns "the latest" value to research code.
2. **Experiments run on snapshots,** never on live tables. Same specification, same snapshot,
   same code version must give the same result hash.
3. **A specification is data.** An event study, a signal comparison and a backtest are each a
   validated document (a Pydantic model stored as JSON). The web form, the REST body, the MCP tool
   arguments and the SDK call all produce that same document, which is why the four interfaces
   cannot disagree.
4. **Every result states its own weaknesses.** The runner attaches a *data caveats* block
   computed from the snapshot — for example the share of events with date-only timestamps, the
   number of observations that used a delisting assumption, whether sector labels are truly
   point-in-time, and the first date the source covers. A reader, human or model, cannot receive
   the headline number without them (MER-RES-002, MER-GOV-004).

## 4.2 Event studies (Phase 2)

```mermaid
flowchart LR
  SPEC["Specification: event filter, horizons, benchmark, entry rule"] --> SEL["Select events visible at their own available-at"]
  SEL --> ENTRY["Assign entry session by the entry rule"]
  ENTRY --> RET["Forward total returns per horizon"]
  RET --> REL["Benchmark-relative and excess returns"]
  REL --> STAT["Statistics with clustered inference"]
  STAT --> REC["Experiment record: results, sample sizes, caveats"]
```

**Entry timing** is where look-ahead most often enters, so it is an explicit, recorded parameter
(MER-RES-003). With daily bars the default is:

| Event became available | Earliest entry |
|---|---|
| Before the open of session D | Open of D |
| During session D | Open of D+1 |
| After the close of D, or date-only | Open of D+1 |

A stricter variant enters at the close of the entry session; a study can report both. Intraday
entry is not simulated until intraday data exists.

**Returns.** Horizons are counted in trading sessions from the exchange calendar: 1, 5, 10, 21,
63, 126 and 252 by default, plus any custom list (MER-RES-009). Returns are total returns with
the dividend rule stated; delisted securities are followed to their end using the delisting rule
of [2.7](02-data-architecture.md), so a horizon that outlives the company is neither dropped nor
frozen at the last price.

**Outputs per group and horizon:** absolute, benchmark-relative and excess return; win rate; mean
and median; distribution quantiles; volatility; maximum adverse and favourable excursion over the
holding path; drawdown; a risk-adjusted ratio.

**Statistical reliability** is reported with every number, because analyst events cluster heavily
in time (earnings seasons, market shocks) and naive standard errors would overstate confidence:

* number of events, of distinct securities and of distinct event dates;
* standard errors clustered by event date, with a calendar-time portfolio estimate as a
  cross-check;
* block-bootstrap confidence intervals;
* a flag when horizons overlap enough to make observations dependent;
* an explicit `insufficient sample` verdict below a configured threshold, instead of a number.

**Filters** follow the specification: sector, industry, market capitalization (computed
point-in-time from price and shares, never today's value), security, analyst, firm, rating-change
magnitude, revision magnitude, target change, number of analysts, market regime, date range and
event combinations within a window (for example an upgrade with an upward EPS revision inside ten
sessions).

**Analyst performance** is itself point-in-time: an analyst's track record on date T uses only
recommendations whose outcome horizon had fully elapsed by T. Using an analyst's whole-sample
accuracy to weight their early calls is a common and severe look-ahead error; the accessor
prevents it by construction.

## 4.3 Signal discovery without fooling ourselves

The specification asks that multiple testing, data snooping, overfitting, correlated features,
information decay and regime dependence be addressed explicitly (MER-RES-004). The engine does
that with mechanisms, not advice:

| Risk | Mechanism |
|---|---|
| Multiple testing | A **trial registry**: every experiment belongs to a named family and is recorded even when abandoned. Reported significance is adjusted for the number of trials in the family (false-discovery-rate control for exploration; family-wise control for a confirmatory claim) |
| Data snooping | A **locked holdout**: exploration snapshots end at a cut-off date. Data after it can be read only by an experiment of kind *confirmatory*, linked to a hypothesis written beforehand. Each such look is counted and shown, because a holdout consulted repeatedly is no longer a holdout |
| Overfitting | Walk-forward evaluation with an embargo at least as long as the label horizon; strategy performance is reported with a statistic deflated for the number of variants tried |
| Correlated features | Signals are tested for incremental information against a baseline that already contains the others, and feature clusters are reported; a combination must beat its best member out of sample to count |
| Information decay | Every study produces the full horizon curve, not one chosen horizon |
| Regime dependence | Regime labels are computed from past data only, and results are broken down by regime and by calendar year |

A rejected hypothesis is kept with its evidence (MER-RES-011). The knowledge that something did
not work is the cheapest protection against testing it again under a new name.

## 4.4 Prediction engine (Phase 3)

**Features are point-in-time functions.** A feature is a pure function of a security and a time
that reads only through `research.pit`. The same function computes it for training, for a
backtest and for a live prediction, so there is no second implementation to drift.

**Models are versioned artifacts.** A model version records its training snapshot, feature list
with code hash, target definition and horizon, hyperparameters, code version, evaluation results
and the file hash of the fitted object. Transparent models come first — logistic and linear
regression per signal family — and a tree ensemble is admitted only when it beats them out of
sample by a margin that survives the adjustments of 4.3.

**A prediction is a record with all the fields of MER-RES-007.** Three quantities are stored and
displayed separately because they answer different questions:

| Quantity | Meaning | Source |
|---|---|---|
| Probability of positive return | The model's calibrated estimate for this case | Model output after calibration |
| Expected return | The model's estimate of magnitude | A separate regression or the conditional mean |
| Historical frequency | How often comparable past cases were positive, with their count | Counted from history; no model involved |

**Calibration is measured, then tracked.** Reliability curves, the Brier score and expected
calibration error are computed out of fold at training time. After deployment every prediction's
outcome is recorded when its horizon elapses, so the live reliability curve can be compared with
the training one — the first degradation signal of section 39.

**Nothing changes silently.** The prediction service loads only a model version marked active.
Activating or retiring a version is an audited operation that requires the Operate level and the
user's approval; there is no automatic retraining in production (MER-RES-008).

## 4.5 Backtesting (Phase 3)

The simulator is event-driven over daily sessions. At each decision point the strategy receives
only what `research.pit` returns for that moment; orders created then are filled by an execution
model at the next eligible price.

| Concern | Treatment |
|---|---|
| Execution timing | Decision time and fill time are separate fields; a fill can never precede its signal (MER-RES-003) |
| Costs | Commission schedule; half-spread from quotes where available, otherwise from a stated liquidity-bucket model; slippage and impact as a function of order size relative to volume |
| Liquidity | A cap on participation in daily volume; orders beyond it are partially filled or rejected, never assumed |
| Corporate actions | Splits adjust holdings; dividends follow the stated rule; a delisting pays out under [2.7](02-data-architecture.md) |
| Portfolio rules | Position sizing, maximum positions, sector and concentration limits — the same rule objects the live risk engine will use |
| Validation design | Walk-forward with expanding or rolling windows, purged and embargoed; independent holdout as in 4.3 |

**Reported:** CAGR, total return, alpha, Sharpe and Sortino ratios, maximum drawdown, win rate,
profit factor, turnover, exposure, regime results — and a **calendar-year table against each of
the three benchmarks** with an explicit answer to "did it beat the benchmark in every year?"
(MER-RES-006). Benchmarks use the same period and the same dividend treatment as the strategy
(MER-RES-005).

**The simulator is tested like financial code:** known-answer tests on synthetic price paths; a
*look-ahead canary* that injects an event dated in the future and requires results not to move; a
survivorship test that requires delisted names to appear in the tradable universe; and, from
Phase 5, the same accounting code as paper trading, so a strategy's backtest and its paper run
can be reconciled line by line.

## 4.6 Strategy lifecycle (Phase 3 onward)

A strategy version is an immutable document: signal definitions, entry and exit conditions,
holding period, sizing, risk constraints, benchmark, and the model versions it uses. Promotion
moves a version through the stages of MER-RES-010, each with required evidence:

| Stage | Evidence required | Who promotes |
|---|---|---|
| Research | A hypothesis and at least one experiment | Anyone with Research |
| Backtested | A full backtest on an exploration snapshot with costs | Research |
| Out-of-sample validated | A confirmatory run on the locked holdout, adjusted for trials | The user |
| Paper trading | A minimum observation period with reconciliation against the backtest | The user |
| Approved for live | Paper results within stated tolerance of expectation; risk limits configured | The user, explicitly, per strategy |

Changing anything creates a new version that starts again at the stage its evidence supports.
Degradation monitoring (section 39) compares live or paper behaviour with the approved version's
expectation and raises alerts; it never edits the strategy.

## 4.7 What the first research phase can and cannot answer

Phase 2 exists to answer one question: *does analyst upgrade information provide a measurable
predictive advantage, and under what conditions?* The honest scope depends on the data that can
be licensed ([3. Data providers](03-data-providers.md)):

* Rating and price-target **events** appear obtainable from roughly 2012. That is about fourteen
  years and covers several market regimes, but not the 2000–2002 or 2008 periods.
* **Individual estimate revisions and point-in-time consensus history** do not appear obtainable
  at low cost. Questions that combine upgrades with estimate revisions can therefore be answered
  historically only with coarse substitutes, and properly only from the date Meridian starts
  collecting consensus snapshots itself.

The engine reports these limits in the caveats block of every affected result.
