# mmWave 60GHz AWR6843AOPEVM — People Tracking

## Instalace

Tři cesty podle prostředí — viz **[INSTALL.md](INSTALL.md)**:
- **A) Native Linux** (Ubuntu 24.04)
- **B) Native Windows** — nejjednodušší pro Win kolegu, jen Python + USB driver
- **C) Docker** — viz `Dockerfile`, vyžaduje USB passthrough

Minimum pro spuštění visualizeru (předpoklad: chip má People Tracking firmware):
- Python 3.10+ s `pyserial`, `matplotlib`, `numpy`
- AWR6843AOPEVM přes USB → enumeruje 2 COM porty (Linux: `/dev/ttyUSB0/1`, Win: `COM3/4`)
- Spustit: `python tracker_visualizer.py`



## Aktuální stav (záloha pro návrat zpět)

- **Board:** AWR6843AOPEVM Rev G
- **Firmware na chipu (před změnou):** `xWR64xx MMW Demo 03.05.00.04` (Out-of-Box demo z mmWave SDK 3.5.0.4)
- **Switch settings pro normální běh (Modular USB + Functional):**
  - S1 = `0000` (vše OFF) → UART na CP2105, SOP0 a SOP1 pulled down
  - S2 = `0000` (vše OFF)
  - S3 = `OFF` (SOP2 pulled down) = Functional mode
- **Switch pro flashing:** S3 = `ON` (SOP2 pulled up)
- **USB:** stačí EMULATOR USB port (J5), J1 power-only jen pro vyšší duty cycle
- **Porty po enumeraci:**
  - `/dev/ttyUSB0` = CP2105 Enhanced = CLI / config @ 115200 baud
  - `/dev/ttyUSB1` = CP2105 Standard = data port @ 921600 baud

## Soubory v tomto adresáři

| Soubor | Účel |
|--------|------|
| `swru546e.pdf` | TI manuál (HW reference) |
| `xwr68xx_AOP_profile.cfg` | CFG pro Out-of-Box demo (Best Range Res, 10 fps, ~9 m) |
| `mmwave_reader.py` | Textový reader — pošle CFG, vypisuje XYZ + SNR do terminálu |
| `mmwave_visualizer.py` | Live 3D + top-down plot v matplotlib |

## Rychlý test (Out-of-Box demo)

```bash
# 1) Ověření že chip žije a firmware běží
python3 -m serial.tools.miniterm /dev/ttyUSB0 115200 --raw
# Stiskni SW2 (reset). Měl bys vidět: xWR64xx MMW Demo 03.05.00.04 a mmwDemo:/> prompt.
# Ukončit: Ctrl+] (na CZ klávesnici AltGr+G), nebo zavřít terminál.

# 2) Spustit visualizer (zavři miniterm a stiskni reset boardu)
cd <repo>
python3 mmwave_visualizer.py
```

## Flashing — co je potřeba pro výměnu firmwaru

### Krok 1 — stáhnout firmware binary

**Pro People Counting demo (rozpoznávání osob, tracking):**
- TI Resource Explorer: `https://dev.ti.com/tirex/` → vyhledat "people counting IWR6843AOP"
- Lab: **3D People Counting** nebo **Overhead People Counting**
- Stáhnout binary: `pplcount_app_xwr68xx_AOP.bin` (nebo podobně podle revize)

**Pro návrat zpět na Out-of-Box demo:**
- TI mmWave SDK 3.5: `https://www.ti.com/tool/MMWAVE-SDK`
- Linux installer, po instalaci v: `mmwave_sdk_03_05_00_04/packages/ti/demo/xwr68xx/mmw/xwr68xx_AOP_mmw_demo.bin`

Obě stahování vyžadují **TI account** (registrace zdarma).

### Krok 2 — stáhnout flashovací nástroj

- TI UniFlash: `https://www.ti.com/tool/UNIFLASH`
- Linux installer, ~300 MB
- Nebo CLI varianta `dslite.sh`

### Krok 3 — flashnout

1. Přepnout **S3 = ON** (Flashing mode, SOP2 pulled up)
2. Stisknout **SW2 (reset)** — chip naskočí v bootloader módu
3. V UniFlash:
   - Device: `IWR6843AOP`
   - Connection: `Serial Connection`
   - COM port: `/dev/ttyUSB0`
   - Vybrat `.bin` soubor
   - Klik `Load Image`
4. Po dokončení: **S3 = OFF**, **SW2 reset**
5. Otestovat: `python3 -m serial.tools.miniterm /dev/ttyUSB0 115200 --raw` + reset → uvidíš banner nového dema

## Co mmWave radar reálně umí (očekávání)

**Umí:**
- Detekovat přítomnost objektů (point cloud)
- Měřit vzdálenost (±4 cm), rychlost (doppler ±0.13 m/s), úhel (±60° azimuth/elevation FOV)
- Funguje ve tmě, mlze, kouři, dešti

**NEumí:**
- Obrys / siluetu osoby jako kamera (body jsou řídké, ne souvislá kontura)
- Identifikaci konkrétní osoby
- Detaily obličeje / oblečení

**Realistické TI demos pro AOPEVM:**
- **Out-of-Box demo** — raw point cloud (aktuální)
- **People Counting** — clustering + tracking + ID osob na mapě
- **3D People Counting** — to samé v 3D
- **Vital Signs** — měření dechu/tepu z odrazu hrudníku (1-2 m)
- **Gesture Recognition** — detekce gest rukou
- **Fall Detection** — detekce pádu (pokles Z souřadnice)
