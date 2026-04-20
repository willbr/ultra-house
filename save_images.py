"""Brave Image Saver — drives the save flow via the winauto module.

Finds Brave image-viewer tabs (title contains "(WIDTH×HEIGHT)") and, for
each, sends Ctrl+S → Enter → Ctrl+W to save the image at its default
name and close the tab.
"""

import argparse
import re
import sys
import time

import ultrahouse as uh


# Brave image-viewer tab titles contain dimensions as "WIDTH×HEIGHT"
# using U+00D7 (×), not ASCII 'x'. Don't "fix" this to 'x'.
IMAGE_TAB_TITLE_RE = re.compile(r'\(\d+×\d+\)')

# Chromium-based browsers (Brave/Chrome/Edge/Vivaldi) all use this class.
# Filters out terminals/editors/etc. that happen to have (W×H) in the title.
BRAVE_WINDOW_CLASS = 'Chrome_WidgetWin_1'

ACTIVATE_DELAY = 0.3      # Wait for the window to actually come forward
SAVE_DIALOG_DELAY = 0.6   # Wait for the Save As dialog to appear after Ctrl+S
SAVE_COMPLETE_DELAY = 0.6  # Wait for the file to write after Enter
TAB_CLOSE_DELAY = 0.3


def find_image_windows():
    """Return [(hwnd, title)] for Chromium windows with image-viewer titles."""
    return [
        (hwnd, title)
        for hwnd, title, cls in uh.enumerate_windows()
        if cls == BRAVE_WINDOW_CLASS and title and IMAGE_TAB_TITLE_RE.search(title)
    ]


def save_one(hwnd, title):
    print(f" Activating: {title}")
    uh.activate_window(hwnd)
    time.sleep(ACTIVATE_DELAY)

    print(" Ctrl+S (Save As)")
    uh.press_combo(uh.VK_CONTROL, uh.VK_S)
    time.sleep(SAVE_DIALOG_DELAY)

    print(" Enter (accept default filename)")
    uh.press_key(uh.VK_RETURN)
    time.sleep(SAVE_COMPLETE_DELAY)

    print(" Ctrl+W (close tab)")
    uh.press_combo(uh.VK_CONTROL, uh.VK_W)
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
    print(f"Max images to save: {n}")
    print("Hold Esc to abort between images.\n")

    # Clear any latched Esc state from before startup.
    uh.abort_requested()

    total_start = time.time()
    processed = 0

    # Re-find the image window each iteration: tabs inside one Brave window
    # share a single HWND, and its title updates to the active tab's title
    # after each Ctrl+W. Snapshotting up front would cap the run at the
    # number of separate Brave *windows*, not tabs.
    for i in range(1, n + 1):
        if uh.abort_requested():
            print(" Esc pressed — aborting.")
            break

        windows = find_image_windows()
        if not windows:
            print(" No image tab currently active in any Brave window — stopping.")
            break

        hwnd, title = windows[0]
        print(f"[{i}/{n}] {title}")
        photo_start = time.time()
        try:
            save_one(hwnd, title)
        except OSError as e:
            print(f" Skipping — {e}", file=sys.stderr)
            continue
        elapsed = time.time() - photo_start
        processed += 1
        print(f" ✓ done in {elapsed:.2f}s  (cumulative {time.time() - total_start:.2f}s)\n")

    if processed == 0:
        print("No Brave windows with (width×height) titles found.", file=sys.stderr)
        sys.exit(1)

    total = time.time() - total_start
    print("=" * 55)
    print(f"Processed : {processed}/{n}")
    print(f"Total time: {total:.2f}s")
    if processed:
        print(f"Average   : {total / processed:.2f}s per image")
    print("=" * 55)
    print("Check your Downloads folder.")


if __name__ == "__main__":
    main()
