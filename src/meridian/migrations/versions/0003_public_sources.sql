-- =============================================================================
-- Meridian - migration 0003: tables of the Stage 2 public sources
-- (REQ-CHAT-20261209-003, ADR-000206)
--
-- * macro.series / macro.observation - economic time series (BLS now; FRED/ALFRED
--   and BEA when their keys exist). An observation row is what a provider said
--   about one period, for one vintage where the provider has vintages (ALFRED),
--   at one moment. Providers without vintages (BLS) get Meridian's own: a changed
--   value is a new row with its own observed_at, so revisions are kept.
-- * mkt.cot_report - CFTC Commitments of Traders, one row per report, contract
--   market and report date; the provider's numeric fields kept whole in jsonb.
-- * ref.figi_observation - what OpenFIGI answered for an identifier query at one
--   moment. Not the security master: a ticker is not an identity over time
--   (MER-DATA-006); the master is built from these observations later.
--
-- All three fact tables are append-only (MER-DATA-002/003). Ingestion skips a
-- row whose content equals the latest row for the same key, so re-fetching
-- unchanged data adds nothing and a change back to an earlier value is kept.
-- Times: observed_at = when Meridian received it; available_at = from when
-- research may use it, with its basis (published, estimated, observed).
-- =============================================================================

CREATE SCHEMA macro;

CREATE TABLE macro.series (
  series_id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider             text NOT NULL,
  source_series_id     text NOT NULL,
  title                text,
  frequency            text,
  units                text,
  seasonal_adjustment  text,
  licence_id           text NOT NULL,
  metadata             jsonb NOT NULL DEFAULT '{}'::jsonb,
  first_seen_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (provider, source_series_id)
);

CREATE TABLE macro.observation (
  observation_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  series_id        bigint NOT NULL REFERENCES macro.series,
  period_code      text NOT NULL,        -- the provider's period: 2026-M10, 2026-Q03, 2026-A01, 2026-10-01
  period_start     date NOT NULL,
  value            numeric,
  value_marker     text,                 -- what was sent instead of a number, e.g. '-'
  vintage_start    date,                 -- ALFRED realtime_start; NULL without provider vintages
  vintage_end      date,
  observed_at      timestamptz NOT NULL,
  available_at     timestamptz NOT NULL,
  available_basis  text NOT NULL CHECK (available_basis IN ('published', 'estimated', 'observed')),
  footnotes        jsonb NOT NULL DEFAULT '[]'::jsonb,
  content_hash     text NOT NULL,
  raw_address      text,
  job_id           text NOT NULL,
  recorded_at      timestamptz NOT NULL DEFAULT now(),
  CHECK (value IS NOT NULL OR value_marker IS NOT NULL)
);
CREATE INDEX observation_latest ON macro.observation
  (series_id, period_code, vintage_start, observation_id DESC);
CREATE INDEX observation_period ON macro.observation (series_id, period_start);

CREATE TABLE mkt.cot_report (
  cot_id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  report_type                text NOT NULL CHECK (report_type IN ('legacy', 'disaggregated', 'tff', 'cit')),
  variant                    text NOT NULL CHECK (variant IN ('futures_only', 'combined')),
  report_date                date NOT NULL,         -- positions as of this Tuesday's close
  contract_market_code       text NOT NULL,
  market_and_exchange_names  text,
  commodity_name             text,
  open_interest              numeric,
  positions                  jsonb NOT NULL,        -- every numeric field, under the provider's names
  attributes                 jsonb NOT NULL,        -- every other field
  observed_at                timestamptz NOT NULL,
  available_at               timestamptz NOT NULL,
  available_basis            text NOT NULL CHECK (available_basis IN ('published', 'estimated', 'observed')),
  content_hash               text NOT NULL,
  raw_address                text,
  job_id                     text NOT NULL,
  recorded_at                timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX cot_report_latest ON mkt.cot_report
  (report_type, variant, contract_market_code, report_date, cot_id DESC);
CREATE INDEX cot_report_date ON mkt.cot_report (report_type, variant, report_date);

CREATE TABLE ref.figi_observation (
  figi_observation_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  query_id_type         text NOT NULL,
  query_id_value        text NOT NULL,
  query_exch_code       text NOT NULL DEFAULT '',
  result_index          smallint NOT NULL,   -- position in the answer; -1 when nothing was found
  figi                  text,
  composite_figi        text,
  share_class_figi      text,
  ticker                text,
  exch_code             text,
  name                  text,
  security_type         text,
  security_type2        text,
  market_sector         text,
  security_description  text,
  warning               text,
  snapshot_hash         text NOT NULL,       -- of the whole answer to the query
  observed_at           timestamptz NOT NULL,
  raw_address           text,
  job_id                text NOT NULL,
  recorded_at           timestamptz NOT NULL DEFAULT now(),
  CHECK ((result_index >= 0 AND figi IS NOT NULL) OR (result_index = -1 AND figi IS NULL))
);
CREATE INDEX figi_observation_query ON ref.figi_observation
  (query_id_type, query_id_value, query_exch_code, figi_observation_id DESC);
CREATE INDEX figi_observation_figi ON ref.figi_observation (figi);
CREATE INDEX figi_observation_composite ON ref.figi_observation (composite_figi);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['macro.observation', 'mkt.cot_report', 'ref.figi_observation']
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
