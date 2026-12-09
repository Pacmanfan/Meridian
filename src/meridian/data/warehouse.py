"""Normalized public data in PostgreSQL (migration 0003, ADR-000206).

Adapters hand normalized rows to a :class:`Warehouse`; it adds what is new and
returns how many rows it added. Tables are append-only. A row is skipped when
its content equals the latest row already stored for the same key, so
re-fetching unchanged data adds nothing, while a revision — including a change
back to an earlier value — becomes a new row with its own ``observed_at``.

What counts as content: an observation's value, marker, vintage end and
footnotes (not its ``available_at``, which for BLS is the moment Meridian
looked); a COT report's positions, attributes and estimated release time, so a
corrected release estimate is kept as a new row too.

Everything here runs as Meridian's application role. Nothing here is specific
to one vendor.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Iterable, Protocol

from meridian.platform.database import Database


def content_hash(content: object) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":"),
                                     default=_json_default).encode()).hexdigest()


def _json_default(value: object):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


def json_number(value: Decimal) -> int | float | str:
    """A Decimal for a jsonb document without loss: integral values become int;
    others become the float whose shortest form is the same decimal (true for up
    to 15 significant digits); anything longer stays a string."""
    if value == value.to_integral_value():
        return int(value)
    if len(value.as_tuple().digits) <= 15:
        return float(value)
    return str(value)


class Warehouse(Protocol):
    def ensure_series(self, provider: str, source_series_id: str, licence_id: str,
                      title: str | None = None, frequency: str | None = None, units: str | None = None,
                      seasonal_adjustment: str | None = None, metadata: dict | None = None) -> int: ...

    def add_observations(self, series_id: int, rows: Iterable[dict], *, observed_at: str,
                         job_id: str, raw_address: str | None) -> int: ...

    def add_cot_reports(self, rows: Iterable[dict], *, observed_at: str, job_id: str,
                        raw_address: str | None) -> int: ...

    def add_figi_answer(self, query: dict, results: list[dict], warning: str | None, *,
                        observed_at: str, job_id: str, raw_address: str | None) -> int: ...

    def latest_cot_date(self, report_type: str, variant: str) -> date | None: ...

    def add_company_observation(self, record: dict, *, observed_at: str, job_id: str,
                                raw_address: str | None) -> int: ...

    def add_filings(self, rows: Iterable[dict], *, observed_at: str, job_id: str,
                    raw_address: str | None) -> int: ...

    def add_facts(self, rows: Iterable[dict], *, observed_at: str, job_id: str,
                  raw_address: str | None) -> int: ...

    def add_concepts(self, rows: Iterable[dict]) -> int: ...

    def filing_acceptance(self, cik: int) -> dict[str, str]: ...


_OBSERVATION_INSERT = """
INSERT INTO macro.observation (series_id, period_code, period_start, value, value_marker, vintage_start,
  vintage_end, observed_at, available_at, available_basis, footnotes, content_hash, raw_address, job_id)
SELECT %(series_id)s, %(period_code)s, %(period_start)s::date, %(value)s::numeric, %(value_marker)s::text,
  %(vintage_start)s::date, %(vintage_end)s::date, %(observed_at)s::timestamptz, %(available_at)s::timestamptz,
  %(available_basis)s, %(footnotes)s::jsonb, %(content_hash)s, %(raw_address)s::text, %(job_id)s
WHERE (SELECT o.content_hash FROM macro.observation o
        WHERE o.series_id = %(series_id)s AND o.period_code = %(period_code)s
          AND o.vintage_start IS NOT DISTINCT FROM %(vintage_start)s::date
        ORDER BY o.observation_id DESC LIMIT 1) IS DISTINCT FROM %(content_hash)s
"""

_COT_INSERT = """
INSERT INTO mkt.cot_report (report_type, variant, report_date, contract_market_code, market_and_exchange_names,
  commodity_name, open_interest, positions, attributes, observed_at, available_at, available_basis,
  content_hash, raw_address, job_id)
