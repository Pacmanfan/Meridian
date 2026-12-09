-- =============================================================================
-- Meridian - initial database schema
--
-- Status : ADOPTED 2026-12-09 as migration 0001 (REQ-CHAT-20261209-002, ADR-000205):
--          src/meridian/migrations/versions/0001_initial_schema.sql is this DDL without
--          its BEGIN/COMMIT and is now the authority. This file is the Phase 0 proposal
--          (REQ-CHAT-20261208-001, WORK-000001), kept for reference with its smoke test.
-- Scope  : Phases 0.5 to 2 only - access control and audit, jobs and events,
--          ingestion, security master, market data, information events, research
--          records. Prediction, strategy, AI and trading tables are specified at
--          entity level in docs/architecture/ and get their DDL in their phase.
-- Target : PostgreSQL 16 or newer (validated on PostgreSQL 18).
-- Design : docs/architecture/02-data-architecture.md
--
-- Conventions
--   * Three source timestamps on every information event (MER-DATA-001):
--       event_time   - when the change happened at its source
--       published_at - when it became publicly available
--       observed_at  - when Meridian received it
--     plus available_at, the time from which research may use the row, derived
--     from the three by a named, versioned rule.
--   * recorded_at is system time: when this row was stored. Together with
--     available_at it gives the two axes of every as-of query (MER-DATA-005).
--   * Fact tables are append-only (MER-DATA-002/003); a trigger rejects UPDATE,
--     DELETE and TRUNCATE. A correction is a new row that points at the old one.
--   * Reference interval tables are bitemporal: valid_from/valid_to is real-world
--     validity, recorded_at/retired_at is what Meridian believed and when. The
--     only permitted update is setting retired_at once.
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS btree_gist;   -- for the listing exclusion constraint

CREATE SCHEMA util;
CREATE SCHEMA sec;
CREATE SCHEMA ops;
CREATE SCHEMA ingest;
CREATE SCHEMA ref;
CREATE SCHEMA mkt;
CREATE SCHEMA evt;
CREATE SCHEMA research;

-- -----------------------------------------------------------------------------
-- util: immutability guards
-- -----------------------------------------------------------------------------

CREATE FUNCTION util.forbid_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% on %.% is not allowed: the table is append-only',
    TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME
    USING ERRCODE = 'restrict_violation';
END
$$;

CREATE FUNCTION util.allow_retire_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP <> 'UPDATE' THEN
    RAISE EXCEPTION '% on %.% is not allowed: rows are retired, never removed',
      TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME
      USING ERRCODE = 'restrict_violation';
  END IF;
  IF OLD.retired_at IS NOT NULL
     OR NEW.retired_at IS NULL
     OR (to_jsonb(NEW) - 'retired_at') IS DISTINCT FROM (to_jsonb(OLD) - 'retired_at') THEN
    RAISE EXCEPTION 'on %.% the only permitted update is setting retired_at once',
      TG_TABLE_SCHEMA, TG_TABLE_NAME
      USING ERRCODE = 'restrict_violation';
  END IF;
  RETURN NEW;
END
$$;

-- -----------------------------------------------------------------------------
-- sec: principals, permissions, API keys, audit trail
-- -----------------------------------------------------------------------------

CREATE TABLE sec.principal (
  principal_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind                text        NOT NULL CHECK (kind IN ('user', 'agent', 'service')),
  name                text        NOT NULL UNIQUE,
  display_name        text,
  owner_principal_id  bigint      REFERENCES sec.principal,   -- an agent belongs to a user
  password_hash       text,                                   -- users only (argon2id)
  is_active           boolean     NOT NULL DEFAULT true,
  created_at          timestamptz NOT NULL DEFAULT now(),
  CHECK (kind = 'user' OR password_hash IS NULL),
  CHECK (kind <> 'agent' OR owner_principal_id IS NOT NULL)
);

-- One row per granted level. Levels are explicit grants, not a ladder: an
-- operations agent may hold read + operate without prepare or trade.
CREATE TABLE sec.permission_grant (
  grant_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  principal_id  bigint      NOT NULL REFERENCES sec.principal,
  level         text        NOT NULL
                CHECK (level IN ('read', 'analyze', 'research', 'prepare', 'operate', 'trade')),
  scope         jsonb       NOT NULL DEFAULT '{}'::jsonb,   -- e.g. {"environment": "paper"}
  granted_by    bigint      NOT NULL REFERENCES sec.principal,
  granted_at    timestamptz NOT NULL DEFAULT now(),
  revoked_at    timestamptz,
  revoked_by    bigint      REFERENCES sec.principal,
  CHECK (granted_by <> principal_id)        -- no principal grants to itself (MER-AI-004)
);
CREATE INDEX permission_grant_active_idx
  ON sec.permission_grant (principal_id, level) WHERE revoked_at IS NULL;

CREATE TABLE sec.api_key (
  api_key_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  principal_id  bigint      NOT NULL REFERENCES sec.principal,
  key_prefix    text        NOT NULL UNIQUE,     -- public part, used to look the key up
  key_hash      bytea       NOT NULL,            -- SHA-256 of the secret part
  label         text        NOT NULL,
  max_levels    text[]      NOT NULL,            -- the key can use at most these levels
  created_at    timestamptz NOT NULL DEFAULT now(),
  expires_at    timestamptz,
  revoked_at    timestamptz,
  last_used_at  timestamptz
);

