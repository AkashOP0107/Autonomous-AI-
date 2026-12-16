# Task 1 NETCONF/RESTCONF Authentication Progress

Updated 2026-12-14 11:01 UTC. Secret values are intentionally omitted.

| # | Subtask | Status |
|---|---|---|
| 1 | Generate replacement host key | **COMPLETED.** Reused the existing RSA 3072 key. In-memory derivation from the running Sysrepo private key matches its public key and expected fingerprint; no key generated. |
| 2 | Verify replacement fingerprint | **COMPLETED.** Live SSH fingerprint is `SHA256:/SFcpgC56iL+PJhPbxjICiu038aZKSg3+hoO8d2kDrw`. Updated only the stale endpoint entry in `~/.ssh/known_hosts`; original saved at `~/.ssh/known_hosts.pre-netconf-hostkey-v2-20261214` (0600). |
| 3 | Store replacement key in Sysrepo | **COMPLETED for running.** Running keystore contains `netconf-hostkey-v2`; in-memory RSA pair/fingerprint check passes. Startup only contains `genkey`. |
| 4 | Configure replacement host key | **COMPLETED for running.** Running NETCONF server config references `netconf-hostkey-v2`; startup still references `genkey`. |
| 5 | Preserve keyboard-interactive fallback | **BLOCKED.** Live SSH does not advertise keyboard-interactive. Source selects the shadow backend because `HAVE_SHADOW` is enabled and `HAVE_LIBPAM` is absent. The daemon runs as UID 1000, while `/etc/shadow` is mode 0640 and not readable by that account. |
| 6 | Configure client public-key authentication | **IN PROGRESS.** Client key, Linux account, authorized-keys entry, ownership and mode verify. Local-user features are off, so libnetconf2 should use the system file path. The live daemon rejects the expected key; exact resolved key set remains unknown. |
| 7 | Validate candidate configuration | **COMPLETED.** Exported the live candidate keystore and NETCONF server modules together as one JSON datastore and validated cross-module references against the active YANG modules/features with `yanglint`; exit 0. The saved pre-change candidate is not a valid substitute under the current disabled-feature state. |
| 8 | Apply replacement key to running configuration | **COMPLETED.** Live running server config references `netconf-hostkey-v2`. |
| 9 | Verify live server host key | **COMPLETED.** `ssh-keyscan` returned the replacement fingerprint and strict host-key checking passed. |
| 10 | Complete public-key authentication | **BLOCKED.** Strict-host-key public-key-only NETCONF test exits 255 with `Permission denied (publickey,password)`. OpenSSH offered the expected client fingerprint. No NETCONF hello/RPC was received. |
| 11 | Verify public-key-only authentication | **FAILED.** Password and keyboard-interactive disabled; SSH exit 255, no hello, no RPC reply. |
| 12 | Verify keyboard-interactive fallback independently | **BLOCKED.** Live server did not offer keyboard-interactive. No password was requested or exposed. |
| 13 | Persist configuration to startup datastore | **NOT STARTED.** Startup still points to compromised `genkey`; no datastore was changed. |
| 14 | Verify RESTCONF Basic Authentication | **BLOCKED.** Unauthenticated HTTP/2 GET reached Rousette and returned 401. No RESTCONF credentials were present in this execution environment, so authenticated GET could not be tested. |
| 15 | Complete end-to-end connectivity testing | **NOT STARTED.** NETCONF auth and authenticated RESTCONF checks have not passed. The AI integration was not run because NETCONF, RESTCONF and database credentials were unavailable. |
| 16 | Safely retire compromised original host key | **NOT STARTED.** Retain `genkey` until authentication, persistence and restart recovery pass. |

## Diagnosis and evidence