SELECT %(report_type)s, %(variant)s, %(report_date)s::date, %(contract_market_code)s,
  %(market_and_exchange_names)s::text, %(commodity_name)s::text, %(open_interest)s::numeric,
  %(positions)s::jsonb, %(attributes)s::jsonb, %(observed_at)s::timestamptz, %(available_at)s::timestamptz,
  %(available_basis)s, %(content_hash)s, %(raw_address)s::text, %(job_id)s
WHERE (SELECT c.content_hash FROM mkt.cot_report c
        WHERE c.report_type = %(report_type)s AND c.variant = %(variant)s
          AND c.contract_market_code = %(contract_market_code)s AND c.report_date = %(report_date)s::date
        ORDER BY c.cot_id DESC LIMIT 1) IS DISTINCT FROM %(content_hash)s
"""

_FIGI_LATEST = """
SELECT snapshot_hash FROM ref.figi_observation
 WHERE query_id_type = %s AND query_id_value = %s AND query_exch_code = %s
 ORDER BY figi_observation_id DESC LIMIT 1
"""

_FIGI_INSERT = """
INSERT INTO ref.figi_observation (query_id_type, query_id_value, query_exch_code, result_index, figi,
  composite_figi, share_class_figi, ticker, exch_code, name, security_type, security_type2, market_sector,
  security_description, warning, snapshot_hash, observed_at, raw_address, job_id)
VALUES (%(query_id_type)s, %(query_id_value)s, %(query_exch_code)s, %(result_index)s, %(figi)s,
  %(composite_figi)s, %(share_class_figi)s, %(ticker)s, %(exch_code)s, %(name)s, %(security_type)s,
  %(security_type2)s, %(market_sector)s, %(security_description)s, %(warning)s, %(snapshot_hash)s,
  %(observed_at)s, %(raw_address)s, %(job_id)s)
"""

_COMPANY_INSERT = """
INSERT INTO edgar.company_observation (cik, name, entity_type, sic, sic_description, category, fiscal_year_end,
  state_of_incorporation, tickers, exchanges, former_names, content_hash, observed_at, raw_address, job_id)
SELECT %(cik)s, %(name)s::text, %(entity_type)s::text, %(sic)s::text, %(sic_description)s::text,
  %(category)s::text, %(fiscal_year_end)s::text, %(state_of_incorporation)s::text, %(tickers)s::jsonb,
  %(exchanges)s::jsonb, %(former_names)s::jsonb, %(content_hash)s, %(observed_at)s::timestamptz,
  %(raw_address)s::text, %(job_id)s
WHERE (SELECT c.content_hash FROM edgar.company_observation c WHERE c.cik = %(cik)s
        ORDER BY c.company_observation_id DESC LIMIT 1) IS DISTINCT FROM %(content_hash)s
"""

_FILING_INSERT = """
INSERT INTO edgar.filing (cik, accession_number, form, filing_date, report_date, accepted_at, act, file_number,
  film_number, items, size_bytes, is_xbrl, is_inline_xbrl, primary_document, primary_doc_description,
  content_hash, observed_at, raw_address, job_id)
SELECT %(cik)s, %(accession_number)s, %(form)s, %(filing_date)s::date, %(report_date)s::date,
  %(accepted_at)s::timestamptz, %(act)s::text, %(file_number)s::text, %(film_number)s::text, %(items)s::text,
  %(size_bytes)s::bigint, %(is_xbrl)s::boolean, %(is_inline_xbrl)s::boolean, %(primary_document)s::text,
  %(primary_doc_description)s::text, %(content_hash)s, %(observed_at)s::timestamptz, %(raw_address)s::text,
  %(job_id)s
WHERE (SELECT f.content_hash FROM edgar.filing f
        WHERE f.cik = %(cik)s AND f.accession_number = %(accession_number)s
        ORDER BY f.filing_id DESC LIMIT 1) IS DISTINCT FROM %(content_hash)s
