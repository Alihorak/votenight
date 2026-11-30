# Douze Punkte Simulator

A scoreboard for song-contest style voting shows – Windows app with automatic updates.

**Download:** the newest `DouzePunkte-Setup-x.y.z.exe` from [Releases](../../releases/latest). Installed apps update themselves.

## How a new version ships
1. Change the app in `web/src.html` (the whole app: HTML, CSS, JS).
2. Raise `"version"` in `package.json` (e.g. 1.0.1 → 1.0.2) and commit to `main`.
3. GitHub Actions builds the installer on Windows and publishes release `v<version>` with `latest.yml`. Every installed copy downloads it and offers “Restart now”.

## Files
- `web/src.html` – the app · `web/flags/*.webp` – flag sheets (rectangle `obd`, square `ctv`, circle `kruh`; 278 countries and regions)
- `main.js`, `preload.js` – the desktop shell (Electron): control window + scoreboard window on the second monitor, updater
- `tools/build.py` – makes `app/` (desktop, offline fonts) and `dist-web/index.html` (web version)

Sample contest data: Wikipedia contributors, CC BY-SA 4.0. Fonts: Outfit, Syne, Exo 2 (SIL OFL).
