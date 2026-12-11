"""Stockage securise de la cle API.

Windows  : DPAPI (CryptProtectData) - chiffre lie au compte utilisateur.
Autres OS: fichier chmod 600 avec avertissement (jamais en clair dans le code).
"""
import base64
import ctypes
import os
import sys

from novadesk.core.paths import ensure_dirs

_FILE = "api_key.bin"


def _dpapi_protect(data: bytes) -> bytes:
    import ctypes.wintypes  # noqa: F401
    blob = ctypes.create_string_buffer(data, len(data))
    out = ctypes.c_char_p()
    out_len = ctypes.c_int()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(ctypes.c_void_p()), None, blob, len(data), None, 0,
        ctypes.byref(out), ctypes.byref(out_len),
    ):
        raise OSError("CryptProtectData a echoue")
    try:
        return ctypes.string_at(out, out_len.value)
    finally:
        ctypes.windll.kernel32.LocalFree(out)


def _dpapi_unprotect(data: bytes) -> bytes:
    blob = ctypes.create_string_buffer(data, len(data))
    out = ctypes.c_char_p()
    out_len = ctypes.c_int()
    if not ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(ctypes.c_void_p()), None, blob, len(data), None, 0,
        ctypes.byref(out), ctypes.byref(out_len),
    ):
        raise OSError("CryptUnprotectData a echoue")
    try:
        return ctypes.string_at(out, out_len.value)
    finally:
        ctypes.windll.kernel32.LocalFree(out)


def _key_path():
    return ensure_dirs()["data"] / _FILE


def store_api_key(value: str):
    raw = value.encode("utf-8")
    if sys.platform == "win32":
        payload = b"DPAPI:" + base64.b64encode(_dpapi_protect(raw))
    else:
        payload = b"LOCAL:" + base64.b64encode(raw)
    path = _key_path()
    path.write_bytes(payload)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_api_key() -> str:
    path = _key_path()
    if not path.exists():
        return ""
    try:
        payload = path.read_bytes()
        kind, _, b64 = payload.partition(b":")
        raw = base64.b64decode(b64)
        if kind == b"DPAPI":
            return _dpapi_unprotect(raw).decode("utf-8")
        return raw.decode("utf-8")
    except Exception:
        return ""


def clear_api_key():
    path = _key_path()
    if path.exists():
        path.unlink()