"""

_FACT_INSERT = """
INSERT INTO edgar.fact (cik, taxonomy, tag, unit, period_start, period_end, accession_number, value_rank, value,
  fiscal_year, fiscal_period, form, filed, available_at, available_basis, content_hash, observed_at, raw_address,
  job_id)
SELECT %(cik)s, %(taxonomy)s, %(tag)s, %(unit)s, %(period_start)s::date, %(period_end)s::date,
  %(accession_number)s, %(value_rank)s, %(value)s::numeric, %(fiscal_year)s::integer, %(fiscal_period)s::text,
  %(form)s::text, %(filed)s::date, %(available_at)s::timestamptz, %(available_basis)s, %(content_hash)s,
  %(observed_at)s::timestamptz, %(raw_address)s::text, %(job_id)s
WHERE (SELECT x.content_hash FROM edgar.fact x
        WHERE x.cik = %(cik)s AND x.taxonomy = %(taxonomy)s AND x.tag = %(tag)s AND x.unit = %(unit)s
          AND x.period_end = %(period_end)s::date
          AND x.period_start IS NOT DISTINCT FROM %(period_start)s::date
          AND x.accession_number = %(accession_number)s AND x.value_rank = %(value_rank)s
        ORDER BY x.fact_id DESC LIMIT 1) IS DISTINCT FROM %(content_hash)s
