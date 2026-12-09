-- =============================================================================
-- Meridian - smoke test of initial-schema.sql (Phase 0)
--
-- Run after initial-schema.sql on an empty database:
--   psql -v ON_ERROR_STOP=1 -f initial-schema.sql -f schema-smoke-test.sql
-- Every check raises an exception on failure, so a clean exit means all passed.
-- It demonstrates the properties the design depends on; it is not the test suite
-- of the implementation (docs/architecture/10-roadmap-and-testing.md).
-- =============================================================================

\set ON_ERROR_STOP on

-- ---------------------------------------------------------------- fixtures ---
INSERT INTO sec.principal (kind, name, password_hash) VALUES ('user', 'owner', 'x');
INSERT INTO sec.principal (kind, name, owner_principal_id) VALUES ('agent', 'research-agent', 1);
INSERT INTO ingest.provider (code, name, kind) VALUES ('demo', 'Demo provider', 'analyst_data');
INSERT INTO ingest.dataset (provider_id, code) VALUES (1, 'ratings');
INSERT INTO ingest.ingest_run (dataset_id, mode, adapter_version, normalizer_version)
  VALUES (1, 'backfill', 'a1', 'n1');
INSERT INTO ref.exchange (mic, name) VALUES ('XNYS', 'New York Stock Exchange');
INSERT INTO ref.security (instrument_type) VALUES ('common_stock'), ('common_stock');

-- --------------------------------------------- 1. ticker reuse and overlap ---
-- Security 1 trades as ABC until 2015-06-01; security 2 takes the ticker afterwards.
INSERT INTO ref.listing (security_id, exchange_id, ticker, valid_from, valid_to, end_reason)
  VALUES (1, 1, 'ABC', '2001-01-02', '2015-06-01', 'acquisition');
INSERT INTO ref.listing (security_id, exchange_id, ticker, valid_from)
  VALUES (2, 1, 'ABC', '2015-06-01');

DO $$
BEGIN
  BEGIN
    INSERT INTO ref.listing (security_id, exchange_id, ticker, valid_from, valid_to)
      VALUES (2, 1, 'ABC', '2014-01-01', '2014-06-01');
    RAISE EXCEPTION 'CHECK 1 FAILED: overlapping ticker interval was accepted';
  EXCEPTION WHEN exclusion_violation THEN
    RAISE NOTICE 'check 1 ok: one ticker cannot belong to two securities at once';
  END;
END $$;

-- ---------------------------------------- 2. the universe on a past date ---
DO $$
DECLARE s2010 bigint; s2020 bigint;
BEGIN
  SELECT security_id INTO s2010 FROM ref.listing
   WHERE ticker = 'ABC' AND retired_at IS NULL
     AND daterange(valid_from, valid_to, '[)') @> DATE '2010-03-01';
  SELECT security_id INTO s2020 FROM ref.listing
   WHERE ticker = 'ABC' AND retired_at IS NULL
     AND daterange(valid_from, valid_to, '[)') @> DATE '2020-03-01';
  IF s2010 <> 1 OR s2020 <> 2 THEN
    RAISE EXCEPTION 'CHECK 2 FAILED: ticker resolved to % in 2010 and % in 2020', s2010, s2020;
  END IF;
  RAISE NOTICE 'check 2 ok: ABC resolves to the delisted security in 2010 and its successor in 2020';
END $$;

-- ------------------------------------- 3. reference rows: retire, never edit ---
DO $$
BEGIN
  BEGIN
    UPDATE ref.listing SET ticker = 'XYZ' WHERE security_id = 2;
    RAISE EXCEPTION 'CHECK 3 FAILED: a listing row was edited in place';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  BEGIN
    DELETE FROM ref.listing WHERE security_id = 2;
    RAISE EXCEPTION 'CHECK 3 FAILED: a listing row was deleted';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  UPDATE ref.listing SET retired_at = now() WHERE security_id = 2;   -- the one allowed update
  INSERT INTO ref.listing (security_id, exchange_id, ticker, valid_from)
    VALUES (2, 1, 'ABC', '2015-06-01');                              -- the replacement belief
  RAISE NOTICE 'check 3 ok: reference intervals can be retired and replaced, not edited or deleted';
END $$;

-- ------------------------------------------- 4. events are append-only ---
INSERT INTO evt.information_event
  (event_type, security_id, event_time, event_time_precision, published_at, published_precision,
   published_basis, observed_at, available_at, availability_rule, dataset_id, ingest_run_id,
   provider_event_key, normalization_version, validation_status, content_sha256, recorded_at)
VALUES
  ('analyst.rating_change', 1, '2010-03-01 12:05+00', 'instant', '2010-03-01 12:05+00', 'instant',
   'provider_stated', '2026-12-08 10:00+00', '2010-03-01 12:05+00', 'published_instant',
   1, 1, 'k-1', 'n1', 'valid', '\x01', '2026-12-08 10:00+00');