CREATE TABLE sec.audit_log (
  audit_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  occurred_at     timestamptz NOT NULL DEFAULT now(),
  principal_id    bigint      REFERENCES sec.principal,
  on_behalf_of    bigint      REFERENCES sec.principal,
  interface       text        NOT NULL
                  CHECK (interface IN ('web', 'rest', 'mcp', 'sdk', 'automation', 'agent', 'system')),
  operation       text        NOT NULL,          -- service operation, e.g. research.run_event_study
  required_level  text,
  outcome         text        NOT NULL CHECK (outcome IN ('allowed', 'denied', 'error')),
  request_id      uuid,
  job_id          uuid,
  target          jsonb,                         -- identifiers the operation acted on
  params_sha256   bytea,                         -- digest of the validated parameters
  detail          jsonb,
  prev_hash       bytea,                         -- hash chain: tamper evidence
  row_hash        bytea
);
CREATE INDEX audit_log_time_idx      ON sec.audit_log (occurred_at);
CREATE INDEX audit_log_principal_idx ON sec.audit_log (principal_id, occurred_at);

-- -----------------------------------------------------------------------------
-- ops: jobs and the event outbox
-- -----------------------------------------------------------------------------

CREATE TABLE ops.job (
  job_id           uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  operation        text        NOT NULL,         -- e.g. acquisition.backfill_daily_bars
  status           text        NOT NULL DEFAULT 'queued'
                   CHECK (status IN ('queued', 'running', 'succeeded', 'failed',
                                     'cancel_requested', 'cancelled')),
  priority         smallint    NOT NULL DEFAULT 100,
  params           jsonb       NOT NULL DEFAULT '{}'::jsonb,
  idempotency_key  text,
  submitted_by     bigint      NOT NULL REFERENCES sec.principal,
  submitted_via    text        NOT NULL,
  parent_job_id    uuid        REFERENCES ops.job,
  workflow_run_id  uuid,
  created_at       timestamptz NOT NULL DEFAULT now(),
  run_after        timestamptz NOT NULL DEFAULT now(),
  started_at       timestamptz,
  finished_at      timestamptz,
  heartbeat_at     timestamptz,
  attempt          integer     NOT NULL DEFAULT 0,
  max_attempts     integer     NOT NULL DEFAULT 1 CHECK (max_attempts >= 1),
  cancellable      boolean     NOT NULL DEFAULT true,
  worker_id        text,
  progress         jsonb,
  result           jsonb,                        -- small results, or a pointer to an artifact
  error            jsonb
);
CREATE INDEX job_queue_idx ON ops.job (priority, run_after) WHERE status = 'queued';
CREATE INDEX job_running_idx ON ops.job (heartbeat_at) WHERE status = 'running';
CREATE UNIQUE INDEX job_idempotency_idx
  ON ops.job (operation, idempotency_key) WHERE idempotency_key IS NOT NULL;

-- Transactional outbox. A domain event is inserted in the same transaction as the
-- change it announces. xact_id lets a consumer read in commit-safe order: it reads
-- only rows whose transaction is older than every transaction still in progress.
CREATE TABLE ops.event_outbox (
  seq             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id        uuid        NOT NULL UNIQUE DEFAULT gen_random_uuid(),
  event_type      text        NOT NULL,          -- e.g. analyst.upgrade.detected
  schema_version  integer     NOT NULL DEFAULT 1,
  occurred_at     timestamptz NOT NULL DEFAULT now(),
  subject_type    text,
  subject_id      text,
  payload         jsonb       NOT NULL,
  correlation_id  uuid,
  causation_id    uuid,
  xact_id         xid8        NOT NULL DEFAULT pg_current_xact_id()
);
CREATE INDEX event_outbox_type_idx ON ops.event_outbox (event_type, seq);