"""

_FACT_CONTENT = ("value", "fiscal_year", "fiscal_period", "form", "filed", "available_at", "available_basis")
_FILING_FIELDS = ("cik", "accession_number", "form", "filing_date", "report_date", "accepted_at", "act",
                  "file_number", "film_number", "items", "size_bytes", "is_xbrl", "is_inline_xbrl",
                  "primary_document", "primary_doc_description")
_COMPANY_FIELDS = ("cik", "name", "entity_type", "sic", "sic_description", "category", "fiscal_year_end",
                   "state_of_incorporation")

FIGI_FIELDS = ("figi", "composite_figi", "share_class_figi", "ticker", "exch_code", "name", "security_type",
               "security_type2", "market_sector", "security_description")


class PostgresWarehouse:
    def __init__(self, database: Database) -> None:
        self._db = database

    def _connect(self):
        return self._db.connect("app")

    # -- writes ---------------------------------------------------------------------

    def ensure_series(self, provider, source_series_id, licence_id, title=None, frequency=None, units=None,
                      seasonal_adjustment=None, metadata=None) -> int:
        from psycopg.types.json import Jsonb

        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO macro.series (provider, source_series_id, licence_id, title, frequency, units,
                                             seasonal_adjustment, metadata)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (provider, source_series_id) DO UPDATE SET
                     licence_id = EXCLUDED.licence_id,
                     title = coalesce(EXCLUDED.title, macro.series.title),
                     frequency = coalesce(EXCLUDED.frequency, macro.series.frequency),
                     units = coalesce(EXCLUDED.units, macro.series.units),
                     seasonal_adjustment = coalesce(EXCLUDED.seasonal_adjustment, macro.series.seasonal_adjustment),
                     metadata = macro.series.metadata || EXCLUDED.metadata
                   RETURNING series_id""",
                (provider, source_series_id, licence_id, title, frequency, units, seasonal_adjustment,
                 Jsonb(metadata or {}))).fetchone()
            return int(row[0])

    def add_observations(self, series_id, rows, *, observed_at, job_id, raw_address) -> int:
        from psycopg.types.json import Jsonb

        params = []
        for row in rows:
            content = {k: row.get(k) for k in ("value", "value_marker", "vintage_end", "footnotes")}
            params.append({**{k: row.get(k) for k in ("period_code", "period_start", "value", "value_marker",
                                                     "vintage_start", "vintage_end", "available_at",
                                                     "available_basis")},
                           "series_id": series_id, "footnotes": Jsonb(row.get("footnotes") or []),
                           "content_hash": content_hash(content), "observed_at": observed_at,
                           "raw_address": raw_address, "job_id": job_id})
        return self._insert(_OBSERVATION_INSERT, params)

    def add_cot_reports(self, rows, *, observed_at, job_id, raw_address) -> int:
        from psycopg.types.json import Jsonb

        params = []
        for row in rows:
            positions = {k: json_number(v) for k, v in row["positions"].items()}
            params.append({**{k: row.get(k) for k in ("report_type", "variant", "report_date",
                                                     "contract_market_code", "market_and_exchange_names",
                                                     "commodity_name", "open_interest", "available_at",
                                                     "available_basis")},
                           "positions": Jsonb(positions), "attributes": Jsonb(row["attributes"]),
                           "content_hash": content_hash({"p": positions, "a": row["attributes"],
                                                         "t": [row.get("available_at"), row.get("available_basis")]}),
                           "observed_at": observed_at, "raw_address": raw_address, "job_id": job_id})
        return self._insert(_COT_INSERT, params)

    def add_figi_answer(self, query, results, warning, *, observed_at, job_id, raw_address) -> int:
        snapshot = content_hash({"results": results, "warning": warning})
        key = (query["id_type"], query["id_value"], query.get("exch_code") or "")
        base = {"query_id_type": key[0], "query_id_value": key[1], "query_exch_code": key[2],
                "snapshot_hash": snapshot, "observed_at": observed_at, "raw_address": raw_address,
                "job_id": job_id, "warning": warning}
        if results:
            params = [{**base, "result_index": i, **{f: r.get(f) for f in FIGI_FIELDS}}
                      for i, r in enumerate(results)]
        else:
            params = [{**base, "result_index": -1, **{f: None for f in FIGI_FIELDS}}]
        with self._connect() as conn:
            with conn.transaction():
                latest = conn.execute(_FIGI_LATEST, key).fetchone()
                if latest and latest[0] == snapshot:
                    return 0
                with conn.cursor() as cur:
                    cur.executemany(_FIGI_INSERT, params)
        return len(params)

    def add_company_observation(self, record, *, observed_at, job_id, raw_address) -> int:
        from psycopg.types.json import Jsonb

        lists = {k: record.get(k) or [] for k in ("tickers", "exchanges", "former_names")}
        content = {**{k: record.get(k) for k in _COMPANY_FIELDS}, **lists}
        params = {**{k: record.get(k) for k in _COMPANY_FIELDS}, **{k: Jsonb(v) for k, v in lists.items()},
                  "content_hash": content_hash(content), "observed_at": observed_at, "raw_address": raw_address,
                  "job_id": job_id}
        return self._insert(_COMPANY_INSERT, [params])

    def add_filings(self, rows, *, observed_at, job_id, raw_address) -> int:
        params = []
        for row in rows:
            fields = {k: row.get(k) for k in _FILING_FIELDS}
            params.append({**fields, "content_hash": content_hash(fields), "observed_at": observed_at,
                           "raw_address": raw_address, "job_id": job_id})
        return self._insert(_FILING_INSERT, params)

    def add_facts(self, rows, *, observed_at, job_id, raw_address) -> int:
        params = []
        for row in rows:
            params.append({**row, "content_hash": content_hash({k: row.get(k) for k in _FACT_CONTENT}),
                           "observed_at": observed_at, "raw_address": raw_address, "job_id": job_id})
        return self._insert(_FACT_INSERT, params)

    def add_concepts(self, rows) -> int:
        params = [{k: row.get(k) for k in ("taxonomy", "tag", "label", "description")} for row in rows]
        return self._insert(
            """INSERT INTO edgar.concept (taxonomy, tag, label, description)
               VALUES (%(taxonomy)s, %(tag)s, %(label)s, %(description)s)
               ON CONFLICT (taxonomy, tag) DO UPDATE SET label = EXCLUDED.label, description = EXCLUDED.description
               WHERE (edgar.concept.label, edgar.concept.description)
                     IS DISTINCT FROM (EXCLUDED.label, EXCLUDED.description)""", params)

    def filing_acceptance(self, cik: int) -> dict[str, str]:
        """Accession number -> acceptance time (ISO, UTC) of the filer's stored filings."""
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT DISTINCT ON (accession_number) accession_number, accepted_at FROM edgar.filing
                    WHERE cik = %s ORDER BY accession_number, filing_id DESC""", (cik,)).fetchall()
        return {accn: accepted.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                for accn, accepted in rows if accepted is not None}

    def _insert(self, sql: str, params: list[dict]) -> int:
        if not params:
            return 0
        with self._connect() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.executemany(sql, params)
                    return max(cur.rowcount, 0)

    # -- reads ----------------------------------------------------------------------

    def latest_cot_date(self, report_type, variant):
        with self._connect() as conn:
            return conn.execute("SELECT max(report_date) FROM mkt.cot_report WHERE report_type = %s "
                                "AND variant = %s", (report_type, variant)).fetchone()[0]

    def series_observations(self, provider: str, source_series_id: str, limit: int = 24) -> dict | None:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            series = conn.execute(
                "SELECT series_id, provider, source_series_id, title, frequency, units, seasonal_adjustment, "
                "licence_id FROM macro.series WHERE provider = %s AND source_series_id = %s",
                (provider, source_series_id)).fetchone()
            if series is None:
                return None
            rows = conn.execute(
                """SELECT period_code, period_start, value, value_marker, vintage_start, observed_at,
                          available_at, available_basis, versions
                     FROM (SELECT DISTINCT ON (period_code, vintage_start) period_code, period_start, value,
                                  value_marker, vintage_start, observed_at, available_at, available_basis,
                                  count(*) OVER (PARTITION BY period_code, vintage_start) AS versions
                             FROM macro.observation WHERE series_id = %s
                            ORDER BY period_code, vintage_start, observation_id DESC) latest
                    ORDER BY period_start DESC, vintage_start DESC NULLS LAST LIMIT %s""",
                (series["series_id"], limit)).fetchall()
        return {**series, "observations": rows}

    def cot_markets(self, report_type: str, variant: str, search: str | None = None, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            return conn.execute(
                """SELECT contract_market_code, max(market_and_exchange_names) AS market,
                          max(report_date) AS latest_report, count(DISTINCT report_date) AS reports
                     FROM mkt.cot_report
                    WHERE report_type = %s AND variant = %s
                      AND (%s::text IS NULL OR market_and_exchange_names ILIKE '%%' || %s::text || '%%')
                    GROUP BY contract_market_code ORDER BY market LIMIT %s""",
                (report_type, variant, search, search, limit)).fetchall()

    def cot_reports(self, report_type: str, variant: str, contract_market_code: str, limit: int = 12) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            return conn.execute(
                """SELECT DISTINCT ON (report_date) report_date, market_and_exchange_names, open_interest,
                          positions, available_at, available_basis, observed_at
                     FROM mkt.cot_report
                    WHERE report_type = %s AND variant = %s AND contract_market_code = %s
                    ORDER BY report_date DESC, cot_id DESC LIMIT %s""",
                (report_type, variant, contract_market_code, limit)).fetchall()

    def figi_answer(self, id_type: str, id_value: str, exch_code: str = "") -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            latest = conn.execute(_FIGI_LATEST, (id_type, id_value, exch_code)).fetchone()
            if latest is None:
                return []
            return conn.execute(
                "SELECT result_index, " + ", ".join(FIGI_FIELDS) + ", warning, observed_at "
                "FROM ref.figi_observation WHERE query_id_type = %s AND query_id_value = %s "
                "AND query_exch_code = %s AND snapshot_hash = %s ORDER BY result_index",
                (id_type, id_value, exch_code, latest["snapshot_hash"])).fetchall()

    def sec_company(self, identifier: str) -> dict | None:
        """The latest stored observation of a filer, by CIK or by a ticker it lists."""
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            if identifier.isdigit():
                where, arg = "cik = %s", int(identifier)
            else:
                where = "cik IN (SELECT cik FROM edgar.company_observation WHERE tickers @> %s::jsonb)"
                arg = json.dumps([identifier.upper()])
            return conn.execute(
                f"""SELECT DISTINCT ON (cik) cik, name, tickers, exchanges, sic, sic_description, category,
                           fiscal_year_end, observed_at
                      FROM edgar.company_observation WHERE {where}
                     ORDER BY cik, company_observation_id DESC LIMIT 1""", (arg,)).fetchone()

    def sec_filings(self, cik: int, form: str | None = None, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            return conn.execute(
                """SELECT * FROM (SELECT DISTINCT ON (accession_number) accession_number, form, filing_date,
                                         report_date, accepted_at, primary_document, primary_doc_description
                                    FROM edgar.filing WHERE cik = %s AND (%s::text IS NULL OR form = %s::text)
                                   ORDER BY accession_number, filing_id DESC) latest
                    ORDER BY filing_date DESC, accepted_at DESC NULLS LAST LIMIT %s""",
                (cik, form, form, limit)).fetchall()

    def sec_facts(self, cik: int, taxonomy: str, tag: str, unit: str, as_of: str | None = None,
                  limit: int = 20) -> list[dict]:
        """Per period of one concept: the value known at ``as_of`` (default: now),
        the value first reported, and how many filings reported the period."""
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            return conn.execute(
                """WITH known AS (
                     SELECT DISTINCT ON (period_start, period_end, accession_number, value_rank) *
                       FROM edgar.fact
                      WHERE cik = %(cik)s AND taxonomy = %(taxonomy)s AND tag = %(tag)s AND unit = %(unit)s
                        AND (%(as_of)s::timestamptz IS NULL OR available_at <= %(as_of)s::timestamptz)
                      ORDER BY period_start, period_end, accession_number, value_rank, fact_id DESC),
                   ranked AS (
                     SELECT known.*,
                            row_number() OVER (PARTITION BY period_start, period_end
                                               ORDER BY available_at DESC, accession_number DESC, value_rank) AS newest,
                            first_value(value) OVER (PARTITION BY period_start, period_end
                                                     ORDER BY available_at, accession_number, value_rank) AS first_reported
                       FROM known),
                   counted AS (
                     SELECT period_start, period_end, count(DISTINCT accession_number) AS reports
                       FROM known GROUP BY period_start, period_end)
                   SELECT r.period_start, r.period_end, r.value, r.first_reported, c.reports, r.form, r.fiscal_year,
                          r.fiscal_period, r.accession_number, r.filed, r.available_at, r.available_basis
                     FROM ranked r
                     JOIN counted c ON c.period_end = r.period_end
                                   AND c.period_start IS NOT DISTINCT FROM r.period_start
                    WHERE r.newest = 1
                    ORDER BY r.period_end DESC, r.period_start DESC NULLS LAST LIMIT %(limit)s""",
                {"cik": cik, "taxonomy": taxonomy, "tag": tag, "unit": unit, "as_of": as_of,
                 "limit": limit}).fetchall()

    def summary(self) -> dict:
        with self._connect() as conn:
            conn.row_factory = _dict_rows()
            return conn.execute(
                """SELECT (SELECT count(*) FROM macro.series) AS series,
                          (SELECT count(*) FROM macro.observation) AS observations,
                          (SELECT count(*) FROM mkt.cot_report) AS cot_rows,
                          (SELECT count(DISTINCT contract_market_code) FROM mkt.cot_report) AS cot_markets,
                          (SELECT min(report_date) FROM mkt.cot_report) AS cot_first,
                          (SELECT max(report_date) FROM mkt.cot_report) AS cot_last,
                          (SELECT count(*) FROM ref.figi_observation) AS figi_rows,
                          (SELECT count(DISTINCT cik) FROM edgar.company_observation) AS sec_companies,
                          (SELECT count(*) FROM edgar.filing) AS sec_filings,
                          (SELECT count(*) FROM edgar.fact) AS sec_facts""").fetchone()


def _dict_rows():
    from psycopg.rows import dict_row

    return dict_row