- The saved pre-change local-user configuration combined public-key authentication and `use-system-auth` keyboard-interactive. libnetconf2's local-user auth state requires every configured method. This explains the earlier public-key **partial** success followed by a keyboard-interactive request: configured multi-factor authentication, not fallback.
- With `local-users-supported` disabled, the inspected source switches to system-user authentication and reads `%h/.ssh/authorized_keys`. The daemon runs as UID 1000 (`adith`); the Linux home, `.ssh` directory, file owner/mode, and key fingerprint are correct. A temporary libssh diagnostic utility loaded the client private key and authorized key, imported the RSA public key, and compared the keys successfully (exit 0). OpenSSH shows no “Server accepts key,” so rejection occurs during public-key authorization/preflight before signature verification. The daemon's actual resolved key path/content is still unobserved; its logs do not report the compare result.
- Keyboard-interactive system auth cannot work in the current runtime: `HAVE_LIBPAM` is absent, so the inspected source uses `getspnam_r()`; the daemon account cannot read `/etc/shadow`. A PAM-enabled build and PAM service configuration, or another supported privilege design, is required before that backend can authenticate.
- A separate libnetconf2 build with PAM enabled completed successfully in `/tmp/libnetconf2-pam-build-20261214`; it was not installed. Production install paths `/usr/local/lib` and `/etc/pam.d` are owned by root (`/usr/local/lib/libnetconf2.so.5.5.2` is root-owned; `/etc/pam.d` is mode 0755). A reversible install attempt was denied with `EACCES`; noninteractive sudo is unavailable. Recovery copy of the existing library is in `/home/adith/netconf-auth-runtime-backup-20261214-1045` (0700 directory, 0600 file). Thus the necessary PAM backend change cannot be deployed from this session's current privileges.
- After the user reopened WSL2 and authorized an approved root-capable session, access was rechecked before proceeding: the tool still runs as UID 1000 (`adith`), `/usr/local/lib` and `/etc/pam.d` are not writable, `sudo -n true` requires interactive authentication, and `sudo -n -l` reports that `no_new_privs` prevents sudo from running as root. `/proc/self/status` reported `NoNewPrivs: 0` in the invoking shell, but the decisive sudo operation remains blocked. The original production-library SHA256 still matches the recovery copy; `/etc/pam.d/netopeer2.conf` remains absent. No install was attempted after this recheck.
- Prepared runtime artifacts rechecked: PAM-enabled libnetconf2 SHA256 `eb5c0322ab8c40ce496244653d1fcd52d036a5c588a640c4f192a8cfb0514d8f`; original library and protected rollback copy both SHA256 `45598c3bca7631d9ea16b4344e7da1c74e60d38b9a428477c43fde07f38a13f0`. The build has `ENABLE_PAM=ON`, `HAVE_LIBPAM`, unresolved PAM API symbols, and resolves `libpam.so.0`.
- Created `scripts/install_pam_backend.sh`. It verifies the prepared build, current library, existing rollback copy/manifest, symlinks and PAM include files; installs an auth/account/password PAM stack; sets root ownership/modes; runs `ldconfig`; checks the installed library and Netopeer2 loader resolution; and provides guarded automatic/manual rollback. It intentionally does not stop or restart services. `bash -n` passed. The script has not been executed; all privileged operations remain pending the user's root terminal.
- Safe runtime tracing was constrained. Ptrace attach was denied. The installed Netopeer2 executable has `cap_net_bind_service`; secure-execution mode strips `LD_LIBRARY_PATH`, so a temporary instrumented libnetconf2 build under `/tmp` did not load. No installed library or source was replaced. The normal Netopeer2 binary was restored and is running with its original invocation.
- The `ietf-ssh-server` feature list is empty (local-user auth features disabled). Live running and candidate exports agree on the replacement server-key reference; startup remains stale. Live candidate cross-module validation passed.
- The old `known_hosts` entry was a separate issue: before replacement it held `SHA256:TeK9wszblTpOdNvxV0OP+WKiJZOWb3vtCoWJNIsau/k`. After installing the independently verified replacement entry, strict host-key checking passed and authentication testing reached the server.

## Tests and current service state

- `yanglint` over combined live candidate keystore and NETCONF server JSON: exit 0.
- Temporary libssh RSA import and public-key compare: `match`, exit 0.
- Strict public-key-only NETCONF session against restored daemon: SSH exit 255; no server hello or RPC reply.
- Keyboard-interactive-only SSH probe: server did not offer the method.
- RESTCONF unauthenticated HTTP/2 GET: HTTP 401, curl exit 0. Authenticated GET remains untested.
- An unprivileged process view initially hid the service PIDs. An elevated inspection at 10:49 UTC confirms Netopeer2 PID 78790 and Rousette PID 2456 are alive, with Rousette listening on `[::1]:10080`. A duplicate Netopeer2 launch attempt was rejected by Sysrepo because the existing server already owns the `ietf-netconf-monitoring` operational subscription; the existing daemon was not stopped or altered. `ssh-keyscan` still reports the expected RSA fingerprint at `127.0.0.1:830`.
- The current accessible Sysrepo CLI still loads the real repository at `/etc/sysrepo` (`sysrepoctl -l` succeeds). The PAM-enabled build and schema validation described above are offline only; no production library or PAM config was changed.
- No configuration datastore changes, host-key generation, or `genkey` retirement were performed.

## Changes and recovery

- Project change: this progress report only.
- Client trust change: replaced only `[127.0.0.1]:830` in `~/.ssh/known_hosts`. Recovery copy: `~/.ssh/known_hosts.pre-netconf-hostkey-v2-20261214` (0600).
- Fresh pre-diagnostic snapshot: `/home/adith/netconf-auth-debug-backup-20261214-1015` (0700); module XML and feature list files are mode 0600. It contains running, candidate and startup `ietf-keystore` and `ietf-netconf-server` exports.
- Earlier backups remain untouched: `~/netconf-final-pre-auth-change-20261214-094235` and `~/netconf-pre-rotation-20261214-085432` (both 0700, contents 0600).
- To restore a service launch after diagnostics, the recorded command is `/usr/local/sbin/netopeer2-server -d -p /tmp/netopeer2-server.pid`; Rousette was checked after each controlled stop and remained available.
- The successful PAM-enabled libnetconf2 build remains in `/tmp/libnetconf2-pam-build-20261214`. Install from the project directory using `sudo bash scripts/install_pam_backend.sh`; this full command requires root. Guarded rollback is `sudo bash scripts/install_pam_backend.sh --rollback`, also requiring root. A fresh process launch must not be attempted while PID 78790 is alive. Temporary auth diagnostic instrumentation was removed.

## Security handling note

During the initial inspection, a preview of the concatenated backup export unintentionally printed the already-compromised `genkey` private-key value into tool output. It was the old key, not `netconf-hostkey-v2`. No replacement-key material, passwords, or RESTCONF credentials were printed. Subsequent inspections used in-memory parsing and omitted secret values. Treat `genkey` as exposed, as already designated.
