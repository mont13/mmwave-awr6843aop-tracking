#!/usr/bin/env python3
"""
Stahne Radar Toolbox Linux installer pres Playwright s ulozenymi TI cookies.
Hleda Download tlacitka na stranne, klika je, zachytava download soubory.
"""

import time
from pathlib import Path
from playwright.sync_api import sync_playwright

DOWNLOAD_DIR = Path.home() / "Downloads"
PROFILE_DIR = Path.home() / ".cache" / "playwright-ti"
TIMEOUT_MS = 30 * 60 * 1000

DOWNLOAD_URLS = [
    "https://www.ti.com/tool/download/RADAR-TOOLBOX",
    "https://www.ti.com/tool/download/RADAR-TOOLBOX/3.30.00.06",
]

def main() -> None:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True,
            downloads_path=str(DOWNLOAD_DIR),
            args=["--start-maximized"],
            viewport=None,
        )

        downloaded = []
        def on_download(d):
            target = DOWNLOAD_DIR / d.suggested_filename
            print(f"[DL] {d.suggested_filename}", flush=True)
            d.save_as(str(target))
            mb = target.stat().st_size / 1024 / 1024
            print(f"[DL] Hotovo: {target} ({mb:.1f} MB)", flush=True)
            downloaded.append(target)
        ctx.on("download", on_download)

        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for url in DOWNLOAD_URLS:
            print(f"[GO] {url}", flush=True)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except Exception as e:
                print(f"[GO] err: {e}", flush=True)
                continue
            time.sleep(3)
            if "404" in page.title() or "can't find" in page.content().lower()[:5000]:
                print("[GO] 404, dalsi URL", flush=True)
                continue

            print(f"[OK] {url} → {page.title()}", flush=True)
            print("[INFO] Hledam Download tlacitka...", flush=True)

            # 1) Zobraz vsechny download odkazy a tlacitka
            links = page.eval_on_selector_all(
                "a, button",
                """els => els.filter(e => /download|linux/i.test(e.textContent || ''))
                                     .map(e => ({tag: e.tagName, txt: (e.textContent||'').trim().slice(0,80), href: e.href || '', cls: e.className}))"""
            )
            for l in links[:30]:
                print(f"  {l['tag']:6} | {l['txt'][:60]:60} | {l.get('href','')[:80]}", flush=True)

            # 2) Kliknu prvni Download tlacitko (Linux pokud najdu)
            linux_btn = page.query_selector("a:has-text('Linux'), button:has-text('Linux')")
            if not linux_btn:
                linux_btn = page.query_selector("a:has-text('Download'), button:has-text('Download')")
            if linux_btn:
                txt = (linux_btn.text_content() or "").strip()
                print(f"[CLICK] {txt[:60]}", flush=True)
                try:
                    linux_btn.click(timeout=10000)
                    time.sleep(3)
                except Exception as e:
                    print(f"[CLICK] err: {e}", flush=True)

            # 3) Pokud se objevil license dialog, accept
            try:
                accept = page.query_selector("button:has-text('Accept'), button:has-text('I agree'), button:has-text('Agree')")
                if accept:
                    print("[ACCEPT] License dialog", flush=True)
                    accept.click(timeout=10000)
                    time.sleep(2)
            except Exception:
                pass

            # 4) Pockaj na download (az 60s)
            for _ in range(60):
                if downloaded:
                    break
                time.sleep(1)
            if downloaded:
                print(f"[OK] Stazeno {len(downloaded)} souboru.", flush=True)
                break

        if not downloaded:
            print("[WARN] Zadny download nezachycen. Vidis na stranne Download tlacitko? Klikni ho rucne.", flush=True)
            print("       Skript ceka 5 minut na manualni download.", flush=True)
            for _ in range(300):
                if downloaded:
                    break
                time.sleep(1)

        print(f"\n[DONE] Celkem stazeno {len(downloaded)} souboru:")
        for f in downloaded:
            print(f"  {f}")
        time.sleep(2)
        ctx.close()


if __name__ == "__main__":
    main()
