"""Thin wrapper around the macOS `security` CLI for storing small secrets
(API keys, persisted browser session blobs) in the login Keychain instead of
plaintext files.

Each entry is a "generic password" identified by a service name. Values are
base64-encoded before storage so multi-line / binary-ish JSON blobs (browser
storage_state dumps) survive the round trip intact.
"""
import base64
import subprocess
from typing import Optional

SERVICE_PREFIX = "ai-usage-dashboard"


def _service(name: str) -> str:
    return f"{SERVICE_PREFIX}:{name}"


def set_secret(name: str, value: str, account: str = "default") -> None:
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    # -U updates in place if an entry for this service/account already exists.
    subprocess.run(
        [
            "security", "add-generic-password",
            "-a", account,
            "-s", _service(name),
            "-w", encoded,
            "-U",
        ],
        check=True,
        capture_output=True,
    )


def get_secret(name: str, account: str = "default") -> Optional[str]:
    try:
        result = subprocess.run(
            [
                "security", "find-generic-password",
                "-a", account,
                "-s", _service(name),
                "-w",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    encoded = result.stdout.strip()
    if not encoded:
        return None
    return base64.b64decode(encoded).decode("utf-8")


def delete_secret(name: str, account: str = "default") -> None:
    subprocess.run(
        [
            "security", "delete-generic-password",
            "-a", account,
            "-s", _service(name),
        ],
        capture_output=True,
    )
