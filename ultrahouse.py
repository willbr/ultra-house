"""ultrahouse — zero-dependency Windows GUI automation primitives.

Windows, keyboard, mouse, screen capture, and image template matching
built directly on user32 / gdi32 / gdiplus via ctypes. No pip deps.

Callers own all timing (no sleeps inside library ops except inside
move_mouse's lerp and move_and_click's tiny settle pause). Paths passed
to image loaders are used as-is — absolute, or resolved by Windows
against the current working directory.
"""

import ctypes
from ctypes import wintypes
import os
import time
import struct

# ====================== DLL HANDLES ======================
user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
gdiplus = ctypes.WinDLL('gdiplus', use_last_error=True)

EnumWindowsProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
)


class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]


class GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ('GdiplusVersion', ctypes.c_uint32),
        ('DebugEventCallback', ctypes.c_void_p),
        ('SuppressBackgroundThread', wintypes.BOOL),
        ('SuppressExternalCodecs', wintypes.BOOL),
    ]


class GpRect(ctypes.Structure):
    _fields_ = [
        ('X', ctypes.c_int), ('Y', ctypes.c_int),
        ('Width', ctypes.c_int), ('Height', ctypes.c_int),
    ]


class BitmapData(ctypes.Structure):
    _fields_ = [
        ('Width', ctypes.c_uint),
        ('Height', ctypes.c_uint),
        ('Stride', ctypes.c_int),
        ('PixelFormat', ctypes.c_int),
        ('Scan0', ctypes.c_void_p),
        ('Reserved', ctypes.c_size_t),
    ]


# ====================== BINDINGS ======================
user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.keybd_event.argtypes = [
    wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_void_p
]
user32.keybd_event.restype = None
user32.mouse_event.argtypes = [
    wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
    wintypes.DWORD, ctypes.c_void_p
]
user32.mouse_event.restype = None
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.BitBlt.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
]
gdi32.BitBlt.restype = wintypes.BOOL
gdi32.GetDIBits.argtypes = [
    wintypes.HDC, wintypes.HBITMAP, ctypes.c_uint, ctypes.c_uint,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL

gdiplus.GdiplusStartup.argtypes = [
    ctypes.POINTER(ctypes.c_ulonglong),
    ctypes.POINTER(GdiplusStartupInput),
    ctypes.c_void_p,
]
gdiplus.GdiplusStartup.restype = ctypes.c_uint32
gdiplus.GdipCreateBitmapFromFile.argtypes = [
    wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
]
gdiplus.GdipCreateBitmapFromFile.restype = ctypes.c_uint32
gdiplus.GdipGetImageWidth.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint)]
gdiplus.GdipGetImageWidth.restype = ctypes.c_uint32
gdiplus.GdipGetImageHeight.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint)]
gdiplus.GdipGetImageHeight.restype = ctypes.c_uint32
gdiplus.GdipBitmapLockBits.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(GpRect), ctypes.c_uint, ctypes.c_int,
    ctypes.POINTER(BitmapData),
]
gdiplus.GdipBitmapLockBits.restype = ctypes.c_uint32
gdiplus.GdipBitmapUnlockBits.argtypes = [ctypes.c_void_p, ctypes.POINTER(BitmapData)]
gdiplus.GdipBitmapUnlockBits.restype = ctypes.c_uint32
gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]
gdiplus.GdipDisposeImage.restype = ctypes.c_uint32

# ====================== CONSTANTS ======================
VK_CONTROL = 0x11
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_S = ord('S')
VK_W = ord('W')
KEYEVENTF_KEYUP = 0x0002
SW_RESTORE = 9

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

PixelFormat24bppRGB = 0x00021808
ImageLockModeRead = 1

MOVE_STEP_INTERVAL = 0.01  # Target ~100 steps/sec when lerping
CLICK_SETTLE_DELAY = 0.05  # Tiny pause after moving before clicking

# ====================== DPI AWARENESS ======================
# Must happen before any HDC/HWND work so BitBlt returns physical pixels
# and coordinates match what SetCursorPos expects on scaled monitors.
# DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4.
try:
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
    user32.SetProcessDpiAwarenessContext(-4)
