# Task 2: V4 Integration and Persistence

Updated 2026-12-14. This task was handled independently of Task 1. No Task 1 authentication files, Sysrepo data/configuration, service configuration, ports, backups, or shared services were modified.

## Status

| # | Subtask | Status | Evidence / limitation |
|---|---|---|---|
| 1 | Review existing V4 implementation | **COMPLETED** | Reviewed the integration runner, model fusion, RCA, PostgreSQL telemetry writer, existing persistence logic, model artifacts, backend DB settings, and project structure. |
| 2 | Verify NETCONF integration | **BLOCKED BY TASK 1** | The runner uses NETCONF read-only `get-config` to obtain the hostname. Task 1's current progress report records authentication as blocked; no auth settings were changed or retried here. |
| 3 | Verify RESTCONF integration | **BLOCKED BY TASK 1** | The runner publishes analysis via RESTCONF PUT. Task 1 records authenticated RESTCONF as blocked due to missing credentials. No write was attempted. |
| 4 | Integrate AI anomaly detection | **COMPLETED (component-level)** | The existing V4 runner calls the V3 anomaly model through `analyze_network_v4`; execution against actual artifacts succeeded. |
| 5 | Integrate fault prediction/classification | **COMPLETED (component-level)** | The existing V4 runner calls the trained classifier and encoder; an overload scenario classified as `CPU_OVERLOAD`. |
| 6 | Integrate RCA | **COMPLETED (component-level)** | Added direct telemetry threshold evidence and safe RCA fallback for unknown classifier labels. Results remain review-only; this does not trigger remediation. |
| 7 | Persist monitoring and AI results | **PARTIAL** | Existing `record_analysis` persists results in PostgreSQL. Added a read-only history query and an explicit idempotent PostgreSQL schema script. Could not inspect or migrate the live database because PostgreSQL was unavailable. |
| 8 | Verify persistence after application restart | **BLOCKED** | No database connection was available, so durable write/read across restart could not be demonstrated. No fake data or in-memory substitute was used for this claim. |
| 9 | Verify complete monitoring data flow | **PARTIAL / BLOCKED BY TASK 1** | Static review confirms the intended path: SNMP collector → `network_telemetry` → NETCONF hostname lookup → V4 model/RCA → PostgreSQL history → RESTCONF report. Live source, DB, and sink were not verified. |
| 10 | End-to-end integration tests | **BLOCKED** | Live end-to-end execution requires working NETCONF and authenticated RESTCONF (Task 1), plus accessible PostgreSQL. None was changed or bypassed. |

## Changes made

- `ai-engine/root-cause-analysis/v4_decision_fusion.py`: RCA now records the existing CPU, memory, traffic, and error thresholds as rule flags; direct threshold evidence can move an otherwise normal decision to `RULE_REVIEW`; unknown classifier labels now produce a safe generic RCA instead of a key lookup failure.
- `ai-engine/integration/v4_persistence.py`: added `get_analysis_history(device_name, limit, before)` for bounded, read-only historical retrieval with input validation.
- `database/v4_ai_analysis.sql`: added an idempotent PostgreSQL table/index definition matching the V4 persistence writer. It is an explicit SQL script and was **not applied** to the live database.
- `reports/task2_progress.md`: this progress record.

Existing integration code already runs the models, stores results, and attempts RESTCONF publication. It was not edited because the runner imports `netconf_auth.py`, which belongs to Task 1, and the live protocol checks depend on Task 1 completion.

## Executed checks

- Python compile checks for `v4_persistence.py` and `v4_decision_fusion.py`: **PASS**.
- Actual model component check, typical-low-load vector: **EXECUTED**; classifier returned `NORMAL`, anomaly model returned `ANOMALY`, fused result `UNCLASSIFIED_ANOMALY` / `REVIEW_REQUIRED`. This is a model observation, not a live telemetry result or assertion that the vector is a validated baseline.
- Actual model component check, CPU 95% vector: **PASS**; classifier returned `CPU_OVERLOAD`, anomaly model returned `ANOMALY`, fused result `CONFIRMED_FAULT` / `HIGH`, with CPU threshold evidence.
- Non-finite feature check: **PASS**; `NaN` was rejected with a `ValueError`.
- Analysis history argument validation: **PASS** for invalid limit and blank device name; these checks do not require a database.
- PostgreSQL connection/schema inspection: **BLOCKED**; `psycopg2` raised `OperationalError` while connecting. No schema change was attempted.
- TCP reachability probe for NETCONF/RESTCONF/PostgreSQL: **BLOCKED BY EXECUTION SANDBOX**; socket creation was denied with `PermissionError`. This is not evidence that any service is down.
- Authenticated NETCONF/RESTCONF and end-to-end monitor: **NOT RUN**; Task 1 progress documents blocked authentication and this runner's protocol calls would depend on Task 1.

## Persistence and restart verification

The current writer uses `ai_analysis_history` with `(device_name, collected_at)` as its deduplication key. The new history function reads that table newest-first, supports timestamp pagination, caps requests at 1,000 rows, and returns JSONB features as decoded values. The SQL file creates the matching table and index with `IF NOT EXISTS`.

The live schema was not observable and the script was not applied. To prepare the existing PostgreSQL database, have the database owner review and apply `database/v4_ai_analysis.sql` using the established role/environment. Then run the V4 process, confirm the expected row through `get_analysis_history`, restart only the application process, and confirm that the same row remains retrievable. Do not claim restart persistence until that sequence has been executed against the real database.

## Run instructions

1. Ensure the established PostgreSQL database has `network_telemetry` and `ai_analysis_history` (the latter can be created with the reviewed SQL script). Supply the existing protected DB environment and Task 1 NETCONF/RESTCONF settings through the project's established mechanism; never place credentials in command history or logs.
2. From the project root, run one cycle with:

   ```bash
   ai-engine/.venv/bin/python ai-engine/integration/ai_netconf_restconf_monitor.py --once
   ```

3. For polling, omit `--once` or set `--interval SECONDS`. The current runner catches per-cycle errors and reports their type/message to stderr.
4. Retrieve history from Python by importing `get_analysis_history` from `ai-engine/integration/v4_persistence.py`, e.g. `get_analysis_history("Router-01", limit=100)`. An ISO-8601 `before` cursor can be passed for pagination.

## Remaining dependencies

- Task 1 must complete working NETCONF authentication and authenticated RESTCONF access before protocol integration can pass.
- The PostgreSQL service, telemetry schema/table, and application DB role must be reachable before persistence/schema/restart checks can be completed.
- The V4 fusion currently labels the observed typical-low-load sample anomalous. Validate the model against representative live or approved baseline telemetry before treating its anomaly classification as operationally calibrated.
