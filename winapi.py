"""Cienka warstwa nad WinAPI: okna, monitory i procesy (bez zewnętrznych bibliotek)."""
import ctypes
import os
from ctypes import wintypes as w
from dataclasses import dataclass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

WNDENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", w.DWORD),
        ("cntThreads", w.DWORD), ("th32ParentProcessID", w.DWORD),
        ("pcPriClassBase", w.LONG), ("dwFlags", w.DWORD), ("szExeFile", w.WCHAR * 260),
    ]


def _sig(dll, name, restype, *argtypes):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = restype, argtypes
    return fn


_EnumWindows = _sig(user32, "EnumWindows", w.BOOL, WNDENUMPROC, w.LPARAM)
_EnumChildWindows = _sig(user32, "EnumChildWindows", w.BOOL, w.HWND, WNDENUMPROC, w.LPARAM)
_EnumDisplayMonitors = _sig(user32, "EnumDisplayMonitors", w.BOOL, w.HDC, ctypes.c_void_p, MONITORENUMPROC, w.LPARAM)
_GetMonitorInfo = _sig(user32, "GetMonitorInfoW", w.BOOL, w.HMONITOR, ctypes.POINTER(MONITORINFO))
_MonitorFromWindow = _sig(user32, "MonitorFromWindow", w.HMONITOR, w.HWND, w.DWORD)
_IsWindow = _sig(user32, "IsWindow", w.BOOL, w.HWND)
_IsWindowVisible = _sig(user32, "IsWindowVisible", w.BOOL, w.HWND)
_IsIconic = _sig(user32, "IsIconic", w.BOOL, w.HWND)
_IsZoomed = _sig(user32, "IsZoomed", w.BOOL, w.HWND)
_IsHungAppWindow = _sig(user32, "IsHungAppWindow", w.BOOL, w.HWND)
_GetWindow = _sig(user32, "GetWindow", w.HWND, w.HWND, w.UINT)
_GetWindowLong = _sig(user32, "GetWindowLongPtrW", ctypes.c_ssize_t, w.HWND, ctypes.c_int)
_GetWindowText = _sig(user32, "GetWindowTextW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
_GetClassName = _sig(user32, "GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
_GetWindowRect = _sig(user32, "GetWindowRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
_GetPid = _sig(user32, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
_ShowWindow = _sig(user32, "ShowWindow", w.BOOL, w.HWND, ctypes.c_int)
_SetWindowPos = _sig(user32, "SetWindowPos", w.BOOL, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int,
                     ctypes.c_int, ctypes.c_int, w.UINT)
_PostMessage = _sig(user32, "PostMessageW", w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_FindWindow = _sig(user32, "FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR)
_SetForegroundWindow = _sig(user32, "SetForegroundWindow", w.BOOL, w.HWND)
_DwmGet = _sig(dwmapi, "DwmGetWindowAttribute", ctypes.c_long, w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD)

_OpenProcess = _sig(kernel32, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
_CloseHandle = _sig(kernel32, "CloseHandle", w.BOOL, w.HANDLE)
_TerminateProcess = _sig(kernel32, "TerminateProcess", w.BOOL, w.HANDLE, w.UINT)
_QueryImage = _sig(kernel32, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))
_GetAumid = _sig(kernel32, "GetApplicationUserModelId", w.LONG, w.HANDLE, ctypes.POINTER(w.UINT), w.LPWSTR)
_Snapshot = _sig(kernel32, "CreateToolhelp32Snapshot", w.HANDLE, w.DWORD, w.DWORD)
_ProcFirst = _sig(kernel32, "Process32FirstW", w.BOOL, w.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
_ProcNext = _sig(kernel32, "Process32NextW", w.BOOL, w.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
_CreateMutex = _sig(kernel32, "CreateMutexW", w.HANDLE, ctypes.c_void_p, w.BOOL, w.LPCWSTR)

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_THICKFRAME, WS_EX_TOOLWINDOW = 0x00040000, 0x00000080
GW_OWNER = 4
SW_MAXIMIZE, SW_SHOWNOACTIVATE, SW_MINIMIZE, SW_RESTORE = 3, 4, 6, 9
SWP_NOSIZE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x4, 0x10
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
PROCESS_TERMINATE, PROCESS_QUERY_LIMITED = 0x0001, 0x1000
INVALID_HANDLE = ctypes.c_void_p(-1).value


def set_dpi_aware():
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per-monitor v2
    except (AttributeError, OSError):
        user32.SetProcessDPIAware()


# ---------------------------------------------------------------- monitory

@dataclass
class Monitor:
    key: str          # "main", "side1", "side2"...
    work: tuple       # (x, y, szerokość, wysokość) bez paska zadań
    handle: int

    @property
    def label(self):
        kind = "Główny" if self.key == "main" else f"Boczny {self.key[4:]}"
        return f"{kind} ({self.work[2]}×{self.work[3]})"


def monitors():
    found = []

    def cb(handle, _dc, _rect, _param):
        info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
        if _GetMonitorInfo(handle, ctypes.byref(info)):
            r = info.rcWork
            found.append((not info.dwFlags & 1, r.left, r.top, r.right - r.left, r.bottom - r.top, handle))
        return True

    _EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    found.sort()
    return [Monitor("main" if i == 0 else f"side{i}", tuple(m[1:5]), m[5]) for i, m in enumerate(found)]


def monitor_by_key(key):
    """Gdy zapisany monitor jest odłączony, używamy głównego."""
    mons = monitors()
    return next((m for m in mons if m.key == key), mons[0])


# ---------------------------------------------------------------- procesy

def processes():
    """Lista (pid, nazwa.exe)."""
    snap = _Snapshot(0x2, 0)
    if snap == INVALID_HANDLE:
        return []
    out = []
    entry = PROCESSENTRY32W(dwSize=ctypes.sizeof(PROCESSENTRY32W))
    try:
        ok = _ProcFirst(snap, ctypes.byref(entry))
        while ok:
            out.append((entry.th32ProcessID, entry.szExeFile))
            ok = _ProcNext(snap, ctypes.byref(entry))
    finally:
        _CloseHandle(snap)
    return out


def terminate(pid):
    h = _OpenProcess(PROCESS_TERMINATE, False, pid)
    if not h:
        return False
    try:
        return bool(_TerminateProcess(h, 0))
    finally:
        _CloseHandle(h)


def process_info(pid):
    """(pełna ścieżka exe, AppUserModelID aplikacji ze Sklepu albo '')."""
    h = _OpenProcess(PROCESS_QUERY_LIMITED, False, pid)
    if not h:
        return "", ""
    try:
        buf, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        path = buf.value if _QueryImage(h, 0, buf, ctypes.byref(size)) else ""
        abuf, alen = ctypes.create_unicode_buffer(256), w.UINT(256)
        aumid = abuf.value if _GetAumid(h, ctypes.byref(alen), abuf) == 0 else ""
        return path, aumid
    finally:
        _CloseHandle(h)


# ---------------------------------------------------------------- okna

@dataclass
class Window:
    hwnd: int
    title: str
    pid: int
    path: str
    aumid: str

    @property
    def exe(self):
        return os.path.basename(self.path).lower()


def _pid_of(hwnd):
    pid = w.DWORD()
    _GetPid(hwnd, ctypes.byref(pid))
    return pid.value


def _text(fn, hwnd):
    buf = ctypes.create_unicode_buffer(512)
    fn(hwnd, buf, 512)
    return buf.value


def _cloaked(hwnd):
    val = w.DWORD()
    _DwmGet(hwnd, DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val))
    return bool(val.value)


def is_alive(hwnd):
    return bool(_IsWindow(hwnd) and _IsWindowVisible(hwnd))


def is_resizable(hwnd):
    return bool(_GetWindowLong(hwnd, GWL_STYLE) & WS_THICKFRAME)


def list_windows():
    """Zwykłe okna użytkownika, od wierzchniego do spodniego."""
    handles = []

    def collect(hwnd, _):
        handles.append(hwnd)
        return True

    _EnumWindows(WNDENUMPROC(collect), 0)
    out, cache = [], {}
    for hwnd in handles:
        if not _IsWindowVisible(hwnd) or _GetWindow(hwnd, GW_OWNER) or _cloaked(hwnd):
            continue
        if _GetWindowLong(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            continue
        title, cls, pid = _text(_GetWindowText, hwnd), _text(_GetClassName, hwnd), _pid_of(hwnd)
        if not title or cls == "Progman" or pid == os.getpid():
            continue
        if cls == "ApplicationFrameWindow":
            # Aplikacje UWP: właściwy proces siedzi w oknie potomnym.
            children = []

            def child(c, _):
                children.append(_pid_of(c))
                return True

            _EnumChildWindows(hwnd, WNDENUMPROC(child), 0)
            pid = next((p for p in children if p != pid), pid)
        if pid not in cache:
            cache[pid] = process_info(pid)
        path, aumid = cache[pid]
        if path and os.path.basename(path).lower() != "textinputhost.exe":
            out.append(Window(hwnd, title, pid, path, aumid))
    return out


def _raw_rect(hwnd):
    r = w.RECT()
    _GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def _frame(hwnd):
    """Widoczne krawędzie okna (bez niewidzialnej ramki Windows)."""
    r = w.RECT()
    if _DwmGet(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        return _raw_rect(hwnd)
    return r.left, r.top, r.right, r.bottom


def visible_rect(hwnd):
    left, top, right, bottom = _frame(hwnd)
    return left, top, right - left, bottom - top


def window_state(hwnd):
    return "min" if _IsIconic(hwnd) else "max" if _IsZoomed(hwnd) else "normal"


def window_monitor(hwnd):
    handle, mons = _MonitorFromWindow(hwnd, 2), monitors()
    return next((m for m in mons if m.handle == handle), mons[0])


def minimize(hwnd):
    _ShowWindow(hwnd, SW_MINIMIZE)


def request_close(hwnd):
    """To samo co kliknięcie krzyżyka - program może zapytać o zapis."""
    return bool(_PostMessage(hwnd, 0x0010, 0, 0))


def place(hwnd, rect, maximize=False):
    """Ustawia widoczną część okna dokładnie w prostokącie (x, y, szer., wys.)."""
    if _IsHungAppWindow(hwnd):
        return False
    if _IsIconic(hwnd) or _IsZoomed(hwnd):
        _ShowWindow(hwnd, SW_RESTORE)
        if _IsZoomed(hwnd):  # zminimalizowane okno wróciło jako zmaksymalizowane
            _ShowWindow(hwnd, SW_RESTORE)
    x, y, cx, cy = rect
    flags = SWP_NOZORDER | SWP_NOACTIVATE
    if not is_resizable(hwnd):
        return bool(_SetWindowPos(hwnd, None, x, y, 0, 0, flags | SWP_NOSIZE))
    ok = _SetWindowPos(hwnd, None, x, y, cx, cy, flags)
    raw, frame = _raw_rect(hwnd), _frame(hwnd)
    dl, dt, dr, db = (frame[0] - raw[0], frame[1] - raw[1], raw[2] - frame[2], raw[3] - frame[3])
    ok = _SetWindowPos(hwnd, None, x - dl, y - dt, cx + dl + dr, cy + dt + db, flags) and ok
    if maximize:
        _ShowWindow(hwnd, SW_MAXIMIZE)
    return bool(ok)


# ---------------------------------------------------------------- jedna instancja

def acquire_single_instance(name):
    handle = _CreateMutex(None, False, name)
    return handle if handle and ctypes.get_last_error() != 183 else None


_CreateEvent = _sig(kernel32, "CreateEventW", w.HANDLE, ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR)
_OpenEvent = _sig(kernel32, "OpenEventW", w.HANDLE, w.DWORD, w.BOOL, w.LPCWSTR)
_SetEvent = _sig(kernel32, "SetEvent", w.BOOL, w.HANDLE)
_WaitForSingleObject = _sig(kernel32, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)


def create_signal(name):
    return _CreateEvent(None, False, False, name)


def wait_signal(handle):
    return _WaitForSingleObject(handle, 0xFFFFFFFF) == 0


def send_signal(name):
    """Prosi działający program o pokazanie okna. False, gdy nikt nie słucha."""
    h = _OpenEvent(0x0002, False, name)
    if not h:
        return False
    user32.AllowSetForegroundWindow(w.DWORD(0xFFFFFFFF))
    _SetEvent(h)
    _CloseHandle(h)
    return True


def wait_released(name, seconds):
    """Czeka, aż inna kopia programu się zamknie i zwolni nazwę."""
    for _ in range(int(seconds * 10)):
        handle = _CreateMutex(None, False, name)
        free = ctypes.get_last_error() != 183
        _CloseHandle(handle)
        if free:
            return True
        kernel32.Sleep(w.DWORD(100))
    return False


def window_size(width, height):
    """Rozmiar okna w jednostkach logicznych, przycięty do małych ekranów i dużego skalowania."""
    scale = user32.GetDpiForSystem() / 96
    _, _, cx, cy = monitors()[0].work
    return min(width, int(cx / scale) - 16), min(height, int(cy / scale) - 16)


def dock(hwnd, side):
    """Przewodnik: okno na wierzchu przy lewej lub prawej krawędzi. Puste side = środek i normalna kolejność."""
    x, y, cx, cy = monitors()[0].work
    _, _, width, height = visible_rect(hwnd)
    left = {"left": x, "right": x + cx - width}.get(side, x + (cx - width) // 2)
    _SetWindowPos(hwnd, -1 if side else -2, max(x, left), max(y, y + (cy - height) // 2), 0, 0,
                  SWP_NOSIZE | SWP_NOACTIVATE)


def message(title, text):
    user32.MessageBoxW(None, text, title, 0x40)


def to_front(hwnd):
    if _IsIconic(hwnd):
        _ShowWindow(hwnd, SW_RESTORE)
    _SetForegroundWindow(hwnd)


def round_corners(hwnd):
    pref = ctypes.c_int(2)  # DWMWCP_ROUND, działa od Windows 11
    dwmapi.DwmSetWindowAttribute(w.HWND(hwnd), 33, ctypes.byref(pref), 4)


_SendMessage = _sig(user32, "SendMessageW", ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_LoadImage = _sig(user32, "LoadImageW", w.HANDLE, w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT)


def own_window(title):
    """Uchwyt okna tego procesu, także ukrytego."""
    found = []

    def cb(hwnd, _):
        if _pid_of(hwnd) == os.getpid() and _text(_GetWindowText, hwnd) == title:
            found.append(hwnd)
        return True

    _EnumWindows(WNDENUMPROC(cb), 0)
    return found[0] if found else None


def set_icon(hwnd, path):
    for kind, size in ((0, 16), (1, 32)):  # mała i duża ikona
        icon = _LoadImage(None, path, 1, size, size, 0x10)
        if icon:
            _SendMessage(hwnd, 0x0080, kind, icon)


def set_app_id(name):
    """Własna ikona na pasku zadań zamiast ikony Pythona."""
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(name))


def focus_window(title):
    hwnd = _FindWindow(None, title)
    if hwnd:
        _ShowWindow(hwnd, SW_RESTORE)
        _SetForegroundWindow(hwnd)
