# Meowalina — Catalina-inspired Cinnamon transformation

Development preview 0.3.1 for Linux Mint 22.3 Zena / Cinnamon 6.6 / X11 / Plank Reloaded 0.11.178. Designed for persistent live USB use with a 2 GB staging budget. Not an Apple product or a pixel-perfect clone.

## Install or upgrade

Download the repository ZIP, extract it and open a terminal in the extracted directory. Run as the logged-in desktop user, not sudo:

```sh
bash install.sh
```

The installer downloads pinned Catalina GTK and Catalina Reloaded icon assets, validates their structure, and then upgrades the previous Meowalina preview automatically. It restores the previous installation's original baseline before applying 0.2; if the new install fails after that point, you return to the pre-Meowalina desktop rather than 0.1. No other themes or applications are deleted. Keep the ZIP or repository directory for uninstalling. Restart Cinnamon or reboot if applets do not immediately appear. Existing Plank pins and Classic Menu settings are preserved.

```sh
bash uninstall.sh
```

Restores the settings saved before installation and deletes only Meowalina-owned paths. Existing user themes and original Transparent theme are untouched. Changes made later to saved settings will be overwritten by rollback. Do not delete ~/.local/share/meowalina while installed.

## Icon-only update for 0.2 users

Run `bash update-icons.sh` to replace the installed Cocoa pack without reinstalling the dock, clock, panel, or Control Centre. This keeps the original rollback state and removes the old owned icon pack after a successful replacement. If Plank still shows cached icons, log out and back in or restart Plank.

## Optional SF symbol import

For personal use where authorized, run `bash install.sh --sf-symbols` to import the pinned SVG export from [sfsymbols-svg](https://github.com/brendanballon/sfsymbols-svg/tree/97cfe9934f0795e8d179bf88b966ad759afbc0b0), or `bash install.sh --symbols-dir /path/to/symbols` for local files. The export has no verified redistribution license; Meowalina does not bundle or relicense it. The importer maps monochrome status and action icons into the existing Freedesktop theme, including Cinnamon xsi aliases. Coloured app icons and folder artwork remain unchanged. Unmapped and hardcoded icons retain existing artwork. Bluetooth uses a custom monochrome glyph, and battery / Wi-Fi signal states use original matching vector shapes. An icon-only import is also available via `bash update-icons.sh --sf-symbols`.

## Lock screen settings (0.3)

Open Control Centre → Lock Screen Settings, or run `python3 meowalina.py lockscreen` from the extracted installer. The GTK preferences window supports Catalina, modern macOS and minimal presets, custom clock/date/message fonts and formats, idle clock visibility, floating widgets, media controls, album artwork and the native info panel. Apply or Apply & Lock uses the original Cinnamon locker. Changes are saved in the existing rollback state and restored on uninstall. No native authentication, locking, or system code is altered. Native Cinnamon controls placement, wallpaper, white clock colour and unlock layout; the preview is typography only. No independent wallpaper or blur is implemented.

## Status icon fix (0.3.1)

The original horizontal battery artwork and corrected Wi-Fi signal arcs are now installed even without `--sf-symbols`. When Control Centre is active, it wraps the native Cinnamon power applet's single-device `showDeviceInPanel` method to use the exact reported percentage (0–100) instead of a generic full icon. Native menu, tooltip, battery data and power controls are retained. The wrapper is restored when Control Centre is removed. Multi-device summary mode still uses native theme aliases. No new daemon or ongoing polling. The optional SF Control Centre glyph is loaded directly from the installed icon file (`switch.2`). Without SF Symbols, the original project glyph is used. Restart Cinnamon or reboot after upgrading to reload the applet code.

## What's new

- Complete native battery level and charging aliases, distinct Wi-Fi strength icons and custom Bluetooth styling when the SF import is enabled; right panel symbolic icons set to 16px where supported. Added a native Spotlight-style application search applet; search results are generated only while open.

- Control Centre tiles fill the available width, Wi-Fi displays the active SSID or disconnected state, headings align icon and label, and System Settings no longer has an ellipsis. Radio refreshes while open and subprocesses have a timeout.

- Small solid charcoal running-app dot (0.85 at 48px), increased dock padding, translucent silver Catalina-inspired background. Plank's separate hidden-dock urgency glow retained. No true compositor background blur is added.
- Cinnamon Control Centre popup: native Cvc sound slider, mute switch, Cinnamon SettingsDaemon brightness slider (only if a controllable display backlight exists), plus Wi-Fi and Bluetooth toggles using the system's existing nmcli/bluetoothctl clients when available. When a radio or client is unavailable, its tile opens the native settings instead. Displays and Power tiles open their native settings. External desktop monitors may not expose hardware brightness.
- Thin 24px menu bar, app name label and separate day/12-hour clock (e.g. Mon 9:41 AM). Uses existing SF Pro Text/SF Pro if detected, otherwise Sans. Clock click shows full date and settings shortcut rather than the native event calendar.
- Catalina Reloaded icon theme, derived from Os-Catalina-icons, with two vertical eyes, a restrained smile and blue/silver gradient Finder artwork. The pack is pinned to a specific commit and preserves the upstream license. Existing La Capitaine files are not removed. Not a guarantee that every icon is identical to Apple's original. No Apple proprietary fonts or icon archives are shipped.
- Enabled Plank autostart entry unless an unconditional enabled user entry already exists. Also attempts to start Plank on installation.
- Retains existing Magic Lamp, Apple/Classic Menu, Nemo, desktop font, system tray and wallpaper.

## Testing

Run `python3 -m unittest discover -s tests -v` and `bash install.sh --check-only` (downloads the pinned resources without applying changes). CI validates Bash/JS/Python syntax, mocked install/upgrade/rollback, upstream archive structure, staging size and setting keys. This is not a live Cinnamon GUI test. On-device rendering, autostart after reboot, hardware brightness, tray icon contrast and persistent storage use need validation.

## Sources and licensing

Original installer/applets: MIT. Third-party assets are fetched from their original repositories at pinned commits; their notices are preserved, not relicensed. No XFCE installer, system packages, kernel, bootloader or login-manager modifications.

- [B00merang Catalina](https://github.com/B00merang-Project/macOS-Catalina/tree/e138f0ff5340342c5ac09dd5460abe587ac3c2de)
- [Catalina Reloaded](https://github.com/kem-a/Catalina-reloaded/tree/cbc130c1339da759dc23508545d347863f59888d) (GPL-3.0; derived from Os-Catalina-icons; individual asset provenance not independently audited)
- [Plank Reloaded](https://github.com/zquestz/plank-reloaded/tree/0.11.178)
- [Cinnamon](https://github.com/linuxmint/cinnamon/tree/6.6.0)

A true application-global menu and automatic recoloring of third-party bitmap tray icons are not implemented. Please report screenshots and the installed versions when something does not render correctly.
