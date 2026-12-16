-- PostgreSQL schema for V4 AI result persistence.
-- Apply explicitly with the existing database role before running the V4
-- monitor if ai_analysis_history is not already present. This script does
-- not change NETCONF, RESTCONF, Sysrepo, or telemetry tables.

CREATE TABLE IF NOT EXISTS ai_analysis_history (
    device_name          text NOT NULL,
    collected_at         timestamptz NOT NULL,
    fault_type           text NOT NULL,
    predicted_fault_type text,
    confidence           double precision NOT NULL,
    anomaly_status       text NOT NULL,
    anomaly_score        double precision NOT NULL,
    severity             text NOT NULL,
    root_cause            text NOT NULL,
    explanation           text NOT NULL,
    approval_status       text NOT NULL,
    anomaly_streak        integer NOT NULL DEFAULT 0,
    persistence_state     text NOT NULL,
    sample_features       jsonb NOT NULL,
    PRIMARY KEY (device_name, collected_at),
    CHECK (confidence >= 0 AND confidence <= 100),
    CHECK (anomaly_streak >= 0),
    CHECK (jsonb_typeof(sample_features) = 'object')
);

CREATE INDEX IF NOT EXISTS ai_analysis_history_device_time_idx
    ON ai_analysis_history (device_name, collected_at DESC);
