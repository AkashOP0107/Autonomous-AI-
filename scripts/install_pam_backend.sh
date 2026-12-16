#!/usr/bin/env bash
# Install or roll back the prepared PAM-enabled libnetconf2 runtime.
#
# ROOT PRIVILEGES REQUIRED: every operation that writes under /usr/local/lib,
# writes under /etc/pam.d, changes installed file ownership/modes, updates the
# dynamic-loader cache, or performs rollback must be run as root. Run from the
# Ubuntu terminal with:
#   sudo bash scripts/install_pam_backend.sh
# Roll back with:
#   sudo bash scripts/install_pam_backend.sh --rollback
# In particular, root is required for mktemp/install/chown/chmod/mv/rm against
# those system paths and for ldconfig. The hash, metadata, ldd, nm, and readelf
# operations are checks; they do not install or change the runtime.
#
# The script deliberately does not stop or restart Netopeer2. The running
# process keeps its already-loaded library; restart only after reviewing the
# successful post-install checks and the separately prepared service recovery
# procedure.

umask 077

readonly ORIGINAL_SHA256="45598c3bca7631d9ea16b4344e7da1c74e60d38b9a428477c43fde07f38a13f0"
readonly PAM_LIBRARY_SHA256="eb5c0322ab8c40ce496244653d1fcd52d036a5c588a640c4f192a8cfb0514d8f"
readonly PAM_CONFIG_SHA256="b047c37d9da3f83c8905ddddd47bb0b9a7d5e2c4f63b18146e4a86c8273ede82"
readonly LIB_TARGET="/usr/local/lib/libnetconf2.so.5.5.2"
readonly LIB_LINK="/usr/local/lib/libnetconf2.so.5"
readonly LIB_DEV_LINK="/usr/local/lib/libnetconf2.so"
readonly PAM_SERVICE="/etc/pam.d/netopeer2.conf"
readonly BACKUP_DIR="/home/adith/netconf-auth-runtime-backup-20261214-1045"
readonly BACKUP_FILE="/home/adith/netconf-auth-runtime-backup-20261214-1045/libnetconf2.so.5.5.2"
readonly BACKUP_MANIFEST="/home/adith/netconf-auth-runtime-backup-20261214-1045/manifest.txt"
readonly BUILD_DIR="/tmp/libnetconf2-pam-build-20261214"
readonly BUILD_LIBRARY="/tmp/libnetconf2-pam-build-20261214/libnetconf2.so.5.5.2"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd -P)"
PAM_TMP=""
LIB_TMP=""
INSTALL_STARTED=0
INSTALL_COMPLETE=0

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    return 1
}

sha256_of() {
    local result
    result="$(sha256sum "$1")" || return 1
    printf '%s\n' "${result%% *}"
}

cleanup_temps() {
    [ -z "$PAM_TMP" ] || rm -f -- "$PAM_TMP"
    [ -z "$LIB_TMP" ] || rm -f -- "$LIB_TMP"
}

restore_original_library() {
    local current_hash restore_tmp
    current_hash="$(sha256_of "$LIB_TARGET")" || return 1
    if [ "$current_hash" = "$ORIGINAL_SHA256" ]; then
        return 0
    fi
    if [ "$current_hash" != "$PAM_LIBRARY_SHA256" ]; then
        printf 'ERROR: installed library has an unexpected checksum; leaving it untouched.\n' >&2
        return 1
    fi

    restore_tmp="$(mktemp /usr/local/lib/.libnetconf2.so.5.5.2.rollback.XXXXXX)" || return 1
    if ! install -o root -g root -m 0644 -- "$BACKUP_FILE" "$restore_tmp"; then
        rm -f -- "$restore_tmp"
        return 1
    fi
    if ! mv -f -- "$restore_tmp" "$LIB_TARGET"; then
        rm -f -- "$restore_tmp"
        return 1
    fi
    ldconfig || return 1
    current_hash="$(sha256_of "$LIB_TARGET")" || return 1
    [ "$current_hash" = "$ORIGINAL_SHA256" ]
}

remove_installed_pam_service() {
    local current_hash
    if [ ! -e "$PAM_SERVICE" ]; then
        return 0
    fi
    current_hash="$(sha256_of "$PAM_SERVICE")" || return 1
    if [ "$current_hash" != "$PAM_CONFIG_SHA256" ]; then
        printf 'ERROR: PAM service file differs from the script-installed version; leaving it untouched.\n' >&2
        return 1
    fi
    rm -f -- "$PAM_SERVICE"
}

