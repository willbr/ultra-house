import pyautogui
import time
import re
import os
import sys
import argparse

# ====================== CONFIGURATION ======================
CENTER_OFFSET_Y = 0  # Adjust if right-click misses the image (e.g. -100)
SAVE_AS_MENU_IMG = 'save_image_as.png'
SAVE_BUTTON_IMG = 'save_button.png'

# Performance settings
RIGHT_CLICK_DELAY = 0.3
MENU_DELAY = 0.3
SAVE_DELAY = 0.3
TAB_CLOSE_DELAY = 0.3
ACTIVATE_DELAY = 0.3
MOVE_DURATION = 0.1

def check_templates_exist():
    for img in [SAVE_AS_MENU_IMG, SAVE_BUTTON_IMG]:
        if not os.path.exists(img):
            print(f"ERROR: '{img}' not found in the script folder!")
            print("Please make sure both PNG files are present.")
            sys.exit(1)

def activate_brave_window():
    try:
        all_windows = pyautogui.getAllWindows()
        for win in all_windows:
            if win.title and re.search(r'\(\d+×\d+\)', win.title):
                win.activate()
                time.sleep(ACTIVATE_DELAY)
                print(f"Activated window: {win.title}")
                return True
       
        print("ERROR: Brave window with (width×height) pattern not found.")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Window activation failed: {e}")
        sys.exit(1)

def right_click_center():
    try:
        win = pyautogui.getActiveWindow()
        if win:
            x = win.left + (win.width // 2)
            y = win.top + (win.height // 2) + CENTER_OFFSET_Y
            pyautogui.moveTo(x, y, duration=MOVE_DURATION)
            pyautogui.rightClick()
            print(f" Right-clicked at center ({x}, {y})")
        else:
            w, h = pyautogui.size()
            pyautogui.moveTo(w//2, h//2, duration=MOVE_DURATION)
            pyautogui.rightClick()
            print(" Right-clicked at screen center (fallback)")
    except Exception as e:
        print(f" Right-click error: {e}")

def save_image():
    right_click_center()
    time.sleep(RIGHT_CLICK_DELAY)
    print(" Looking for 'Save image as...'")
    menu_clicked = False
    try:
        pos = pyautogui.locateCenterOnScreen(SAVE_AS_MENU_IMG)
        if pos:
            pyautogui.moveTo(pos, duration=MOVE_DURATION)
            pyautogui.click()
            print(" Clicked 'Save image as...'")
            menu_clicked = True
    except:
        pass
    if not menu_clicked:
        print(" Falling back to keyboard")
        pyautogui.press('down', presses=6)
        pyautogui.press('enter')
    time.sleep(MENU_DELAY)
    print(" Looking for Save button...")
    save_clicked = False
    try:
        pos = pyautogui.locateCenterOnScreen(SAVE_BUTTON_IMG)
        if pos:
            pyautogui.moveTo(pos, duration=MOVE_DURATION)
            pyautogui.click()
            print(" Clicked Save button")
            save_clicked = True
    except:
        pass
    if not save_clicked:
        print(" Falling back to Enter")
        pyautogui.press('enter')
    time.sleep(SAVE_DELAY)
    print(" Image saved.")

def close_current_tab():
    print(" Closing current tab (Ctrl + W)...")
    pyautogui.hotkey('ctrl', 'w')
    time.sleep(TAB_CLOSE_DELAY)

def main():
    parser = argparse.ArgumentParser(description="Brave Image Saver with Timers")
    parser.add_argument('n', nargs='?', type=int, default=1, help="Number of images to save (default: 1)")
    args = parser.parse_args()
    n = max(args.n, 1)

    print("=== Brave Image Saver (with Cumulative Timer) ===\n")
    print(f"Number of images to save: {n}\n")

    check_templates_exist()

    total_start_time = time.time()   # Start total timer

    for i in range(n):
        print(f"\n[{i+1}/{n}] Processing image...")

        photo_start_time = time.time()   # Start per-photo timer

        activate_brave_window()
        save_image()
        close_current_tab()

        photo_end_time = time.time()
        photo_duration = photo_end_time - photo_start_time
        cumulative_time = photo_end_time - total_start_time

        print(f"✓ Image {i+1} completed in {photo_duration:.2f} seconds")
        print(f"   Cumulative time: {cumulative_time:.2f} seconds")

    total_duration = time.time() - total_start_time

    print("\n" + "="*55)
    print("SCRIPT FINISHED SUCCESSFULLY!")
    print(f"Total images processed : {n}")
    print(f"Total time taken       : {total_duration:.2f} seconds")
    print(f"Average time per image : {total_duration/n:.2f} seconds")
    print("="*55)
    print("Check your Downloads folder.")

if __name__ == "__main__":
    main()
