-- =============================================================================
-- Meridian - migration 0004: SEC EDGAR company data
-- (REQ-CHAT-20261209-004, ADR-000207)
--
-- * edgar.company_observation - what the submissions API said about a filer
--   (name, tickers, exchanges, industry, fiscal year end) at one moment.
-- * edgar.filing - one row per filer and accession number: form, filing date,
--   period of report and the EDGAR acceptance time (UTC), which is when the
--   filing became public and the point-in-time anchor for everything in it.
-- * edgar.fact - XBRL facts of the company-facts API: one row per filer,
--   concept, unit, period, accession number (and rank, when one filing gives one
--   fact several values). Every filing that reports a period adds its own row,
--   so originally reported values and restatements are both kept.
--   available_at = the acceptance time of the filing (basis published) or, when
--   it is not known, 22:00 US Eastern of the filing date, EDGAR's latest
--   acceptance time for that date (basis estimated).
-- * edgar.concept - labels and descriptions of XBRL concepts (descriptive).
--
-- The fact tables are append-only (MER-DATA-002/003) and, as in 0003, a row is
-- added only when its content differs from the latest row for its key.
-- =============================================================================

CREATE SCHEMA edgar;

CREATE TABLE edgar.company_observation (
  company_observation_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cik                     integer NOT NULL CHECK (cik > 0),
  name                    text,
  entity_type             text,
  sic                     text,
  sic_description         text,
  category                text,
  fiscal_year_end         text,                 -- MMDD as EDGAR gives it
  state_of_incorporation  text,
  tickers                 jsonb NOT NULL DEFAULT '[]',
  exchanges               jsonb NOT NULL DEFAULT '[]',
  former_names            jsonb NOT NULL DEFAULT '[]',
  content_hash            text NOT NULL,
  observed_at             timestamptz NOT NULL,
  raw_address             text,
  job_id                  text NOT NULL,
  recorded_at             timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX company_observation_latest ON edgar.company_observation (cik, company_observation_id DESC);
CREATE INDEX company_observation_tickers ON edgar.company_observation USING gin (tickers);

CREATE TABLE edgar.filing (
  filing_id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cik                     integer NOT NULL CHECK (cik > 0),
  accession_number        text NOT NULL CHECK (accession_number ~ '^[0-9]{10}-[0-9]{2}-[0-9]{6}$'),
  form                    text NOT NULL,
  filing_date             date NOT NULL,
  report_date             date,
  accepted_at             timestamptz,
  act                     text,
  file_number             text,
  film_number             text,
  items                   text,
  size_bytes              bigint,
  is_xbrl                 boolean,
  is_inline_xbrl          boolean,
  primary_document        text,
  primary_doc_description text,
  content_hash            text NOT NULL,
  observed_at             timestamptz NOT NULL,
  raw_address             text,
  job_id                  text NOT NULL,
  recorded_at             timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX filing_latest ON edgar.filing (cik, accession_number, filing_id DESC);
CREATE INDEX filing_by_date ON edgar.filing (cik, filing_date DESC);
CREATE INDEX filing_accession ON edgar.filing (accession_number);

CREATE TABLE edgar.fact (
  fact_id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cik                     integer NOT NULL CHECK (cik > 0),
  taxonomy                text NOT NULL,
  tag                     text NOT NULL,
  unit                    text NOT NULL,
  period_start            date,                 -- duration facts only
  period_end              date NOT NULL,
  accession_number        text NOT NULL,
  value_rank              smallint NOT NULL DEFAULT 0,  -- >0 only when one filing gives several values
  value                   numeric NOT NULL,
  fiscal_year             integer,              -- of the filing, not of the fact
  fiscal_period           text,
  form                    text,
  filed                   date NOT NULL,
  available_at            timestamptz NOT NULL,
  available_basis         text NOT NULL CHECK (available_basis IN ('published', 'estimated', 'observed')),
  content_hash            text NOT NULL,
  observed_at             timestamptz NOT NULL,
  raw_address             text,
  job_id                  text NOT NULL,
  recorded_at             timestamptz NOT NULL DEFAULT now(),
  CHECK (period_start IS NULL OR period_start <= period_end)
);
CREATE INDEX fact_latest ON edgar.fact
  (cik, taxonomy, tag, unit, period_end, period_start, accession_number, value_rank, fact_id DESC);
CREATE INDEX fact_concept ON edgar.fact (taxonomy, tag, unit, period_end);

CREATE TABLE edgar.concept (
  taxonomy                text NOT NULL,
  tag                     text NOT NULL,
  label                   text,
  description             text,
  first_seen_at           timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (taxonomy, tag)
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['edgar.company_observation', 'edgar.filing', 'edgar.fact']
  LOOP
    EXECUTE format(
      'CREATE TRIGGER append_only_row BEFORE UPDATE OR DELETE ON %s
         FOR EACH ROW EXECUTE FUNCTION util.forbid_change()', t);
    EXECUTE format(
      'CREATE TRIGGER append_only_truncate BEFORE TRUNCATE ON %s
         FOR EACH STATEMENT EXECUTE FUNCTION util.forbid_change()', t);
  END LOOP;
END
$$;