rollback_partial_install() {
    local failed=0
    printf 'A post-install step failed; attempting transactional rollback.\n' >&2
    restore_original_library || failed=1
    remove_installed_pam_service || failed=1
    if [ "$failed" -eq 0 ]; then
        printf "Rollback restored the original library and removed this script's PAM service file.\n" >&2
    else
        printf 'Rollback was incomplete. Preserve the current state and inspect it before further action.\n' >&2
    fi
    return "$failed"
}

on_exit() {
    local rc="$1"
    if [ "$rc" -ne 0 ] && [ "$INSTALL_STARTED" -eq 1 ] && [ "$INSTALL_COMPLETE" -eq 0 ]; then
        rollback_partial_install || rc=1
    fi
    cleanup_temps
    return "$rc"
}
trap 'on_exit "$?"' EXIT

check_root() {
    if [ "${EUID:-$(id -u)}" -ne 0 ]; then
        fail "run this script from the approved Ubuntu terminal with sudo; no changes were made."
        return 1
    fi
}

check_commands() {
    local command_name
    for command_name in sha256sum awk grep install ldconfig ldd nm readelf mktemp mv rm stat readlink find chmod chown cat; do
        command -v "$command_name" >/dev/null 2>&1 || {
            fail "required command not found: $command_name"
            return 1
        }
    done
}

check_recovery_copy() {
    local backup_hash backup_mode backup_dir_mode
    [ -d "$BACKUP_DIR" ] || { fail "rollback directory is missing: $BACKUP_DIR"; return 1; }
    [ -f "$BACKUP_FILE" ] || { fail "rollback library is missing: $BACKUP_FILE"; return 1; }
    [ -f "$BACKUP_MANIFEST" ] || { fail "rollback manifest is missing: $BACKUP_MANIFEST"; return 1; }
    backup_hash="$(sha256_of "$BACKUP_FILE")" || { fail "could not hash rollback library"; return 1; }
    [ "$backup_hash" = "$ORIGINAL_SHA256" ] || { fail "rollback library checksum mismatch"; return 1; }
    grep -Fq "SHA256: $ORIGINAL_SHA256" "$BACKUP_MANIFEST" || { fail "rollback manifest checksum does not match"; return 1; }
    grep -Fq 'PAM service /etc/pam.d/netopeer2.conf existed: no' "$BACKUP_MANIFEST" || {
        fail "rollback manifest does not prove the original PAM service file was absent"
        return 1
    }
    backup_mode="$(stat -c '%a' "$BACKUP_FILE")" || return 1
    backup_dir_mode="$(stat -c '%a' "$BACKUP_DIR")" || return 1
    [ "$backup_mode" = "600" ] || { fail "rollback library permissions must remain 0600"; return 1; }
    [ "$backup_dir_mode" = "700" ] || { fail "rollback directory permissions must remain 0700"; return 1; }
}

check_installed_layout() {
    [ -f "$LIB_TARGET" ] || { fail "installed library is missing: $LIB_TARGET"; return 1; }
    [ "$(readlink "$LIB_LINK")" = "libnetconf2.so.5.5.2" ] || { fail "unexpected $LIB_LINK symlink target"; return 1; }
    [ "$(readlink "$LIB_DEV_LINK")" = "libnetconf2.so.5" ] || { fail "unexpected $LIB_DEV_LINK symlink target"; return 1; }
}

