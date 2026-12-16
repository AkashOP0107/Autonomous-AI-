"""Strict NETCONF client authentication shared by project integrations."""

from __future__ import annotations

import os
import stat
from pathlib import Path


def netconf_connection_options() -> dict:
    """Return key-only SSH options with mandatory server host-key checking."""
    verification = os.getenv("NETCONF_HOSTKEY_VERIFY", "true").strip().lower()
    if verification in {"0", "false", "no", "off"}:
        raise RuntimeError("NETCONF host-key verification cannot be disabled.")

    username = os.getenv("NETCONF_USERNAME")
    if not username:
        raise RuntimeError("Required environment variable NETCONF_USERNAME is missing.")

    key_path = Path(
        os.path.expanduser(os.getenv("NETCONF_KEYFILE", "~/.ssh/netconf_ai"))
    )
    try:
        key_stat = key_path.stat()
    except OSError as error:
        raise RuntimeError("NETCONF client private key is unavailable.") from error
    if not stat.S_ISREG(key_stat.st_mode):
        raise RuntimeError("NETCONF client key path must be a regular file.")
    if key_stat.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise RuntimeError("NETCONF client private key permissions must be 600 or stricter.")

    options = {
        "host": os.getenv("NETCONF_HOST", "127.0.0.1"),
        "port": int(os.getenv("NETCONF_PORT", "830")),
        "username": username,
        "key_filename": str(key_path),
        "allow_agent": False,
        "look_for_keys": False,
        "hostkey_verify": True,
        "timeout": 20,
    }
    passphrase = os.getenv("NETCONF_KEY_PASSPHRASE")
    if passphrase:
        options["password"] = passphrase
    return options
