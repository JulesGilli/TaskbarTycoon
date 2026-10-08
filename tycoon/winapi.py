"""Tout ce qui parle à Windows (doit être importé avant de créer la fenêtre Tk)."""
import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]

HWND_TOPMOST = wintypes.HWND(-1)
SWP_FLAGS = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def taskbar_rect():
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    r = wintypes.RECT()
    if hwnd and user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return r.left, r.top, r.right, r.bottom
    return None


def virtual_screen():
    """(x, y, largeur, hauteur) du bureau virtuel, tous écrans compris."""
    return tuple(user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))


def foreground_is_fullscreen(own_hwnd):
    """Vrai si la fenêtre active couvre tout l'écran où se trouve le jeu (vidéo, jeu...)."""
    fg = user32.GetForegroundWindow()
    if not fg:
        return False
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(fg, buf, 256)
    if buf.value in ("WorkerW", "Progman", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return False
    mon = user32.MonitorFromWindow(fg, 2)
    if own_hwnd and mon != user32.MonitorFromWindow(own_hwnd, 2):
        return False
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(mi)
    if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False
    r = wintypes.RECT()
    user32.GetWindowRect(fg, ctypes.byref(r))
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


def set_topmost(win):
    try:
        user32.SetWindowPos(int(win.wm_frame(), 16), HWND_TOPMOST, 0, 0, 0, 0, SWP_FLAGS)
    except Exception:
        pass


def single_instance(name="TaskbarTycoon_SingleInstance"):
    """Renvoie un handle à garder en vie, ou None si le jeu tourne déjà."""
    handle = kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == 183:   # ERROR_ALREADY_EXISTS
        return None
    return handle
