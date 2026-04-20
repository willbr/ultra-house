"""Brave Image Saver — zero-dependency Windows version.

Finds Brave windows whose title contains a "(WIDTH×HEIGHT)" dimension marker
(Brave's image-viewer tabs) and, for each, sends Ctrl+S → Enter → Ctrl+W to
save the image at its default name and close the tab.

Uses only the Python standard library plus user32.dll (ships with Windows).
"""

import ctypes
from ctypes import wintypes
import time
import re
import sys
import struct
import argparse

# ====================== CONFIGURATION ======================
# Brave image-viewer tab titles contain dimensions as "WIDTH×HEIGHT"
# using U+00D7 (×), not ASCII 'x'. Don't "fix" this to 'x'.
IMAGE_TAB_TITLE_RE = re.compile(r'\(\d+×\d+\)')

ACTIVATE_DELAY = 0.3
SAVE_DIALOG_DELAY = 0.6   # Time for Save As dialog to appear after Ctrl+S
SAVE_COMPLETE_DELAY = 0.6  # Time for file to write after Enter
TAB_CLOSE_DELAY = 0.3

# ====================== WIN32 BINDINGS ======================
user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)

EnumWindowsProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
)

user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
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

VK_CONTROL = 0x11
VK_RETURN = 0x0D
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
SM_CXSCREEN = 0
SM_CYSCREEN = 1


class NoBraveImageWindow(Exception):
    pass


def get_window_title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return ''
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def find_image_windows():
    """Return list of (hwnd, title) for visible windows whose title matches
    the Brave image-viewer dimension pattern."""
    results = []

    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = get_window_title(hwnd)
        if title and IMAGE_TAB_TITLE_RE.search(title):
            results.append((hwnd, title))
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return results


def activate_window(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if not user32.SetForegroundWindow(hwnd):
        err = ctypes.get_last_error()
        raise OSError(f"SetForegroundWindow failed (error {err})")
    time.sleep(ACTIVATE_DELAY)


def press_key(vk):
    user32.keybd_event(vk, 0, 0, None)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, None)


def press_combo(modifier_vk, key_vk):
    user32.keybd_event(modifier_vk, 0, 0, None)
    user32.keybd_event(key_vk, 0, 0, None)
    user32.keybd_event(key_vk, 0, KEYEVENTF_KEYUP, None)
    user32.keybd_event(modifier_vk, 0, KEYEVENTF_KEYUP, None)


# ====================== MOUSE ======================
def move_mouse(x, y):
    user32.SetCursorPos(int(x), int(y))


def click_mouse(button='left'):
    if button == 'left':
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    elif button == 'right':
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    else:
        raise ValueError(f"Unknown button: {button!r}")
    user32.mouse_event(down, 0, 0, 0, None)
    user32.mouse_event(up, 0, 0, 0, None)


def move_and_click(x, y, button='left'):
    move_mouse(x, y)
    time.sleep(0.05)  # Let cursor settle before the click registers
    click_mouse(button)


# ====================== IMAGE SEARCH ======================
# Pixel buffers are packed 24-bit BGR, top-down. "Stride" is bytes per row
# (which for packed data is just width * 3).

def screen_size():
    return (user32.GetSystemMetrics(SM_CXSCREEN),
            user32.GetSystemMetrics(SM_CYSCREEN))


def capture_screen(x=0, y=0, w=None, h=None):
    """Capture a screen region as packed 24-bit BGR bytes, top-down.
    Returns (pixels, width, height)."""
    if w is None or h is None:
        sw, sh = screen_size()
        if w is None:
            w = sw - x
        if h is None:
            h = sh - y

    hdc_screen = user32.GetDC(None)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    hbm = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
    old = gdi32.SelectObject(hdc_mem, hbm)
    try:
        if not gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, x, y, SRCCOPY):
            raise OSError(f"BitBlt failed (error {ctypes.get_last_error()})")

        # BITMAPINFOHEADER + blank color table. Negative height = top-down.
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
        bmi = ctypes.create_string_buffer(header, 40 + 4 * 3)

        stride_padded = ((w * 3 + 3) // 4) * 4
        buf = (ctypes.c_ubyte * (stride_padded * h))()
        got = gdi32.GetDIBits(hdc_mem, hbm, 0, h, buf, bmi, DIB_RGB_COLORS)
        if got == 0:
            raise OSError(f"GetDIBits failed (error {ctypes.get_last_error()})")

        # Strip row padding → packed w*3 rows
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


def find_template(template_path, region=None):
    """Search the screen (or `region` = (x, y, w, h)) for an exact pixel
    match of `template_path` (24-bit BMP). Returns center (x, y) or None."""
    needle, nw, nh = load_bmp_24bit(template_path)
    if region is None:
        haystack, hw, hh = capture_screen()
        off_x, off_y = 0, 0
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
            # Verify remaining rows exactly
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


def click_template(template_path, region=None, button='left'):
    """Find a template on screen and click its center. Returns True on hit."""
    pos = find_template(template_path, region)
    if pos is None:
        return False
    move_and_click(pos[0], pos[1], button)
    return True


def save_one(hwnd, title):
    print(f" Activating: {title}")
    activate_window(hwnd)

    print(" Ctrl+S (Save As)")
    press_combo(VK_CONTROL, VK_S)
    time.sleep(SAVE_DIALOG_DELAY)

    print(" Enter (accept default filename)")
    press_key(VK_RETURN)
    time.sleep(SAVE_COMPLETE_DELAY)

    print(" Ctrl+W (close tab)")
    press_combo(VK_CONTROL, VK_W)
    time.sleep(TAB_CLOSE_DELAY)


def positive_int(value):
    ivalue = int(value)
    if ivalue < 1:
        raise argparse.ArgumentTypeError(f"{value} is not a positive integer")
    return ivalue


def main():
    parser = argparse.ArgumentParser(description="Brave Image Saver (zero-dep)")
    parser.add_argument('n', nargs='?', type=positive_int, default=1,
                        help="Max number of images to save (default: 1)")
    args = parser.parse_args()
    n = args.n

    print("=== Brave Image Saver (zero-dep) ===\n")
    print(f"Max images to save: {n}\n")

    total_start = time.time()
    processed = 0

    # Snapshot the target windows up front so closing tabs can't reshuffle
    # the iteration order mid-run.
    windows = find_image_windows()
    if not windows:
        print("No Brave windows with (width×height) titles found.", file=sys.stderr)
        sys.exit(1)

    targets = windows[:n]
    print(f"Found {len(windows)} image window(s); processing {len(targets)}.\n")

    for i, (hwnd, title) in enumerate(targets, start=1):
        print(f"[{i}/{len(targets)}] {title}")
        photo_start = time.time()
        try:
            save_one(hwnd, title)
        except OSError as e:
            print(f" Skipping — {e}", file=sys.stderr)
            continue
        elapsed = time.time() - photo_start
        processed += 1
        print(f" ✓ done in {elapsed:.2f}s  (cumulative {time.time() - total_start:.2f}s)\n")

    total = time.time() - total_start
    print("=" * 55)
    print(f"Processed : {processed}/{len(targets)}")
    print(f"Total time: {total:.2f}s")
    if processed:
        print(f"Average   : {total / processed:.2f}s per image")
    print("=" * 55)
    print("Check your Downloads folder.")


if __name__ == "__main__":
    main()
