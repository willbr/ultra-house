# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`save_images.py` saves every image open in Brave image-viewer tabs by driving the browser with synthesized Ctrl+S / Enter / Ctrl+W. `ultrahouse.py` is the underlying zero-dependency Windows GUI automation library it's built on — windows, keyboard, mouse, screen capture, and image template matching via ctypes on user32/gdi32/gdiplus.

## Commands

```bash
python save_images.py            # save the next image tab (default n=1)
python save_images.py 50         # save up to 50 sequential image tabs
python -X utf8 save_images.py 50 # if ✓/× show as encoding errors on cp1252
```

No build step, no test suite. Syntax-check a file with `python -c "import ast; ast.parse(open('ultrahouse.py', encoding='utf-8').read())"`. Smoke-test primitives with `python -X utf8 -c "import ultrahouse as uh; ..."`.

## Architecture

Two files with a deliberate split. **`ultrahouse.py`** is the library — Win32 primitives only, no Brave-specific code, no sleeps inside ops (callers own all timing), no path resolution (paths used as-is). **`save_images.py`** is the script — imports `ultrahouse as uh`, owns the Brave window class + title regex, the per-iteration timing constants, and the save loop.

### Invariants that cross files

- **Pixel buffers are packed 24-bit BGR, top-down, stride = `width*3`.** `capture_screen`, `load_image_24bit`, `find_template`, and the fuzzy path all agree on this — changing one requires changing them all.
- **Tabs inside a Brave window share a single HWND.** The window title updates to the active tab's title as you Ctrl+W through them. `main()` re-enumerates every iteration — do NOT snapshot the window list up front; it caps the run at the number of separate *windows*, not tabs.
- **DPI awareness is set at `import ultrahouse` time**, before any HDC/HWND work, so BitBlt returns physical pixels on scaled monitors. Don't import `ultrahouse` after something else has grabbed a screen DC.
- **Fuzzy path is opt-in and lazy-imports pillow+numpy.** The exact `find_template` stays dep-free. Keep `find_template` / `find_template_fuzzy` parallel — don't merge them.

### Non-obvious details

- `IMAGE_TAB_TITLE_RE = r'\(\d+×\d+\)'` uses **U+00D7 `×`, not ASCII `x`** — that's the actual character Brave puts in image-viewer tab titles. Don't "normalize" it.
- `BRAVE_WINDOW_CLASS = 'Chrome_WidgetWin_1'` also matches Chrome/Edge/Vivaldi. If multiple Chromium browsers have image tabs open, picker is arbitrary.
- GDI+ with `PixelFormat24bppRGB` returns **BGR** in memory despite the name — matches `capture_screen`'s output so byte-compare works end to end.
- Main save flow does **not** use `find_template`. Ctrl+S on an image-viewer tab opens Save As directly, so the right-click + template-match dance from earlier iterations is gone. The PNGs in `static/` are available to other scripts that use `ultrahouse.find_template`.
- Console cp1252 crashes on `✓` / `→` / `×`; use `python -X utf8` for diagnostic `-c` blocks.

## Module quick-reference (ultrahouse.py)

- Windows: `enumerate_windows`, `get_window_title`, `get_window_class`, `activate_window` (raises; does not sleep)
- Keyboard: `press_key`, `press_combo`, `abort_requested` (Esc via `GetAsyncKeyState`)
- Mouse: `get_cursor_pos`, `move_mouse(x, y, duration=0)` (0 = teleport, >0 = linear-interp animate), `click_mouse`, `move_and_click`
- Screen: `virtual_screen_bounds` (all monitors, may be negative), `capture_screen`
- Image loading: `load_bmp_24bit` (stdlib), `load_image_via_gdiplus` (PNG/JPG/GIF/TIFF), `load_image_24bit` (dispatches by extension)
- Template search: `find_template` / `click_template` (exact, zero-dep); `find_template_fuzzy` / `click_template_fuzzy` (NCC via numpy FFT; returns `(x, y, score)`; typical threshold 0.8–0.99; ~15× slower than exact)