INSERT INTO evt.analyst_rating_change
  (event_id, firm_as_reported, action, rating_prev_text, rating_new_text, rating_prev_norm, rating_new_norm)
VALUES (1, 'Demo Securities', 'upgrade', 'Hold', 'Buy', 3, 4);

DO $$
BEGIN
  BEGIN
    UPDATE evt.information_event SET validation_status = 'suspect' WHERE event_id = 1;
    RAISE EXCEPTION 'CHECK 4 FAILED: an event row was updated';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  BEGIN
    DELETE FROM evt.analyst_rating_change WHERE event_id = 1;
    RAISE EXCEPTION 'CHECK 4 FAILED: an event detail row was deleted';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  BEGIN
    TRUNCATE evt.estimate_revision;
    RAISE EXCEPTION 'CHECK 4 FAILED: an event table was truncated';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  RAISE NOTICE 'check 4 ok: event rows reject UPDATE, DELETE and TRUNCATE';
END $$;

-- --------------------------------------------- 5. idempotent re-ingestion ---
DO $$
BEGIN
  BEGIN
    INSERT INTO evt.information_event
      (event_type, security_id, observed_at, available_at, availability_rule, dataset_id,
       ingest_run_id, provider_event_key, normalization_version, content_sha256)
    VALUES ('analyst.rating_change', 1, now(), '2010-03-01 12:05+00', 'published_instant',
            1, 1, 'k-1', 'n1', '\x01');
    RAISE EXCEPTION 'CHECK 5 FAILED: the same provider record was stored twice';
  EXCEPTION WHEN unique_violation THEN
    RAISE NOTICE 'check 5 ok: re-ingesting an identical record does not create a second event';
  END;
END $$;

-- -------------------- 6. a later correction does not rewrite what was known ---
-- The provider corrects the rating on 2010-03-04 (Hold -> Strong Buy, not Buy).
INSERT INTO evt.information_event
  (event_type, security_id, event_time, event_time_precision, published_at, published_precision,
   published_basis, observed_at, available_at, availability_rule, dataset_id, ingest_run_id,
   provider_event_key, normalization_version, validation_status, content_sha256,
   supersedes_event_id, supersession_kind, recorded_at)
VALUES
  ('analyst.rating_change', 1, '2010-03-01 12:05+00', 'instant', '2010-03-04 14:00+00', 'instant',
   'provider_stated', '2026-12-08 10:00+00', '2010-03-04 14:00+00', 'published_instant',
   1, 1, 'k-1', 'n1', 'valid', '\x02', 1, 'provider_correction', '2026-12-08 10:00+00');
INSERT INTO evt.analyst_rating_change
  (event_id, firm_as_reported, action, rating_prev_text, rating_new_text, rating_prev_norm, rating_new_norm)
VALUES (3, 'Demo Securities', 'upgrade', 'Hold', 'Strong Buy', 3, 5);

DO $$
DECLARE before_fix smallint; after_fix smallint; n_before integer; n_none integer;
BEGIN
  -- market time between the original and the correction: the original is what was known
  SELECT r.rating_new_norm, count(*) OVER () INTO before_fix, n_before
    FROM evt.events_known('2010-03-02 00:00+00') e JOIN evt.analyst_rating_change r USING (event_id);
  -- market time after the correction: only the corrected value
  SELECT r.rating_new_norm INTO after_fix
    FROM evt.events_known('2010-03-05 00:00+00') e JOIN evt.analyst_rating_change r USING (event_id);
  -- market time before publication: nothing
  SELECT count(*) INTO n_none FROM evt.events_known('2010-03-01 12:00+00');
  IF before_fix <> 4 OR n_before <> 1 OR after_fix <> 5 OR n_none <> 0 THEN
    RAISE EXCEPTION 'CHECK 6 FAILED: before=% (rows %), after=%, pre-publication rows=%',
      before_fix, n_before, after_fix, n_none;
  END IF;
  RAISE NOTICE 'check 6 ok: as-of 03-02 sees the original (4), as-of 03-05 the correction (5), as-of before publication nothing';
END $$;

-- --------------------- 7. system time: an old experiment can be reproduced ---
-- A row recorded later (a re-normalization on 2027-01-15) must be invisible to a
-- query pinned at the earlier system time.
INSERT INTO evt.information_event
  (event_type, security_id, event_time, event_time_precision, published_at, published_precision,
   published_basis, observed_at, available_at, availability_rule, dataset_id, ingest_run_id,
   provider_event_key, normalization_version, validation_status, content_sha256,
   supersedes_event_id, supersession_kind, recorded_at)
VALUES
  ('analyst.rating_change', 1, '2010-03-01 12:05+00', 'instant', '2010-03-04 14:00+00', 'instant',
   'provider_stated', '2026-12-08 10:00+00', '2010-03-04 14:00+00', 'published_instant',
   1, 1, 'k-1', 'n2', 'valid', '\x03', 3, 'renormalization', '2027-01-15 09:00+00');

