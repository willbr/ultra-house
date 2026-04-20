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

VK_CONTROL = 0x11
VK_RETURN = 0x0D
VK_S = ord('S')
VK_W = ord('W')
KEYEVENTF_KEYUP = 0x0002
SW_RESTORE = 9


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