CREATE TABLE ops.event_consumer (
  consumer    text        PRIMARY KEY,
  last_seq    bigint      NOT NULL DEFAULT 0,
  updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ops.event_dead_letter (
  consumer    text        NOT NULL,
  seq         bigint      NOT NULL REFERENCES ops.event_outbox,
  attempts    integer     NOT NULL,
  last_error  text        NOT NULL,
  failed_at   timestamptz NOT NULL DEFAULT now(),
  resolved_at timestamptz,
  PRIMARY KEY (consumer, seq)
);

-- -----------------------------------------------------------------------------
-- ingest: providers, datasets, licence terms, runs, raw objects, quality findings
-- -----------------------------------------------------------------------------

CREATE TABLE ingest.provider (
  provider_id  smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code         text    NOT NULL UNIQUE,
  name         text    NOT NULL,
  kind         text    NOT NULL
               CHECK (kind IN ('market_data', 'analyst_data', 'reference', 'broker', 'derived')),
  is_enabled   boolean NOT NULL DEFAULT false,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ingest.dataset (
  dataset_id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider_id  smallint NOT NULL REFERENCES ingest.provider,
  code         text     NOT NULL,
  description  text,
  created_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (provider_id, code)
);

-- Licence terms as reviewed by the user, one row per right and review (MER-DATA-009).
-- The application treats a right with no row, or with status 'unknown', as not granted.
CREATE TABLE ingest.dataset_licence (
  dataset_licence_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dataset_id          integer NOT NULL REFERENCES ingest.dataset,
  licence_right       text    NOT NULL
                      CHECK (licence_right IN ('local_archive', 'retain_after_termination',
                                               'derived_data', 'model_training',
                                               'automated_trading', 'hosted_ai_sharing',
                                               'redistribution')),
  status              text    NOT NULL
                      CHECK (status IN ('permitted', 'restricted', 'prohibited', 'unknown')),
  conditions          text,
  source_url          text,
  document_date       date,
  reviewed_at         date    NOT NULL,
  reviewed_by         bigint  NOT NULL REFERENCES sec.principal,
  recorded_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX dataset_licence_idx
  ON ingest.dataset_licence (dataset_id, licence_right, reviewed_at DESC);

CREATE TABLE ingest.ingest_run (
  ingest_run_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dataset_id          integer NOT NULL REFERENCES ingest.dataset,
  job_id              uuid    REFERENCES ops.job,
  mode                text    NOT NULL
                      CHECK (mode IN ('backfill', 'incremental', 'live', 'reprocess')),
  adapter_version     text    NOT NULL,
  normalizer_version  text    NOT NULL,
  started_at          timestamptz NOT NULL DEFAULT now(),
  finished_at         timestamptz,
  status              text    NOT NULL DEFAULT 'running'
                      CHECK (status IN ('running', 'succeeded', 'failed', 'partial')),
  stats               jsonb
);

-- One row per payload received. The bytes live in the raw archive under a
-- content-addressed path; this row is the index and the proof of receipt.
CREATE TABLE ingest.raw_object (
  raw_object_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ingest_run_id   bigint      NOT NULL REFERENCES ingest.ingest_run,
  dataset_id      integer     NOT NULL REFERENCES ingest.dataset,
  observed_at     timestamptz NOT NULL,          -- when Meridian received the bytes
  request         jsonb       NOT NULL,          -- endpoint and parameters, never credentials
  content_sha256  bytea       NOT NULL,
  byte_size       bigint      NOT NULL,
  media_type      text,
  storage_uri     text        NOT NULL,
  recorded_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX raw_object_hash_idx ON ingest.raw_object (content_sha256);

CREATE TABLE ingest.quality_finding (
  finding_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rule_code      text        NOT NULL,           -- e.g. bars.missing_session, events.duplicate
  severity       text        NOT NULL CHECK (severity IN ('info', 'warning', 'error')),
  dataset_id     integer     REFERENCES ingest.dataset,
  ingest_run_id  bigint      REFERENCES ingest.ingest_run,
  raw_object_id  bigint      REFERENCES ingest.raw_object,
  subject        jsonb       NOT NULL,           -- what the finding is about
  detail         jsonb,
  detected_at    timestamptz NOT NULL DEFAULT now(),
  resolved_at    timestamptz,
  resolution     text
);
CREATE INDEX quality_finding_open_idx
  ON ingest.quality_finding (rule_code, detected_at) WHERE resolved_at IS NULL;

-- -----------------------------------------------------------------------------
-- ref: security master and other reference data
-- -----------------------------------------------------------------------------

CREATE TABLE ref.exchange (
  exchange_id  smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  mic          text NOT NULL UNIQUE,             -- ISO 10383, e.g. XNYS, XNAS, XASE
  name         text NOT NULL,
  timezone     text NOT NULL DEFAULT 'America/New_York'
);

CREATE TABLE ref.issuer (
  issuer_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cik         text UNIQUE,                       -- SEC central index key, when known
  created_at  timestamptz NOT NULL DEFAULT now()
);

-- The permanent identity. A row is never deleted and security_id is never reused;
-- tickers, names and listings hang off it as dated intervals (MER-DATA-006).
CREATE TABLE ref.security (
  security_id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  issuer_id              bigint REFERENCES ref.issuer,
  instrument_type        text   NOT NULL
                         CHECK (instrument_type IN ('common_stock', 'preferred_stock', 'adr',
                                                    'etf', 'index', 'unit', 'warrant', 'right',
                                                    'other')),
  share_class            text,
  currency               char(3) NOT NULL DEFAULT 'USD',
  successor_security_id  bigint REFERENCES ref.security,
  created_at             timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ref.security_name (
  security_name_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  security_id        bigint NOT NULL REFERENCES ref.security,
  name               text   NOT NULL,
  valid_from         date   NOT NULL,
  valid_to           date,
  source_dataset_id  integer REFERENCES ingest.dataset,
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  retired_at         timestamptz,
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TABLE ref.security_identifier (
  security_identifier_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  security_id        bigint NOT NULL REFERENCES ref.security,
  id_type            text   NOT NULL
                     CHECK (id_type IN ('cusip', 'isin', 'figi', 'composite_figi',
                                        'share_class_figi', 'provider_key')),
  id_value           text   NOT NULL,
  provider_id        smallint REFERENCES ingest.provider,   -- set for provider_key
  valid_from         date   NOT NULL,
  valid_to           date,
  source_dataset_id  integer REFERENCES ingest.dataset,
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  retired_at         timestamptz,
  CHECK (valid_to IS NULL OR valid_to > valid_from),
  CHECK ((id_type = 'provider_key') = (provider_id IS NOT NULL))
);
CREATE INDEX security_identifier_lookup_idx
  ON ref.security_identifier (id_type, id_value, valid_from) WHERE retired_at IS NULL;

-- Listing intervals: where a security traded and under which ticker. This table,
-- not any status flag, answers "what was listed on date D" (MER-DATA-007).
CREATE TABLE ref.listing (
  listing_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  security_id        bigint   NOT NULL REFERENCES ref.security,
  exchange_id        smallint NOT NULL REFERENCES ref.exchange,
  ticker             text     NOT NULL,
  valid_from         date     NOT NULL,
  valid_to           date,                       -- exclusive; NULL = still listed
  end_reason         text
                     CHECK (end_reason IN ('ticker_change', 'exchange_transfer', 'merger',
                                           'acquisition', 'bankruptcy', 'liquidation',
                                           'voluntary', 'regulatory', 'other', 'unknown')),
  source_dataset_id  integer REFERENCES ingest.dataset,
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  retired_at         timestamptz,
  CHECK (valid_to IS NULL OR valid_to > valid_from),
  CHECK (end_reason IS NULL OR valid_to IS NOT NULL),
  -- one ticker on one exchange belongs to one security at a time
  CONSTRAINT listing_ticker_no_overlap
    EXCLUDE USING gist (exchange_id WITH =, ticker WITH =,
                        daterange(valid_from, valid_to, '[)') WITH &&)
    WHERE (retired_at IS NULL)
);
CREATE INDEX listing_security_idx ON ref.listing (security_id, valid_from) WHERE retired_at IS NULL;

CREATE TABLE ref.classification (
  classification_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  security_id        bigint NOT NULL REFERENCES ref.security,
  scheme             text   NOT NULL,           -- e.g. sic, gics, provider scheme code
  code               text   NOT NULL,
  label              text,
  valid_from         date   NOT NULL,
  valid_to           date,
  is_point_in_time   boolean NOT NULL,          -- false: a current value projected backwards
  source_dataset_id  integer REFERENCES ingest.dataset,
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  retired_at         timestamptz,
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);
CREATE INDEX classification_idx
  ON ref.classification (security_id, scheme, valid_from) WHERE retired_at IS NULL;

CREATE TABLE ref.trading_session (
  exchange_id       smallint    NOT NULL REFERENCES ref.exchange,
  session_date      date        NOT NULL,
  opens_at          timestamptz NOT NULL,
  closes_at         timestamptz NOT NULL,
  is_early_close    boolean     NOT NULL DEFAULT false,
  calendar_version  text        NOT NULL,        -- library and version that produced the row
  PRIMARY KEY (exchange_id, session_date),
  CHECK (closes_at > opens_at)
);

CREATE TABLE ref.research_firm (
  firm_id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  canonical_name  text NOT NULL UNIQUE,
  parent_firm_id  integer REFERENCES ref.research_firm,
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ref.research_firm_alias (
  firm_alias_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  firm_id        integer  NOT NULL REFERENCES ref.research_firm,
  provider_id    smallint NOT NULL REFERENCES ingest.provider,
  alias          text     NOT NULL,              -- the firm exactly as the provider reports it
  recorded_at    timestamptz NOT NULL DEFAULT now(),
  retired_at     timestamptz
);
CREATE UNIQUE INDEX research_firm_alias_idx
  ON ref.research_firm_alias (provider_id, alias) WHERE retired_at IS NULL;

CREATE TABLE ref.analyst (
  analyst_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  canonical_name  text NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ref.analyst_alias (
  analyst_alias_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  analyst_id        bigint   NOT NULL REFERENCES ref.analyst,
  provider_id       smallint NOT NULL REFERENCES ingest.provider,
  provider_key      text,                        -- the provider's analyst id, when it has one
  name_as_reported  text     NOT NULL,
  firm_id           integer  REFERENCES ref.research_firm,
  recorded_at       timestamptz NOT NULL DEFAULT now(),
  retired_at        timestamptz
);
CREATE INDEX analyst_alias_idx ON ref.analyst_alias (provider_id, name_as_reported);

-- Broker vocabularies differ ("Outperform", "Overweight", "Accumulate"). The map is
-- versioned so that a change of mapping never rewrites what an old experiment saw.
CREATE TABLE ref.rating_term_map (
  map_version    integer  NOT NULL,
  firm_id        integer  REFERENCES ref.research_firm,     -- NULL = default for all firms
  term           text     NOT NULL,              -- lower-cased rating text as reported
  normalized     smallint NOT NULL CHECK (normalized BETWEEN 1 AND 5),  -- 1 sell .. 5 buy
  recorded_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX rating_term_map_idx
  ON ref.rating_term_map (map_version, COALESCE(firm_id, 0), term);

CREATE TABLE ref.universe (
  universe_id  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code         text  NOT NULL UNIQUE,
  description  text,
  definition   jsonb NOT NULL,                   -- rule evaluated per date, or 'explicit'
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ref.universe_membership (
  universe_membership_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  universe_id        integer NOT NULL REFERENCES ref.universe,
  security_id        bigint  NOT NULL REFERENCES ref.security,
  valid_from         date    NOT NULL,
  valid_to           date,
  source_dataset_id  integer REFERENCES ingest.dataset,
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  retired_at         timestamptz,
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);
CREATE INDEX universe_membership_idx
  ON ref.universe_membership (universe_id, valid_from) WHERE retired_at IS NULL;

-- -----------------------------------------------------------------------------
-- mkt: daily bars as traded
-- -----------------------------------------------------------------------------

-- Only as-traded (raw, unadjusted) prices are stored. Adjusted prices and total
-- returns are derived from these rows and evt.corporate_action (MER-DATA-008).
-- A restated bar is a new row with a higher record_version.
CREATE TABLE mkt.price_bar_daily (
  security_id     bigint  NOT NULL REFERENCES ref.security,
  session_date    date    NOT NULL,
  dataset_id      integer NOT NULL REFERENCES ingest.dataset,
  record_version  integer NOT NULL DEFAULT 1,
  open            numeric(18,6),
  high            numeric(18,6),
  low             numeric(18,6),
  close           numeric(18,6) NOT NULL,
  volume          bigint,
  vwap            numeric(18,6),
  trade_count     integer,
  ingest_run_id   bigint  NOT NULL REFERENCES ingest.ingest_run,
  raw_object_id   bigint  REFERENCES ingest.raw_object,
  validation_status text  NOT NULL DEFAULT 'unvalidated'
                  CHECK (validation_status IN ('unvalidated', 'valid', 'suspect', 'rejected')),
  recorded_at     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (security_id, session_date, dataset_id, record_version),
  CHECK (close > 0),
  CHECK (high IS NULL OR low IS NULL OR high >= low),
  CHECK (volume IS NULL OR volume >= 0)
) PARTITION BY RANGE (session_date);

CREATE INDEX price_bar_daily_date_idx ON mkt.price_bar_daily (session_date, dataset_id);

DO $$
DECLARE y integer;
BEGIN
  FOR y IN 1998..2027 LOOP
    EXECUTE format(
      'CREATE TABLE mkt.price_bar_daily_%s PARTITION OF mkt.price_bar_daily
         FOR VALUES FROM (%L) TO (%L)',
      y, make_date(y, 1, 1), make_date(y + 1, 1, 1));
  END LOOP;
END
$$;
CREATE TABLE mkt.price_bar_daily_default PARTITION OF mkt.price_bar_daily DEFAULT;

CREATE VIEW mkt.price_bar_daily_current AS
SELECT DISTINCT ON (security_id, session_date, dataset_id) *
FROM mkt.price_bar_daily
WHERE validation_status <> 'rejected'
ORDER BY security_id, session_date, dataset_id, record_version DESC;

-- -----------------------------------------------------------------------------
-- evt: information events
-- -----------------------------------------------------------------------------

-- Common header of every discrete information event. Typed detail tables below
-- share its key. Append-only.
CREATE TABLE evt.information_event (
  event_id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_uid              uuid   NOT NULL UNIQUE DEFAULT gen_random_uuid(),
  event_type             text   NOT NULL
                         CHECK (event_type IN ('analyst.rating_change',
                                               'analyst.price_target_change',
                                               'estimate.revision',
                                               'corporate_action')),
  security_id            bigint NOT NULL REFERENCES ref.security,

  -- the three timestamps (MER-DATA-001)
  event_time             timestamptz,
  event_time_precision   text   NOT NULL DEFAULT 'unknown'
                         CHECK (event_time_precision IN ('instant', 'date', 'unknown')),
  published_at           timestamptz,
  published_precision    text   NOT NULL DEFAULT 'unknown'
                         CHECK (published_precision IN ('instant', 'date', 'unknown')),
  published_basis        text   NOT NULL DEFAULT 'unknown'
                         CHECK (published_basis IN ('provider_stated', 'source_document',
                                                    'inferred', 'unknown')),
  observed_at            timestamptz NOT NULL,

  -- when research may use the row, and the rule that decided it
  available_at           timestamptz NOT NULL,
  availability_rule      text   NOT NULL,

  -- provenance (MER-DATA-004)
  dataset_id             integer NOT NULL REFERENCES ingest.dataset,
  ingest_run_id          bigint  NOT NULL REFERENCES ingest.ingest_run,
  raw_object_id          bigint  REFERENCES ingest.raw_object,
  raw_locator            text,                   -- where in the raw object the record is
  provider_event_key     text,                   -- the provider's own id for the event
  normalization_version  text   NOT NULL,
  validation_status      text   NOT NULL DEFAULT 'unvalidated'
                         CHECK (validation_status IN ('unvalidated', 'valid', 'suspect',
                                                      'rejected')),
  content_sha256         bytea  NOT NULL,        -- hash of the normalized business content

  -- corrections (MER-DATA-003): a later row replaces an earlier one, never edits it
  supersedes_event_id    bigint REFERENCES evt.information_event,
  supersession_kind      text
                         CHECK (supersession_kind IN ('provider_correction',
                                                      'provider_restatement',
                                                      'provider_retraction',
                                                      'renormalization',
                                                      'manual_correction')),
  is_retraction          boolean NOT NULL DEFAULT false,

  cluster_id             bigint,                 -- same real-world event from several providers
  recorded_at            timestamptz NOT NULL DEFAULT now(),

  CHECK ((supersedes_event_id IS NULL) = (supersession_kind IS NULL)),
  CHECK (NOT is_retraction OR supersession_kind = 'provider_retraction'),
  -- research can never use a row before it was published
  CHECK (published_at IS NULL OR available_at >= published_at)
);
CREATE INDEX information_event_security_idx ON evt.information_event (security_id, available_at);
CREATE INDEX information_event_type_idx     ON evt.information_event (event_type, available_at);
CREATE INDEX information_event_super_idx
  ON evt.information_event (supersedes_event_id) WHERE supersedes_event_id IS NOT NULL;
-- re-ingesting the same payload must not create a second row
CREATE UNIQUE INDEX information_event_dedup_key_idx
  ON evt.information_event (dataset_id, provider_event_key, content_sha256)
  WHERE provider_event_key IS NOT NULL;
CREATE UNIQUE INDEX information_event_dedup_content_idx
  ON evt.information_event (dataset_id, event_type, security_id, content_sha256)
  WHERE provider_event_key IS NULL;

CREATE TABLE evt.analyst_rating_change (
  event_id             bigint PRIMARY KEY REFERENCES evt.information_event,
  firm_id              integer REFERENCES ref.research_firm,
  analyst_id           bigint  REFERENCES ref.analyst,
  firm_as_reported     text,
  analyst_as_reported  text,
  action               text NOT NULL
                       CHECK (action IN ('upgrade', 'downgrade', 'initiate', 'reiterate',
                                         'resume', 'suspend', 'terminate', 'unknown')),
  rating_prev_text     text,
  rating_new_text      text,
  rating_prev_norm     smallint CHECK (rating_prev_norm BETWEEN 1 AND 5),
  rating_new_norm      smallint CHECK (rating_new_norm BETWEEN 1 AND 5),
  rating_map_version   integer
);
CREATE INDEX analyst_rating_change_firm_idx    ON evt.analyst_rating_change (firm_id);
CREATE INDEX analyst_rating_change_analyst_idx ON evt.analyst_rating_change (analyst_id);

CREATE TABLE evt.price_target_change (
  event_id             bigint PRIMARY KEY REFERENCES evt.information_event,
  firm_id              integer REFERENCES ref.research_firm,
  analyst_id           bigint  REFERENCES ref.analyst,
  firm_as_reported     text,
  analyst_as_reported  text,
  target_prev          numeric(18,4),
  target_new           numeric(18,4),
  currency             char(3) NOT NULL DEFAULT 'USD',
  horizon_months       smallint,
  price_as_reported    numeric(18,6),            -- the provider's reference price, if given
  CHECK (target_new IS NULL OR target_new > 0)
);

-- One analyst's estimate for one metric and fiscal period changed.
CREATE TABLE evt.estimate_revision (
  event_id             bigint PRIMARY KEY REFERENCES evt.information_event,
  firm_id              integer REFERENCES ref.research_firm,
  analyst_id           bigint  REFERENCES ref.analyst,
  firm_as_reported     text,
  analyst_as_reported  text,
  metric               text NOT NULL
                       CHECK (metric IN ('eps', 'revenue', 'ebitda', 'ebit', 'net_income',
                                         'dps', 'other')),
  accounting_basis     text NOT NULL DEFAULT 'unknown'
                       CHECK (accounting_basis IN ('gaap', 'adjusted', 'unknown')),
  fiscal_year          smallint NOT NULL,
  fiscal_period        text NOT NULL
                       CHECK (fiscal_period IN ('FY', 'Q1', 'Q2', 'Q3', 'Q4', 'H1', 'H2')),
  period_end_date      date,
  value_prev           numeric(24,6),
  value_new            numeric(24,6) NOT NULL,
  currency             char(3) NOT NULL DEFAULT 'USD',
  share_basis_date     date                      -- the share count the per-share value refers to
);

CREATE TABLE evt.corporate_action (
  event_id                  bigint PRIMARY KEY REFERENCES evt.information_event,
  action_type               text NOT NULL
                            CHECK (action_type IN ('split', 'reverse_split', 'stock_dividend',
                                                   'cash_dividend', 'special_dividend',
                                                   'return_of_capital', 'spin_off', 'merger',
                                                   'acquisition', 'delisting', 'ticker_change',
                                                   'name_change', 'distribution', 'rights_issue')),
  ex_date                   date,
  declaration_date          date,
  record_date               date,
  pay_date                  date,
  effective_date            date,
  ratio_new                 numeric(24,10),      -- a 4-for-1 split is ratio_new 4, ratio_old 1
  ratio_old                 numeric(24,10),
  cash_amount               numeric(18,6),       -- per share
  currency                  char(3),
  counterparty_security_id  bigint REFERENCES ref.security,   -- acquirer, or spun-off child
  terms                     jsonb,               -- e.g. cash and stock consideration of a merger
  CHECK ((ratio_new IS NULL) = (ratio_old IS NULL)),
  CHECK (ratio_new IS NULL OR (ratio_new > 0 AND ratio_old > 0))
);
CREATE INDEX corporate_action_ex_date_idx ON evt.corporate_action (ex_date);

-- Consensus is a regular observation, not a discrete event: high volume, keyed by
-- the date it describes. It carries the same timestamps and provenance columns but
-- not the shared header, and is partitioned by as_of_date.
CREATE TABLE evt.consensus_snapshot (
  security_id            bigint  NOT NULL REFERENCES ref.security,
  as_of_date             date    NOT NULL,       -- the day the consensus describes
  metric                 text    NOT NULL
                         CHECK (metric IN ('eps', 'revenue', 'ebitda', 'ebit', 'net_income',
                                           'dps', 'price_target', 'rating', 'other')),
  accounting_basis       text    NOT NULL DEFAULT 'unknown'
                         CHECK (accounting_basis IN ('gaap', 'adjusted', 'unknown')),
  fiscal_year            smallint NOT NULL DEFAULT 0,          -- 0 when not period-specific
  fiscal_period          text    NOT NULL DEFAULT 'NA'
                         CHECK (fiscal_period IN ('NA', 'FY', 'Q1', 'Q2', 'Q3', 'Q4', 'H1', 'H2')),
  dataset_id             integer NOT NULL REFERENCES ingest.dataset,
  record_version         integer NOT NULL DEFAULT 1,
  period_end_date        date,
  mean                   numeric(24,6),
  median                 numeric(24,6),
  high                   numeric(24,6),
  low                    numeric(24,6),
  std_dev                numeric(24,6),
  n_estimates            integer CHECK (n_estimates IS NULL OR n_estimates >= 0),
  n_revised_up           integer,
  n_revised_down         integer,
  revision_window_days   smallint,
  collection_mode        text    NOT NULL
                         CHECK (collection_mode IN ('self_collected', 'provider_history')),
  published_at           timestamptz,
  observed_at            timestamptz NOT NULL,
  available_at           timestamptz NOT NULL,
  availability_rule      text    NOT NULL,
  ingest_run_id          bigint  NOT NULL REFERENCES ingest.ingest_run,
  raw_object_id          bigint  REFERENCES ingest.raw_object,
  normalization_version  text    NOT NULL,
  validation_status      text    NOT NULL DEFAULT 'unvalidated'
                         CHECK (validation_status IN ('unvalidated', 'valid', 'suspect',
                                                      'rejected')),
  recorded_at            timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (security_id, as_of_date, metric, accounting_basis, fiscal_year, fiscal_period,
               dataset_id, record_version)
) PARTITION BY RANGE (as_of_date);

DO $$
DECLARE y integer;
BEGIN
  FOR y IN 2000..2027 LOOP
    EXECUTE format(
      'CREATE TABLE evt.consensus_snapshot_%s PARTITION OF evt.consensus_snapshot
         FOR VALUES FROM (%L) TO (%L)',
      y, make_date(y, 1, 1), make_date(y + 1, 1, 1));
  END LOOP;
END
$$;
CREATE TABLE evt.consensus_snapshot_default PARTITION OF evt.consensus_snapshot DEFAULT;

-- The events research may use at market time p_market_time, as Meridian's records
-- stood at system time p_system_time. An event is hidden when a row that replaces
-- it had itself become available and been recorded by those two times - so a
-- correction published later never rewrites what was known earlier.
CREATE FUNCTION evt.events_known(p_market_time timestamptz,
                                 p_system_time timestamptz DEFAULT now())
RETURNS SETOF evt.information_event
LANGUAGE sql STABLE AS $$
  SELECT e.*
  FROM evt.information_event e
  WHERE e.available_at <= p_market_time
    AND e.recorded_at  <= p_system_time
    AND e.validation_status <> 'rejected'
    AND NOT e.is_retraction
    AND NOT EXISTS (
      SELECT 1
      FROM evt.information_event s
      WHERE s.supersedes_event_id = e.event_id
        AND s.available_at <= p_market_time
        AND s.recorded_at  <= p_system_time
        AND s.validation_status <> 'rejected')
$$;

CREATE VIEW evt.information_event_current AS
SELECT e.*
FROM evt.information_event e
WHERE e.validation_status <> 'rejected'
  AND NOT e.is_retraction
  AND NOT EXISTS (
    SELECT 1 FROM evt.information_event s
    WHERE s.supersedes_event_id = e.event_id
      AND s.validation_status <> 'rejected');

-- -----------------------------------------------------------------------------
-- research: questions, hypotheses, dataset snapshots, experiments
-- -----------------------------------------------------------------------------

CREATE TABLE research.question (
  question_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  text         text NOT NULL,
  status       text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'answered', 'dropped')),
  created_by   bigint NOT NULL REFERENCES sec.principal,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE research.hypothesis (
  hypothesis_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question_id    uuid REFERENCES research.question,
  statement      text NOT NULL,
  status         text NOT NULL DEFAULT 'open'
                 CHECK (status IN ('open', 'supported', 'rejected', 'inconclusive')),
  status_reason  text,
  created_by     bigint NOT NULL REFERENCES sec.principal,
  created_at     timestamptz NOT NULL DEFAULT now(),
  decided_by     bigint REFERENCES sec.principal,
  decided_at     timestamptz,
  CHECK ((status = 'open') = (decided_at IS NULL))
);

-- An immutable, hashed extract that experiments run on (MER-RES-001).
CREATE TABLE research.dataset_snapshot (
  snapshot_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name              text  NOT NULL,
  definition        jsonb NOT NULL,              -- universe, tables, filters, rules applied
  market_time_to    timestamptz NOT NULL,        -- nothing available after this is included
  system_time_cut   timestamptz NOT NULL,        -- nothing recorded after this is included
  storage_uri       text  NOT NULL,
  manifest_sha256   bytea NOT NULL UNIQUE,
  row_counts        jsonb NOT NULL,
  created_by        bigint NOT NULL REFERENCES sec.principal,
  created_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE research.experiment (
  experiment_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind             text NOT NULL
                   CHECK (kind IN ('event_study', 'signal_analysis', 'group_comparison',
                                   'analyst_performance', 'backtest', 'walk_forward',
                                   'model_training')),
  title            text  NOT NULL,
  hypothesis_id    uuid  REFERENCES research.hypothesis,
  spec             jsonb NOT NULL,               -- every parameter and assumption
  spec_sha256      bytea NOT NULL,
  code_version     text  NOT NULL,               -- commit id; a dirty tree is recorded as such
  snapshot_id      uuid  NOT NULL REFERENCES research.dataset_snapshot,
  trial_family     text  NOT NULL,               -- the multiple-testing family it counts in
  job_id           uuid  REFERENCES ops.job,
  status           text  NOT NULL DEFAULT 'queued'
                   CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
  result_summary   jsonb,                        -- headline statistics including sample sizes
  result_uri       text,
  result_sha256    bytea,
  created_by       bigint NOT NULL REFERENCES sec.principal,
  created_at       timestamptz NOT NULL DEFAULT now(),
  finished_at      timestamptz
);
CREATE INDEX experiment_family_idx   ON research.experiment (trial_family, created_at);
CREATE INDEX experiment_spec_idx     ON research.experiment (spec_sha256, snapshot_id);

-- Typed links between research records and what they rest on.
CREATE TABLE research.record_link (
  link_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  from_type    text NOT NULL,
  from_id      text NOT NULL,
  relation     text NOT NULL,                    -- e.g. tests, supersedes, follows_up, cites
  to_type      text NOT NULL,
  to_id        text NOT NULL,
  note         text,
  created_by   bigint NOT NULL REFERENCES sec.principal,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX record_link_from_idx ON research.record_link (from_type, from_id);
CREATE INDEX record_link_to_idx   ON research.record_link (to_type, to_id);

-- -----------------------------------------------------------------------------
-- immutability triggers
-- -----------------------------------------------------------------------------

DO $$
DECLARE t text;
BEGIN
  -- append-only fact tables
  FOREACH t IN ARRAY ARRAY[
    'sec.audit_log', 'ops.event_outbox', 'ingest.raw_object', 'ingest.dataset_licence',
    'mkt.price_bar_daily', 'evt.information_event', 'evt.analyst_rating_change',
    'evt.price_target_change', 'evt.estimate_revision', 'evt.corporate_action',
    'evt.consensus_snapshot', 'research.dataset_snapshot', 'ref.rating_term_map']
  LOOP
    EXECUTE format(
      'CREATE TRIGGER append_only_row BEFORE UPDATE OR DELETE ON %s
         FOR EACH ROW EXECUTE FUNCTION util.forbid_change()', t);
    EXECUTE format(
      'CREATE TRIGGER append_only_truncate BEFORE TRUNCATE ON %s
         FOR EACH STATEMENT EXECUTE FUNCTION util.forbid_change()', t);
  END LOOP;

  -- bitemporal reference intervals: rows are retired, never edited or removed
  FOREACH t IN ARRAY ARRAY[
    'ref.security_name', 'ref.security_identifier', 'ref.listing', 'ref.classification',
    'ref.research_firm_alias', 'ref.analyst_alias', 'ref.universe_membership']
  LOOP
    EXECUTE format(
      'CREATE TRIGGER retire_only_row BEFORE UPDATE OR DELETE ON %s
         FOR EACH ROW EXECUTE FUNCTION util.allow_retire_only()', t);
    EXECUTE format(
      'CREATE TRIGGER retire_only_truncate BEFORE TRUNCATE ON %s
         FOR EACH STATEMENT EXECUTE FUNCTION util.forbid_change()', t);
  END LOOP;
END
$$;

COMMIT;