except (AttributeError, OSError):
    try:
        user32.SetProcessDPIAware()  # Vista+ fallback (system-wide DPI only)
    except Exception:
        pass


# ====================== WINDOWS ======================
def get_window_title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return ''
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def get_window_class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def enumerate_windows(visible_only=True):
    """Return [(hwnd, title, class_name)] for top-level windows.
    By default only visible windows are included."""
    results = []

    def callback(hwnd, _):
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        results.append((hwnd, get_window_title(hwnd), get_window_class(hwnd)))
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return results


def activate_window(hwnd):
    """Bring `hwnd` to the foreground (restoring if minimized). Does NOT
    sleep — the caller should wait as much as it needs before sending input."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if not user32.SetForegroundWindow(hwnd):
        err = ctypes.get_last_error()
        if err:
            raise OSError(f"SetForegroundWindow failed (error {err})")
        raise OSError("SetForegroundWindow refused (Windows blocked focus change)")


# ====================== KEYBOARD ======================
def press_key(vk):
    user32.keybd_event(vk, 0, 0, None)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, None)


def press_combo(modifier_vk, key_vk):
    user32.keybd_event(modifier_vk, 0, 0, None)
    user32.keybd_event(key_vk, 0, 0, None)
    user32.keybd_event(key_vk, 0, KEYEVENTF_KEYUP, None)
    user32.keybd_event(modifier_vk, 0, KEYEVENTF_KEYUP, None)


def abort_requested():
    """True if Esc is currently held (via GetAsyncKeyState).
    Call once at startup to clear any pre-existing latched state."""
    return bool(user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)


# ====================== MOUSE ======================
def get_cursor_pos():
    p = POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def move_mouse(x, y, duration=0):
    """Move cursor to (x, y). `duration` in seconds animates the move as a
    linear interpolation from the current position; 0 (the default)
    teleports immediately."""
    x, y = int(x), int(y)
    if duration <= 0:
        user32.SetCursorPos(x, y)
        return

    sx, sy = get_cursor_pos()
    if (sx, sy) == (x, y):
        return

    steps = max(1, int(round(duration / MOVE_STEP_INTERVAL)))
    for i in range(1, steps + 1):
        t = i / steps
        user32.SetCursorPos(int(sx + (x - sx) * t), int(sy + (y - sy) * t))
        if i < steps:
            time.sleep(MOVE_STEP_INTERVAL)


def click_mouse(button='left'):
    if button == 'left':
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    elif button == 'right':
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    else:
        raise ValueError(f"Unknown button: {button!r}")
    user32.mouse_event(down, 0, 0, 0, None)
    user32.mouse_event(up, 0, 0, 0, None)


def move_and_click(x, y, button='left', duration=0):
    move_mouse(x, y, duration=duration)
    time.sleep(CLICK_SETTLE_DELAY)
    click_mouse(button)


# ====================== SCREEN CAPTURE ======================
# Pixel buffers are packed 24-bit BGR, top-down. Stride (bytes per row) is
# just width * 3 after any padding has been stripped.

def virtual_screen_bounds():
    """Return (x, y, w, h) covering all monitors. x or y may be negative if
    a monitor sits to the left of or above the primary."""
    return (user32.GetSystemMetrics(SM_XVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_YVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))


def capture_screen(x=None, y=None, w=None, h=None):
    """Capture a screen region as packed 24-bit BGR bytes, top-down.
    With no args, captures the full virtual screen (all monitors).
    Returns (pixels, width, height)."""
    if x is None and y is None and w is None and h is None:
        x, y, w, h = virtual_screen_bounds()
    elif x is None or y is None or w is None or h is None:
        raise TypeError("capture_screen: pass all of x/y/w/h or none")

    hdc_screen = user32.GetDC(None)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    hbm = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
    old = gdi32.SelectObject(hdc_mem, hbm)
    try:
        if not gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, x, y, SRCCOPY):
            raise OSError(f"BitBlt failed (error {ctypes.get_last_error()})")

        # BITMAPINFOHEADER. 24bpp has no color table, so 40 bytes is enough.
        # Negative biHeight = top-down rows.
        header = struct.pack(
            '<IiiHHIIiiII',
            40,      # biSize
            w, -h,   # biWidth, biHeight (negative → top-down)
            1, 24,   # biPlanes, biBitCount
            BI_RGB,  # biCompression
            0,       # biSizeImage (0 ok for BI_RGB)
            0, 0,    # biXPelsPerMeter, biYPelsPerMeter
            0, 0,    # biClrUsed, biClrImportant
        )
        bmi = ctypes.create_string_buffer(header, 40)

        stride_padded = ((w * 3 + 3) // 4) * 4
        buf = (ctypes.c_ubyte * (stride_padded * h))()
        got = gdi32.GetDIBits(hdc_mem, hbm, 0, h, buf, bmi, DIB_RGB_COLORS)
        if got == 0:
            raise OSError(f"GetDIBits failed (error {ctypes.get_last_error()})")

        if stride_padded == w * 3:
            pixels = bytes(buf)
        else:
            pixels = b''.join(
                bytes(buf[row * stride_padded : row * stride_padded + w * 3])
                for row in range(h)
            )
        return pixels, w, h
    finally:
        gdi32.SelectObject(hdc_mem, old)
        gdi32.DeleteObject(hbm)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)


# ====================== IMAGE LOADING ======================
_gdiplus_token = None


def _ensure_gdiplus():
    global _gdiplus_token
    if _gdiplus_token is not None:
        return
    inp = GdiplusStartupInput(1, None, False, False)
    token = ctypes.c_ulonglong()
    status = gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(inp), None)
    if status != 0:
        raise OSError(f"GdiplusStartup failed (status {status})")
    _gdiplus_token = token


def load_image_via_gdiplus(path):
    """Load any GDI+-supported image (PNG, JPG, BMP, GIF, TIFF) as packed
    24-bit BGR bytes, top-down. Returns (pixels, width, height)."""
    _ensure_gdiplus()

    bitmap = ctypes.c_void_p()
    status = gdiplus.GdipCreateBitmapFromFile(str(path), ctypes.byref(bitmap))
    if status != 0:
        raise OSError(f"GdipCreateBitmapFromFile({path!r}) failed (status {status})")

    try:
        w = ctypes.c_uint()
        h = ctypes.c_uint()
        gdiplus.GdipGetImageWidth(bitmap, ctypes.byref(w))
        gdiplus.GdipGetImageHeight(bitmap, ctypes.byref(h))
        W, H = w.value, h.value

        rect = GpRect(0, 0, W, H)
        bmd = BitmapData()
        status = gdiplus.GdipBitmapLockBits(
            bitmap, ctypes.byref(rect), ImageLockModeRead,
            PixelFormat24bppRGB, ctypes.byref(bmd),
        )
        if status != 0:
            raise OSError(f"GdipBitmapLockBits failed (status {status})")

        try:
            stride = bmd.Stride
            if stride <= 0:
                raise OSError(f"Unexpected negative/zero stride: {stride}")
            raw = ctypes.string_at(bmd.Scan0, stride * H)
            if stride == W * 3:
                pixels = raw
            else:
                pixels = b''.join(
                    raw[r * stride : r * stride + W * 3] for r in range(H)
                )
            return pixels, W, H
        finally:
            gdiplus.GdipBitmapUnlockBits(bitmap, ctypes.byref(bmd))
    finally:
        gdiplus.GdipDisposeImage(bitmap)


def load_bmp_24bit(path):
    """Load a 24-bit uncompressed BMP as packed top-down BGR.
    Returns (pixels, width, height). Raises ValueError for unsupported formats."""
    with open(path, 'rb') as f:
        data = f.read()

    if len(data) < 54 or data[:2] != b'BM':
        raise ValueError(f"{path}: not a BMP file")
    data_offset = struct.unpack_from('<I', data, 10)[0]
    dib_size, width, height_raw, planes, bpp, compression = \
        struct.unpack_from('<IiiHHI', data, 14)
    if bpp != 24 or compression != 0:
        raise ValueError(
            f"{path}: only 24-bit uncompressed BMP supported (got bpp={bpp}, "
            f"compression={compression})"
        )

    top_down = height_raw < 0
    height = abs(height_raw)
    stride_padded = ((width * 3 + 3) // 4) * 4

    rows = [
        data[data_offset + r * stride_padded : data_offset + r * stride_padded + width * 3]
        for r in range(height)
    ]
    if not top_down:
        rows.reverse()  # BMP default is bottom-up
    return b''.join(rows), width, height


def load_image_24bit(path):
    """Load any supported image format as packed 24-bit BGR, top-down.
    Path is used as-is (absolute, or CWD-relative). BMPs go through the
    stdlib loader; PNG/JPG/GIF/TIFF go through GDI+."""
    path = str(path)
    if path.lower().endswith('.bmp'):
        return load_bmp_24bit(path)
    return load_image_via_gdiplus(path)


# ====================== IMAGE SEARCH ======================
def find_template(template_path, region=None):
    """Search the screen (or `region` = (x, y, w, h)) for an exact pixel
    match of `template_path`. PNG/JPG/BMP are accepted (via GDI+).
    Returns center (x, y) in screen coordinates, or None."""
    needle, nw, nh = load_image_24bit(template_path)
    if region is None:
        off_x, off_y, _, _ = virtual_screen_bounds()
        haystack, hw, hh = capture_screen()
    else:
        off_x, off_y, rw, rh = region
        haystack, hw, hh = capture_screen(off_x, off_y, rw, rh)

    if nw > hw or nh > hh:
        return None

    row_bytes = nw * 3
    first_row = needle[:row_bytes]
    hs = hw * 3

    for y in range(hh - nh + 1):
        row_start = y * hs
        row = haystack[row_start : row_start + hs]
        start = 0
        while True:
            idx = row.find(first_row, start)
            if idx < 0 or idx > (hw - nw) * 3:
                break
            if idx % 3 != 0:
                start = idx + 1
                continue
            x = idx // 3
            matched = True
            for ty in range(1, nh):
                h_off = (y + ty) * hs + x * 3
                if haystack[h_off : h_off + row_bytes] != needle[ty * row_bytes : (ty + 1) * row_bytes]:
                    matched = False
                    break
            if matched:
                return off_x + x + nw // 2, off_y + y + nh // 2
            start = idx + 1
    return None


def click_template(template_path, region=None, button='left', duration=0):
    """Find a template on screen and click its center. Returns True on hit.
    `duration` animates the mouse move as a lerp (see move_mouse)."""
    pos = find_template(template_path, region)
    if pos is None:
        return False
    move_and_click(pos[0], pos[1], button, duration=duration)
    return True


# ====================== FUZZY IMAGE SEARCH ======================
# Normalized cross-correlation via numpy FFT. Handles sub-pixel AA, mild
# DPI mismatch, and color-profile differences that break the exact-match
# path. Requires pillow and numpy — lazy-imported so the exact path stays
# dep-free.

def _load_template_luma(path):
    """Load `path` via Pillow, return (H, W) float64 grayscale numpy array."""
    import numpy as np
    from PIL import Image
    img = Image.open(str(path)).convert('L')  # BT.601 luma
    return np.asarray(img, dtype=np.float64)


def _haystack_luma(pixels, hw, hh):
    """Convert capture_screen's packed BGR bytes to a float64 grayscale array."""
    import numpy as np
    bgr = np.frombuffer(pixels, dtype=np.uint8).reshape(hh, hw, 3)
    # BT.601 luma: Y = 0.299 R + 0.587 G + 0.114 B
    return (0.114 * bgr[:, :, 0] + 0.587 * bgr[:, :, 1] + 0.299 * bgr[:, :, 2])


