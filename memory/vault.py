"""Credential vault — passwords live in Windows Credential Manager via keyring.

Never plain text in a file. SHALINI reads a stored password only when it genuinely
needs to log in, and that path is gated by the safety confirm step. Better still:
prefer the persistent browser profile (log in once by hand) so passwords rarely
need to be typed at all.
"""

import keyring

import config

LEGACY_SERVICE = "jarvis"


def set_password(account: str, password: str) -> str:
    keyring.set_password(config.KEYRING_SERVICE, account, password)
    return f"Stored credentials for {account}."


def get_password(account: str):
    # Check primary SHALINI namespace
    val = keyring.get_password(config.KEYRING_SERVICE, account)
    if val is not None:
        return val
    # Fallback to legacy namespace for backward compatibility
    if config.KEYRING_SERVICE != LEGACY_SERVICE:
        legacy_val = keyring.get_password(LEGACY_SERVICE, account)
        if legacy_val is not None:
            # Migrate to new namespace
            try:
                keyring.set_password(config.KEYRING_SERVICE, account, legacy_val)
            except Exception:
                pass
            return legacy_val
    return None


def delete_password(account: str):
    try:
        keyring.delete_password(config.KEYRING_SERVICE, account)
    except Exception:
        pass
    if config.KEYRING_SERVICE != LEGACY_SERVICE:
        try:
            keyring.delete_password(LEGACY_SERVICE, account)
        except Exception:
            pass
    return f"Removed credentials for {account}."