check_prepared_build() {
    local build_hash pam_ldd
    [ -f "$BUILD_LIBRARY" ] || { fail "prepared PAM-enabled library is missing: $BUILD_LIBRARY"; return 1; }
    [ -f "$BUILD_DIR/CMakeCache.txt" ] || { fail "prepared build CMakeCache is missing"; return 1; }
    [ -f "$BUILD_DIR/src/config.h" ] || { fail "prepared build config.h is missing"; return 1; }
    grep -Fxq 'ENABLE_PAM:BOOL=ON' "$BUILD_DIR/CMakeCache.txt" || { fail "prepared build was not configured with ENABLE_PAM=ON"; return 1; }
    grep -Fxq '#define HAVE_LIBPAM' "$BUILD_DIR/src/config.h" || { fail "prepared build does not define HAVE_LIBPAM"; return 1; }
    build_hash="$(sha256_of "$BUILD_LIBRARY")" || { fail "could not hash prepared library"; return 1; }
    [ "$build_hash" = "$PAM_LIBRARY_SHA256" ] || { fail "prepared library checksum mismatch"; return 1; }
    pam_ldd="$(ldd "$BUILD_LIBRARY")" || { fail "ldd failed on prepared library"; return 1; }
    printf '%s\n' "$pam_ldd" | grep -Fq 'libpam.so.0 => ' || { fail "prepared library does not resolve libpam.so.0"; return 1; }
    nm -D --undefined-only "$BUILD_LIBRARY" | grep -Eq 'pam_start(@|$)' || { fail "prepared library does not reference pam_start"; return 1; }
    nm -D --undefined-only "$BUILD_LIBRARY" | grep -Eq 'pam_authenticate(@|$)' || { fail "prepared library does not reference pam_authenticate"; return 1; }
    nm -D --undefined-only "$BUILD_LIBRARY" | grep -Eq 'pam_acct_mgmt(@|$)' || { fail "prepared library does not reference pam_acct_mgmt"; return 1; }
    readelf -d "$BUILD_LIBRARY" | grep -Fq 'Library soname: [libnetconf2.so.5]' || { fail "prepared library SONAME does not match the installed ABI"; return 1; }
}

write_pam_service() {
    cat > "$PAM_TMP" <<'PAM_EOF'
#%PAM-1.0
# libnetconf2 uses pam_authenticate(), pam_acct_mgmt(), and, for expired
# passwords, pam_chauthtok(). It does not open a PAM session.
auth    requisite   pam_nologin.so
auth    include     common-auth
account requisite   pam_nologin.so
account include     common-account
password include    common-password
PAM_EOF
}

check_pam_stack_inputs() {
    local module
    for module in pam_nologin.so pam_unix.so pam_deny.so pam_permit.so; do
        if ! find /lib /usr/lib -type f -name "$module" -print -quit 2>/dev/null | grep -q .; then
            fail "required PAM module is missing: $module"
            return 1
        fi
    done
    for file in /etc/pam.d/common-auth /etc/pam.d/common-account /etc/pam.d/common-password; do
        [ -r "$file" ] || { fail "required PAM include is missing or unreadable: $file"; return 1; }
    done
}

verify_installed_runtime() {
    local actual_hash service_hash daemon_ldd library_ldd
    actual_hash="$(sha256_of "$LIB_TARGET")" || { fail "could not hash installed library"; return 1; }
    [ "$actual_hash" = "$PAM_LIBRARY_SHA256" ] || { fail "installed library checksum mismatch"; return 1; }
    service_hash="$(sha256_of "$PAM_SERVICE")" || { fail "could not hash installed PAM service"; return 1; }
    [ "$service_hash" = "$PAM_CONFIG_SHA256" ] || { fail "installed PAM service checksum mismatch"; return 1; }
    [ "$(stat -c '%U:%G:%a' "$LIB_TARGET")" = 'root:root:644' ] || { fail "installed library must be root:root mode 0644"; return 1; }
    [ "$(stat -c '%U:%G:%a' "$PAM_SERVICE")" = 'root:root:644' ] || { fail "PAM service must be root:root mode 0644"; return 1; }
    library_ldd="$(ldd "$LIB_TARGET")" || { fail "ldd failed on installed libnetconf2"; return 1; }
    printf '%s\n' "$library_ldd" | grep -Fq 'libpam.so.0 => ' || { fail "installed library cannot resolve libpam.so.0"; return 1; }
    daemon_ldd="$(ldd /usr/local/sbin/netopeer2-server)" || { fail "ldd failed on Netopeer2"; return 1; }
    printf '%s\n' "$daemon_ldd" | grep -Fq 'libnetconf2.so.5 => /usr/local/lib/libnetconf2.so.5 ' || {
        fail "Netopeer2 does not resolve the installed /usr/local/lib libnetconf2 SONAME"
        return 1
    }
    ldconfig -p | grep -Fq '/usr/local/lib/libnetconf2.so.5' || { fail "ldconfig cache does not contain the installed library"; return 1; }
}

