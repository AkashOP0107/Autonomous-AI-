# Rousette RESTCONF and Sysrepo

Rousette is built from `third_party/rousette` and connects to the active Sysrepo
repository when it starts. The source in this project is based on Rousette
revision `fac036f` (2026-08-27), which is compatible with the installed
sysrepo-cpp 10 and libyang-cpp 12 APIs. The pre-existing `clock-demo` and
`watch-operational-ds` targets are retained.

## Build

From the project root, configure without the upstream test suite and compile
serially:

```bash
cmake -S third_party/rousette -B third_party/rousette/build-integration \
  -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build third_party/rousette/build-integration -j1
```

Rousette’s unit tests require doctest, trompeloeil, and pam_wrapper. The local
environment has doctest but not trompeloeil or pam_wrapper, so the verified
build disables those tests.

## Install the YANG modules into Sysrepo

Run these commands once against the Sysrepo repository that Rousette will use.
They install Rousette’s RESTCONF and notification models, then the project’s
router model and its initial configuration. Run them as a user with permission
to manage that Sysrepo repository.

```bash
ROUSETTE_YANG=third_party/rousette/yang
sysrepoctl -i "$ROUSETTE_YANG/ietf-restconf@2017-01-26.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-restconf-monitoring@2017-01-26.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-yang-patch@2017-02-22.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/iana-if-type@2014-05-08.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-interfaces@2018-02-20.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-ip@2018-02-22.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-network-instance@2019-01-21.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-subscribed-notifications@2019-09-09.yang" \
  -e encode-xml -e encode-json -e xpath -e subtree -e replay -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-restconf-subscribed-notifications@2019-11-17.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-yang-push@2019-09-09.yang" -e on-change -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/ietf-subscribed-notif-receivers@2024-02-01.yang" -s "$ROUSETTE_YANG"
sysrepoctl -i "$ROUSETTE_YANG/rousette@2026-08-07.yang" \
  -e configured-subscriptions-sse-proxy -s "$ROUSETTE_YANG"

sysrepoctl -i network/netconf/yang/autonomous-network-device.yang \
  -I network/netconf/yang/router01-initial.xml \
  -s "network/netconf/yang:$ROUSETTE_YANG"
sysrepoctl -i network/netconf/yang/autonomous-network-ai.yang \
  -s "network/netconf/yang:$ROUSETTE_YANG"
sysrepoctl -i network/netconf/yang/autonomous-network-remediation.yang \
  -s "network/netconf/yang:$ROUSETTE_YANG"
```

The standard Sysrepo modules `ietf-yang-library` and `ietf-netconf` are expected
to be installed by Sysrepo. Verify module installation and features with
`sysrepoctl -l` before starting Rousette.

## NACM and startup

The project’s NACM configuration is at
`network/netconf/yang/nacm-config.xml`. It defines the `network-admins` group
and allows that group to configure `autonomous-network-device`. Load it into
Sysrepo’s running datastore after installing the modules:

```bash
sysrepocfg -I network/netconf/yang/nacm-config.xml -m ietf-netconf-acm
```

Rousette uses PAM for HTTP Basic authentication and enforces Sysrepo NACM for
requests. Configure a working PAM service/account for administrators before
using it. Anonymous access is disabled unless its specific read-only NACM rules
are configured and validated by Rousette.

The NACM rule for `autonomous-network-ai` lets the `network-admins` publish
analysis reports (`create` and `update`). The AI integration does not write to
`autonomous-network-device` and does not apply recommendations.
Only the `network-admins` NACM group can create or change remediation requests.
Writes are denied by default, so an AI publisher cannot approve an action. The
`network-remediation-worker` account is restricted by NACM to changing an
interface's `admin-status` and recording the request's execution state. It
cannot change the approval decision or other router configuration.

Start the server with:

```bash
third_party/rousette/build-integration/rousette
```

It listens on `::1:10080` and serves cleartext HTTP/2. For example, an
authenticated request to the router’s running configuration is:

```bash
curl --http2-prior-knowledge -u "$RESTCONF_USER:$RESTCONF_PASSWORD" \
  'http://[::1]:10080/restconf/ds/ietf-datastores:running/autonomous-network-device:router'
```

## Run the Python integration

Activate the AI environment, set its database and protocol credentials, then
start the report publisher. NETCONF reads the device hostname, PostgreSQL
provides the latest telemetry, the existing XGBoost/Isolation Forest RCA
produces the report, and RESTCONF stores it under `autonomous-network-ai`.

