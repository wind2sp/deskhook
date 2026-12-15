"""작업 표시줄이 창 아이콘을 늘 찾게 하기 (Windows).

프로세스에 SetCurrentProcessExplicitAppUserModelID로 앱 ID를 정해 두면, 작업 표시줄은 그 ID로
아이콘을 찾는다. 같은 ID를 가진 바로 가기가 없으면 아이콘을 못 찾고 기본 창 모양을 보일 때가 있다
(로그인 때 트레이로 시작한 뒤 창을 열 때, 아이콘 캐시가 비었을 때 등).
그래서 창 자체에 앱 ID와 다시 실행할 명령·아이콘·이름을 붙여 둔다
(SHGetPropertyStoreForWindow + System.AppUserModel.* 속성). pywin32 없이 ctypes로 부른다.
"""
from __future__ import annotations

import sys
from pathlib import Path

from .common import APP_ID, resource

_FMTID = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"   # PKEY_AppUserModel_*
_PID_RELAUNCH_COMMAND = 2
_PID_RELAUNCH_ICON = 3
_PID_RELAUNCH_NAME = 4
_PID_ID = 5


def _targets() -> tuple[str, str] | None:
    """(다시 실행 명령, 아이콘 자원) — 빌드한 exe면 exe 자신, 소스면 python + app.ico."""
    if getattr(sys, "frozen", False):
        exe = str(Path(sys.executable).resolve())
        return f'"{exe}"', f"{exe},0"
    ico = resource("assets", "app.ico")
    main = Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] else None
    if not ico.is_file() or main is None or not main.is_file():
        return None
    return f'"{Path(sys.executable).resolve()}" "{main}"', f"{ico},0"


def apply(hwnd: int) -> bool:
    """창(hwnd)에 작업 표시줄 정보를 붙인다. 실패해도 프로그램은 그대로 돈다."""
    if sys.platform != "win32" or not hwnd:
        return False
    t = _targets()
    if t is None:
        return False
    command, icon = t
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD),
                        ("d4", ctypes.c_ubyte * 8)]

        class PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):          # VT_LPWSTR만 쓴다
            _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                        ("r3", ctypes.c_ushort), ("pwsz", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

        ole32 = ctypes.OleDLL("ole32")
        shell32 = ctypes.OleDLL("shell32")

        def guid(s: str) -> GUID:
            g = GUID()
            ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
            return g

        iid = guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")   # IID_IPropertyStore
        store = ctypes.c_void_p()
        shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(store))
        if not store:
            return False
        vtbl = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0],
                           ctypes.POINTER(ctypes.c_void_p))
        HRESULT = ctypes.HRESULT
        set_value = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
                                       ctypes.POINTER(PROPVARIANT))(vtbl[6])
        commit = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p)(vtbl[7])
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        fmtid = guid(_FMTID)
        try:
            # 다시 실행 정보 먼저, 앱 ID는 마지막에(문서 권장 순서)
            for pid, val in ((_PID_RELAUNCH_COMMAND, command), (_PID_RELAUNCH_ICON, icon),
                             (_PID_RELAUNCH_NAME, "Deskhook"), (_PID_ID, APP_ID)):
                key = PROPERTYKEY(fmtid, pid)
                pv = PROPVARIANT(vt=31, pwsz=val)       # VT_LPWSTR
                set_value(store, ctypes.byref(key), ctypes.byref(pv))
            commit(store)
        finally:
            release(store)
        return True
    except Exception:
        return False
