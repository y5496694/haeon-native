"""Aiedue store session scoped to this Windows user. Never store the password."""

import ctypes
import os
from ctypes import wintypes as w

from spec import require

TARGET = "HaeonNative/aiedue.ddns.net/appstore"


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", w.DWORD),
        ("Type", w.DWORD),
        ("TargetName", w.LPWSTR),
        ("Comment", w.LPWSTR),
        ("LastWritten", w.FILETIME),
        ("Size", w.DWORD),
        ("Blob", ctypes.c_void_p),
        ("Persist", w.DWORD),
        ("Count", w.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("Alias", w.LPWSTR),
        ("User", w.LPWSTR),
    ]


def vault(action, token=None):
    if os.name != "nt":
        require(action == "read", "Use HAEON_AIEDUE_TOKEN outside Windows.")
        return None
    api = ctypes.WinDLL("advapi32", use_last_error=True)
    ptr = ctypes.POINTER(Credential)
    api.CredReadW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, ctypes.POINTER(ptr))
    api.CredWriteW.argtypes = (ptr, w.DWORD)
    api.CredDeleteW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD)
    api.CredFree.argtypes = (ctypes.c_void_p,)
    api.CredFree.restype = None
    if action == "write":
        raw = token.encode("utf8")
        require(0 < len(raw) <= 2560, "Unexpected store token size.")
        data = ctypes.create_string_buffer(raw)
        record = Credential(
            Type=1,
            TargetName=TARGET,
            User="Aiedue Appstore",
            Persist=2,
            Size=len(raw),
            Blob=ctypes.cast(data, ctypes.c_void_p),
        )
        try:
            require(api.CredWriteW(ctypes.byref(record), 0), "Windows credential write failed.")
        finally:
            ctypes.memset(data, 0, len(data))
        return True
    if action == "delete":
        return bool(api.CredDeleteW(TARGET, 1, 0) or ctypes.get_last_error() == 1168)
    require(action == "read", "Unknown credential operation")
    result = ptr()
    if not api.CredReadW(TARGET, 1, 0, ctypes.byref(result)):
        require(ctypes.get_last_error() == 1168, "Windows credential read failed.")
        return None
    try:
        return ctypes.string_at(result.contents.Blob, result.contents.Size).decode("utf8")
    finally:
        api.CredFree(result)