```bash
source ai-engine/.venv/bin/activate
# If the environment does not already have the project dependencies:
python -m pip install -r ai-engine/integration/requirements.txt
export DB_PASSWORD='...'
export NETCONF_USERNAME='adith'
export NETCONF_KEYFILE="$HOME/.ssh/netconf_ai"
export NETCONF_HOSTKEY_VERIFY=true
export RESTCONF_USERNAME='adith'
export RESTCONF_PASSWORD='...'
python ai-engine/integration/ai_netconf_restconf_monitor.py --once
```

NETCONF uses the dedicated client private key in `NETCONF_KEYFILE` (default
`~/.ssh/netconf_ai`) and verifies the server against `~/.ssh/known_hosts`.
Host-key verification is mandatory; the client rejects a request to disable it.
Enroll the verified server host key in `known_hosts` before connecting. To
continuously process new telemetry, omit `--once`; the polling interval can be
set with `--interval`.
The latest report is readable at
`/restconf/ds/ietf-datastores:running/autonomous-network-ai:analysis-report`.

## Administrator-approved remediation

The remediation worker supports one bounded action: set the administrative
state of an existing interface to `up` or `down`. The AI report does not create
or approve requests. A network administrator creates a pending request through
RESTCONF, for example:

```bash
curl --http2-prior-knowledge -u "$RESTCONF_USER:$RESTCONF_PASSWORD" \
  -X PUT \
  -H 'Content-Type: application/yang-data+json' \
  'http://[::1]:10080/restconf/data/autonomous-network-remediation:remediation/request=restore-eth0' \
  --data '{"autonomous-network-remediation:request":{"request-id":"restore-eth0","device-name":"Router-01","interface-name":"eth0","desired-admin-status":"up","approval-status":"pending","approval-note":"Restore interface after review"}}'
```

The administrator approves the exact target and desired state by updating its
approval leaf:

```bash
curl --http2-prior-knowledge -u "$RESTCONF_USER:$RESTCONF_PASSWORD" \
  -X PUT \
  -H 'Content-Type: application/yang-data+json' \
  'http://[::1]:10080/restconf/data/autonomous-network-remediation:remediation/request=restore-eth0/approval-status' \
  --data '{"autonomous-network-remediation:approval-status":"approved"}'
```

Install the Python dependencies and run the worker with the dedicated restricted
account. It can wait for approval and apply the request when the administrator
approves it:

```bash
export NETCONF_USERNAME='network-remediation-worker'
export NETCONF_KEYFILE='/secure/path/to/worker-client-key'
export RESTCONF_USERNAME='network-remediation-worker'
export RESTCONF_PASSWORD='...'
python ai-engine/integration/apply_approved_remediation.py restore-eth0 --wait-for-approval
```

The worker checks that the NETCONF hostname and interface match the approved
request, then changes only the interface `admin-status` leaf. It records
`execution-state=applied` after NETCONF confirms the edit, and refuses to replay
an applied request. If the worker stops after the router change but before it
records completion, rerunning the request is safe because setting the same
admin state is idempotent. It cannot execute arbitrary recommended-action text.

## Verification performed

- CMake configure and full serial build succeeded, including `rousette`,
  `clock-demo`, and `watch-operational-ds`.
- `rousette --help` succeeded.
- `yanglint` validated `network/netconf/yang/autonomous-network-device.yang`
  against the Rousette YANG search directory.
- With a temporary Sysrepo repository, an HTTP/2 GET of
  `/restconf/ds/ietf-datastores:running/autonomous-network-device:router/hostname`
  returned `200` and `Router-01`.
- Under a temporary anonymous read-only NACM policy, a RESTCONF PUT returned
  `403`; a subsequent Sysrepo export confirmed the hostname remained
  `Router-01`.
- The AI report YANG model was installed in the temporary repository, and a
  generated report JSON validated and imported into Sysrepo. Rousette returned
  the report with HTTP `200`; an anonymous report PUT was rejected with HTTP
  `403`.
- The AI integration was checked with mocked NETCONF and PostgreSQL responses;
  the real XGBoost/Isolation Forest RCA models produced a YANG-valid report.
- The Python RESTCONF publisher sent a real HTTP/2 PUT request; Rousette rejected
  intentionally invalid credentials, and the client surfaced the HTTP failure.
- The remediation YANG model and NACM rule were syntax-checked; the worker's
  approval checks and exact NETCONF payload were exercised with mocked protocol
  calls. No live router configuration was changed.

The live check used a temporary Sysrepo repository because the environment’s
default `/etc/sysrepo` repository is read-only. It does not change the
project’s `nacm-config.xml` or the default Sysrepo installation.
