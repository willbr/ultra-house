import pyautogui
import time
import re
import os
import sys
import argparse

# ====================== CONFIGURATION ======================
CENTER_OFFSET_Y = 0  # Adjust if right-click misses the image (e.g. -100)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_AS_MENU_IMG = os.path.join(SCRIPT_DIR, 'save_image_as.png')
SAVE_BUTTON_IMG = os.path.join(SCRIPT_DIR, 'save_button.png')

# Brave image-viewer tab titles contain the dimensions as "WIDTH×HEIGHT"
# using U+00D7 (×), not ASCII 'x'. Don't "fix" this to 'x'.
IMAGE_TAB_TITLE_RE = re.compile(r'\(\d+×\d+\)')

# Number of Down-arrow presses to reach "Save image as…" if template match fails.
# Tied to Brave's current context-menu order; adjust if menu changes.
SAVE_AS_MENU_DOWN_PRESSES = 6

# Template-match tolerance. Requires opencv-python; falls back to exact match.
MATCH_CONFIDENCE = 0.9

# Performance settings
RIGHT_CLICK_DELAY = 0.3
MENU_DELAY = 0.3
SAVE_DELAY = 0.3
TAB_CLOSE_DELAY = 0.3
ACTIVATE_DELAY = 0.3
MOVE_DURATION = 0.1

class NoBraveImageWindow(Exception):
    pass

def check_templates_exist():
    for img in [SAVE_AS_MENU_IMG, SAVE_BUTTON_IMG]:
        if not os.path.exists(img):
            print(f"ERROR: '{img}' not found!")
            print("Please make sure both PNG files are present next to the script.")
            sys.exit(1)

def activate_brave_window():
    all_windows = pyautogui.getAllWindows()
    for win in all_windows:
        if win.title and IMAGE_TAB_TITLE_RE.search(win.title):
            win.activate()
            time.sleep(ACTIVATE_DELAY)
            print(f" Activated window: {win.title}")
            return True
    raise NoBraveImageWindow(
        "No Brave window with (width×height) title found — "
        "all image tabs may already be closed."
    )

def locate_center(image_path):
    """Return center coords of `image_path` on screen, or None if not found.
    Uses opencv confidence matching when available; falls back to exact match."""
    try:
        return pyautogui.locateCenterOnScreen(image_path, confidence=MATCH_CONFIDENCE)
    except NotImplementedError:
        # opencv-python not installed — fall back to exact match
        try:
            return pyautogui.locateCenterOnScreen(image_path)
        except pyautogui.ImageNotFoundException:
            return None
    except pyautogui.ImageNotFoundException:
        return None

def right_click_center():
    win = pyautogui.getActiveWindow()
    if win:
        x = win.left + (win.width // 2)
        y = win.top + (win.height // 2) + CENTER_OFFSET_Y
        pyautogui.moveTo(x, y, duration=MOVE_DURATION)
        pyautogui.rightClick()
        print(f" Right-clicked at center ({x}, {y})")
    else:
        w, h = pyautogui.size()
        pyautogui.moveTo(w // 2, h // 2, duration=MOVE_DURATION)
        pyautogui.rightClick()
        print(" Right-clicked at screen center (fallback)")

def save_image():
    right_click_center()
    time.sleep(RIGHT_CLICK_DELAY)

    print(" Looking for 'Save image as...'")
    pos = locate_center(SAVE_AS_MENU_IMG)
    if pos:
        pyautogui.moveTo(pos, duration=MOVE_DURATION)
        pyautogui.click()
        print(" Clicked 'Save image as...'")
    else:
        print(f" Template miss — falling back to {SAVE_AS_MENU_DOWN_PRESSES}× Down + Enter")
        pyautogui.press('down', presses=SAVE_AS_MENU_DOWN_PRESSES)
        pyautogui.press('enter')
    time.sleep(MENU_DELAY)

    print(" Looking for Save button...")
    pos = locate_center(SAVE_BUTTON_IMG)
    if pos:
        pyautogui.moveTo(pos, duration=MOVE_DURATION)
        pyautogui.click()
        print(" Clicked Save button")
    else:
        print(" Template miss — falling back to Enter")
        pyautogui.press('enter')
    time.sleep(SAVE_DELAY)
    print(" Image saved.")

def close_current_tab():
    print(" Closing current tab (Ctrl + W)...")
    pyautogui.hotkey('ctrl', 'w')
    time.sleep(TAB_CLOSE_DELAY)

def positive_int(value):
    ivalue = int(value)
    if ivalue < 1:
        raise argparse.ArgumentTypeError(f"{value} is not a positive integer")
    return ivalue

def main():
    parser = argparse.ArgumentParser(description="Brave Image Saver with Timers")
    parser.add_argument('n', nargs='?', type=positive_int, default=1,
                        help="Number of images to save (default: 1)")
    args = parser.parse_args()
    n = args.n

    print("=== Brave Image Saver (with Cumulative Timer) ===\n")
    print(f"Number of images to save: {n}")
    print("Abort at any time by slamming the mouse into a screen corner "
          "(pyautogui FAILSAFE).\n")

    check_templates_exist()

    total_start_time = time.time()
    processed = 0

    for i in range(n):
        print(f"\n[{i+1}/{n}] Processing image...")
        photo_start_time = time.time()

        try:
            activate_brave_window()
        except NoBraveImageWindow as e:
            print(f" {e}")
            print(" Stopping early — no more image tabs to process.")
            break

        save_image()
        close_current_tab()

        photo_end_time = time.time()
        photo_duration = photo_end_time - photo_start_time
        cumulative_time = photo_end_time - total_start_time
        processed += 1

        print(f"✓ Image {i+1} completed in {photo_duration:.2f} seconds")
        print(f"   Cumulative time: {cumulative_time:.2f} seconds")

    total_duration = time.time() - total_start_time

    print("\n" + "=" * 55)
    print("SCRIPT FINISHED")
    print(f"Total images processed : {processed}")
    print(f"Total time taken       : {total_duration:.2f} seconds")
    if processed:
        print(f"Average time per image : {total_duration / processed:.2f} seconds")
    print("=" * 55)
    print("Check your Downloads folder.")

if __name__ == "__main__":
    main()