rollback_install() {
    local current_hash service_hash restore_tmp
    check_root || return 1
    check_recovery_copy || return 1
    check_installed_layout || return 1
    current_hash="$(sha256_of "$LIB_TARGET")" || return 1
    [ "$current_hash" = "$PAM_LIBRARY_SHA256" ] || { fail "installed library is not the prepared PAM build; refusing rollback"; return 1; }
    [ -f "$PAM_SERVICE" ] || { fail "installed PAM service file is missing; refusing ambiguous rollback"; return 1; }
    service_hash="$(sha256_of "$PAM_SERVICE")" || return 1
    [ "$service_hash" = "$PAM_CONFIG_SHA256" ] || { fail "PAM service file differs from this install; refusing rollback"; return 1; }

    restore_tmp="$(mktemp /usr/local/lib/.libnetconf2.so.5.5.2.rollback.XXXXXX)" || return 1
    if ! install -o root -g root -m 0644 -- "$BACKUP_FILE" "$restore_tmp"; then
        rm -f -- "$restore_tmp"
        fail "failed to stage the verified rollback library"
        return 1
    fi
    if ! mv -f -- "$restore_tmp" "$LIB_TARGET"; then
        rm -f -- "$restore_tmp"
        fail "failed to atomically restore the original library"
        return 1
    fi
    if ! rm -f -- "$PAM_SERVICE"; then
        fail "original library restored, but failed to remove the installed PAM file"
        return 1
    fi
    ldconfig || { fail "rollback files restored, but ldconfig failed"; return 1; }
    current_hash="$(sha256_of "$LIB_TARGET")" || return 1
    [ "$current_hash" = "$ORIGINAL_SHA256" ] || { fail "restored library checksum mismatch"; return 1; }
    [ ! -e "$PAM_SERVICE" ] || { fail "PAM service file still exists after rollback"; return 1; }
    printf 'Rollback verified. Original library restored; the original backup remains unchanged.\n'
}

install_backend() {
    local original_hash service_text_hash daemon_ldd
    check_commands || return 1
    check_recovery_copy || return 1
    check_installed_layout || return 1
    check_prepared_build || return 1
    check_pam_stack_inputs || return 1
    original_hash="$(sha256_of "$LIB_TARGET")" || { fail "could not hash installed library"; return 1; }
    [ "$original_hash" = "$ORIGINAL_SHA256" ] || { fail "installed library differs from its verified rollback copy; refusing replacement"; return 1; }
    [ ! -e "$PAM_SERVICE" ] || { fail "$PAM_SERVICE already exists; refusing to overwrite it"; return 1; }

    PAM_TMP="$(mktemp /etc/pam.d/.netopeer2.conf.new.XXXXXX)" || { fail "could not stage PAM config under /etc/pam.d"; return 1; }
    write_pam_service || { fail "could not write staged PAM service file"; return 1; }
    service_text_hash="$(sha256_of "$PAM_TMP")" || return 1
    [ "$service_text_hash" = "$PAM_CONFIG_SHA256" ] || { fail "embedded PAM service checksum mismatch"; return 1; }
    chmod 0644 "$PAM_TMP" && chown root:root "$PAM_TMP" || { fail "could not set staged PAM config permissions"; return 1; }

    LIB_TMP="$(mktemp /usr/local/lib/.libnetconf2.so.5.5.2.pam-new.XXXXXX)" || { fail "could not stage library under /usr/local/lib"; return 1; }
    install -o root -g root -m 0644 -- "$BUILD_LIBRARY" "$LIB_TMP" || { fail "could not stage prepared library"; return 1; }

    INSTALL_STARTED=1
    mv -f -- "$PAM_TMP" "$PAM_SERVICE" || { fail "could not atomically install PAM service file"; return 1; }
    PAM_TMP=""
    mv -f -- "$LIB_TMP" "$LIB_TARGET" || { fail "could not atomically install libnetconf2"; return 1; }
    LIB_TMP=""
    ldconfig || { fail "ldconfig failed after installing library"; return 1; }

    verify_installed_runtime || return 1
    daemon_ldd="$(ldd /usr/local/sbin/netopeer2-server)" || return 1
    printf '%s\n' "$daemon_ldd" | grep -F 'libnetconf2.so.5 =>' || return 1
    printf 'PAM-enabled libnetconf2 and /etc/pam.d/netopeer2.conf installed and verified.\n'
    printf 'No service was stopped or restarted. Netopeer2 must be restarted in a controlled step to load the new library.\n'
    printf 'Rollback command: sudo bash %s --rollback\n' "${BASH_SOURCE[0]}"
    INSTALL_COMPLETE=1
}

main() {
    check_root || return 1
    check_commands || return 1
    check_recovery_copy || return 1
    check_installed_layout || return 1
    case "${1:-}" in
        "") install_backend ;;
        --rollback) rollback_install ;;
        *)
            printf 'Usage: sudo bash %s [--rollback]\n' "${BASH_SOURCE[0]}" >&2
            return 2
            ;;
    esac
}

main "$@"