def _ncc_map(haystack, template):
    """Valid-area normalized cross-correlation map.
    Both inputs are float64 2-D arrays. Returns an array of shape
    (hh-th+1, hw-tw+1) with NCC values in [-1, 1]."""
    import numpy as np

    hh, hw = haystack.shape
    th, tw = template.shape
    n = th * tw

    # Integral images give us local window sum and sum-of-squares for every
    # valid position in one vectorized slice. Pad only top/left with a zero
    # row/column so the integral image has shape (hh+1, hw+1).
    pad_sum = np.pad(haystack, ((1, 0), (1, 0)), mode='constant').cumsum(0).cumsum(1)
    pad_sq = np.pad(haystack * haystack, ((1, 0), (1, 0)), mode='constant').cumsum(0).cumsum(1)
    win_sum = (pad_sum[th:, tw:] - pad_sum[:-th, tw:]
               - pad_sum[th:, :-tw] + pad_sum[:-th, :-tw])
    win_sq = (pad_sq[th:, tw:] - pad_sq[:-th, tw:]
              - pad_sq[th:, :-tw] + pad_sq[:-th, :-tw])

    win_mean = win_sum / n
    win_var = np.maximum(win_sq / n - win_mean * win_mean, 0.0)

    t_mean = template.mean()
    t_zm = template - t_mean
    t_sumsq = (t_zm * t_zm).sum()
    if t_sumsq == 0:
        return np.zeros((hh - th + 1, hw - tw + 1))

    # Cross-correlation via FFT-based linear convolution with flipped template.
    fft_h = 1 << int(np.ceil(np.log2(hh + th - 1)))
    fft_w = 1 << int(np.ceil(np.log2(hw + tw - 1)))
    h_fft = np.fft.rfft2(haystack, s=(fft_h, fft_w))
    t_flip = template[::-1, ::-1]
    t_fft = np.fft.rfft2(t_flip, s=(fft_h, fft_w))
    xcorr_full = np.fft.irfft2(h_fft * t_fft, s=(fft_h, fft_w))
    xcorr = xcorr_full[th - 1:hh, tw - 1:hw]  # shape (hh-th+1, hw-tw+1)

    # Standard NCC derivation. See e.g. scikit-image.feature.match_template.
    numerator = xcorr - win_mean * (t_mean * n)
    denom = np.sqrt(win_var * n * t_sumsq)
    ncc = np.zeros_like(numerator)
    nonzero = denom > 0
    ncc[nonzero] = numerator[nonzero] / denom[nonzero]
    return ncc