DO $$
DECLARE pinned bigint; latest bigint;
BEGIN
  SELECT event_id INTO pinned FROM evt.events_known('2010-03-05 00:00+00', '2026-12-31 00:00+00');
  SELECT event_id INTO latest FROM evt.events_known('2010-03-05 00:00+00', '2027-02-01 00:00+00');
  IF pinned <> 3 OR latest <> 4 THEN
    RAISE EXCEPTION 'CHECK 7 FAILED: pinned=% latest=%', pinned, latest;
  END IF;
  RAISE NOTICE 'check 7 ok: a query pinned at an earlier system time ignores rows recorded later';
END $$;

-- ------------------------------------ 8. bars: versions, partitions, rules ---
INSERT INTO mkt.price_bar_daily (security_id, session_date, dataset_id, open, high, low, close, volume, ingest_run_id)
  VALUES (1, '2010-03-01', 1, 10, 11, 9.5, 10.5, 1000, 1);
INSERT INTO mkt.price_bar_daily (security_id, session_date, dataset_id, record_version, open, high, low, close, volume, ingest_run_id)
  VALUES (1, '2010-03-01', 1, 2, 10, 11, 9.5, 10.6, 1000, 1);

DO $$
DECLARE c numeric; part text;
BEGIN
  SELECT close INTO c FROM mkt.price_bar_daily_current WHERE security_id = 1 AND session_date = '2010-03-01';
  SELECT tableoid::regclass::text INTO part FROM mkt.price_bar_daily WHERE record_version = 2;
  IF c <> 10.6 OR part <> 'mkt.price_bar_daily_2010' THEN
    RAISE EXCEPTION 'CHECK 8 FAILED: current close % in partition %', c, part;
  END IF;
  BEGIN
    INSERT INTO mkt.price_bar_daily (security_id, session_date, dataset_id, record_version, high, low, close, ingest_run_id)
      VALUES (1, '2010-03-02', 1, 1, 9, 10, 9.5, 1);
    RAISE EXCEPTION 'CHECK 8 FAILED: a bar with high below low was accepted';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  BEGIN
    UPDATE mkt.price_bar_daily SET close = 1 WHERE security_id = 1;
    RAISE EXCEPTION 'CHECK 8 FAILED: a stored bar was updated';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  RAISE NOTICE 'check 8 ok: restated bars are new versions in the right partition; invalid and in-place changes are rejected';
END $$;

-- --------------------------------------------- 9. permissions and audit ---
DO $$
BEGIN
  BEGIN
    INSERT INTO sec.permission_grant (principal_id, level, granted_by) VALUES (2, 'trade', 2);
    RAISE EXCEPTION 'CHECK 9 FAILED: a principal granted a level to itself';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  INSERT INTO sec.permission_grant (principal_id, level, granted_by) VALUES (2, 'read', 1);
  INSERT INTO sec.audit_log (principal_id, interface, operation, required_level, outcome)
    VALUES (2, 'mcp', 'trading.submit_approved_order', 'trade', 'denied');
  BEGIN
    DELETE FROM sec.audit_log;
    RAISE EXCEPTION 'CHECK 9 FAILED: audit rows were deleted';
  EXCEPTION WHEN restrict_violation THEN NULL;
  END;
  RAISE NOTICE 'check 9 ok: no self-granted permission; audit rows cannot be removed';
END $$;

-- ------------------------------------------------ 10. jobs and the outbox ---
DO $$
DECLARE claimed uuid;
BEGIN
  INSERT INTO ops.job (operation, submitted_by, submitted_via, idempotency_key)
    VALUES ('research.run_event_study', 1, 'rest', 'req-1');
  BEGIN
    INSERT INTO ops.job (operation, submitted_by, submitted_via, idempotency_key)
      VALUES ('research.run_event_study', 1, 'rest', 'req-1');
    RAISE EXCEPTION 'CHECK 10 FAILED: a duplicate submission created a second job';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;
  -- the claim a worker performs
  UPDATE ops.job SET status = 'running', started_at = now(), heartbeat_at = now(), attempt = attempt + 1
   WHERE job_id = (SELECT job_id FROM ops.job
                    WHERE status = 'queued' AND run_after <= now()
                    ORDER BY priority, run_after FOR UPDATE SKIP LOCKED LIMIT 1)
  RETURNING job_id INTO claimed;
  IF claimed IS NULL THEN RAISE EXCEPTION 'CHECK 10 FAILED: no job could be claimed'; END IF;
  INSERT INTO ops.event_outbox (event_type, payload) VALUES ('analyst.upgrade.detected', '{"event_id": 1}');
  PERFORM 1 FROM ops.event_outbox
   WHERE seq > 0 AND xact_id < pg_snapshot_xmin(pg_current_snapshot());   -- consumer read shape
  RAISE NOTICE 'check 10 ok: idempotent submission, queue claim and outbox insert work';
END $$;

\echo 'SCHEMA SMOKE TEST: all 10 checks passed'
