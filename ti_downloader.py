#!/usr/bin/env python3
"""
Otevre Chromium (Playwright), navedeš se rucne na TI download stranku.
Skript zachytava VSECHNY downloads a uklada je do ~/Downloads/.

Postup:
  1. Spust:    python3 ti_downloader.py
  2. Otevre se Chrome okno s ti.com.
  3. Prihlas se rucne (Sign In nahore).
  4. Postupne navstiv:
       https://www.ti.com/tool/MMWAVE-INDUSTRIAL-TOOLBOX  -> Download -> Linux installer -> Accept license
       https://www.ti.com/tool/UNIFLASH                    -> Download -> Linux 64-bit -> Accept license
  5. Az se obe staze, vrat se do terminalu a stiskni Enter pro ukonceni.

Cookies se ulozi do ~/.cache/playwright-ti/ takze pristi spusteni uz nemusis loginout.
"""

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

DOWNLOAD_DIR = Path.home() / "Downloads"
PROFILE_DIR = Path.home() / ".cache" / "playwright-ti"
PROFILE_DIR.mkdir(parents=True, exist_ok=True)

# Velke TI installery se stahuji nekolik minut
DOWNLOAD_TIMEOUT_MS = 30 * 60 * 1000

URLS_TO_VISIT = [
    "https://www.ti.com/tool/MMWAVE-INDUSTRIAL-TOOLBOX",
    "https://www.ti.com/tool/UNIFLASH",
]


def main() -> None:
    print(f"[INFO] Profile: {PROFILE_DIR}")
    print(f"[INFO] Download dir: {DOWNLOAD_DIR}")
    print()

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True,
            downloads_path=str(DOWNLOAD_DIR),
            args=["--start-maximized"],
            viewport=None,
        )

        downloaded_files: list[Path] = []

        def on_download(download) -> None:
            target = DOWNLOAD_DIR / download.suggested_filename
            print(f"[DL] Zacina: {download.suggested_filename}", flush=True)
            try:
                download.save_as(str(target))
                size_mb = target.stat().st_size / (1024 * 1024)
                print(f"[DL] Hotovo: {target} ({size_mb:.1f} MB)", flush=True)
                downloaded_files.append(target)
            except Exception as e:
                print(f"[DL] CHYBA: {e}", flush=True)

        context.on("download", on_download)

        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.ti.com")

        print("=" * 70)
        print("BROWSER JE OTEVRENY.")
        print()
        print("1) PRIHLAS SE v browseru (Sign In nahore vpravo)")
        print()
        print("2) POSTUPNE NAVSTIV tyto URL a klikni Download:")
        for url in URLS_TO_VISIT:
            print(f"   - {url}")
        print()
        print("   Pri kazdem: Download -> vyber Linux variantu -> Accept license.")
        print()
        print("3) Az se obe soubory stazi, stiskni ENTER v tomto terminalu.")
        print("=" * 70)
        try:
            input("\nCekam... stiskni Enter az bude vse stazeno: ")
        except (KeyboardInterrupt, EOFError):
            pass

        print()
        if downloaded_files:
            print("[OK] Stazeno:")
            for f in downloaded_files:
                size_mb = f.stat().st_size / (1024 * 1024)
                print(f"   {f} ({size_mb:.1f} MB)")
        else:
            print("[!] Zadne stahovani nedoslo. Mozna jsi soubor ulozil rucne pres Save As?")
            print(f"    Zkontroluj: ls -la {DOWNLOAD_DIR}/")

        context.close()


if __name__ == "__main__":
    main()