def find_template_fuzzy(template_path, threshold=0.9, region=None):
    """Fuzzy screen search via normalized cross-correlation.
    Returns (center_x, center_y, score) in screen coordinates, or None if
    the best match is below `threshold`. Requires pillow + numpy.

    `threshold` is in [-1, 1]; typical useful range is 0.8–0.99.
    Grayscale comparison — templates with only color-channel differences
    from the screen content will score identically to the grayscale match."""
    import numpy as np

    template = _load_template_luma(template_path)
    th, tw = template.shape

    if region is None:
        off_x, off_y, _, _ = virtual_screen_bounds()
        pixels, hw, hh = capture_screen()
    else:
        off_x, off_y, rw, rh = region
        pixels, hw, hh = capture_screen(off_x, off_y, rw, rh)

    if th > hh or tw > hw:
        return None

    haystack = _haystack_luma(pixels, hw, hh)
    ncc = _ncc_map(haystack, template)

    max_idx = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
    max_score = float(ncc[max_idx])
    if max_score < threshold:
        return None

    y, x = max_idx
    return off_x + int(x) + tw // 2, off_y + int(y) + th // 2, max_score


def click_template_fuzzy(template_path, threshold=0.9, region=None,
                         button='left', duration=0):
    """Fuzzy find-and-click. Returns True on hit (with score) or False.
    See find_template_fuzzy for matching semantics."""
    hit = find_template_fuzzy(template_path, threshold=threshold, region=region)
    if hit is None:
        return False
    x, y, _ = hit
    move_and_click(x, y, button, duration=duration)
    return True
