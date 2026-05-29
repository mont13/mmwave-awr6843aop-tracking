# mmWave 60GHz AWR6843AOPEVM — People Tracking

Live visualizer pro 3D People Tracking demo na TI **AWR6843AOPEVM** (60 GHz mmWave radar s anténami integrovanými v pouzdře). Repo obsahuje **TI firmware**, **CFG soubory** a **Python skripty** pro vykreslení detekovaných osob v reálném čase.

```
┌─────────────── místnost (top-down) ───────────────┐
│                                                   │
│       ⬤ #1 ──→ (v=0.4 m/s, range=2.3m)           │
│                                                   │
│              ⬤ #2 (stoji)                        │
│                                                   │
│  ▲ radar (X=0, Y=0)                               │
└───────────────────────────────────────────────────┘
```

## Rychlý start

```bash
git clone https://github.com/mont13/mmwave-awr6843aop-tracking.git
cd mmwave-awr6843aop-tracking
pip install pyserial matplotlib numpy
python tracker_visualizer.py    # Linux
# Windows: python tracker_visualizer.py --cli COM3 --dat COM4
```

Detail instalace pro Linux/Windows/Docker → **[INSTALL.md](INSTALL.md)**
Postup pro flashování firmwaru → **[FLASH_INSTRUKCE.md](FLASH_INSTRUKCE.md)**

## Hardware setup

**Board:** AWR6843AOPEVM Rev G (60 GHz, 4 RX × 3 TX antenna-on-package)

**Switch settings pro běžné použití (Modular USB + Functional):**
| Switch | Hodnota | Význam |
|---|---|---|
| **S1** | `0000` (vše OFF) | UART → CP2105, SOP0+SOP1 pulled down |
| **S2** | `0000` (vše OFF) | Žádný BT, žádný mux na 60-pin |
| **S3** | `OFF` | SOP2 pulled down = **Functional mode** (běží firmware) |

Pro **flashing** stačí přepnout `S3 = ON` (SOP2 pulled up → bootloader) a stisknout `SW2` (reset).

**USB:** stačí jeden kabel do **EMULATOR USB portu (J5)**. J1 (Power Only) je doporučen jen pro vyšší duty cycle.

**Po enumeraci se objeví 2 porty:**
- `/dev/ttyUSB0` (Linux) / `COMx` (Win) = CP2105 **Enhanced** = CLI/config @ **115200 baud**
- `/dev/ttyUSB1` (Linux) / `COMy` (Win) = CP2105 **Standard** = data port @ **921600 baud**

## Obsah repa

| Soubor | Účel |
|---|---|
| **`firmware/3D_people_track_6843_and_6843AOP.bin`** | TI 3D People Tracking firmware (z `git.ti.com/git/mmwave_radar/mmwave_ti_ros.git`) |
| `firmware/xwr64xxAOP_(6843AOP)_mmw_demo.bin` | TI Out-of-Box demo (pro návrat) |
| `firmware/*.bin` | Další TI demos (xwr14xx, 16xx, 18xx, small obstacle) |
| **`cfg/6843AOP_Tracking.cfg`** | Hlavní CFG pro People Tracking |
| **`cfg/6843AOP_Tracking_Strict.cfg`** | Přísnější tracker (filtruje falešné z odrazů) |
| `cfg/6843AOP_FineMotion.cfg` | Detekuje i drobné pohyby (dýchání) |
| `cfg/6843AOP_StaticTracking.cfg` | Včetně statických objektů |
| `cfg/6843AOP_Standard.cfg` | Raw point cloud bez trackeru |
| `cfg/AOP_3d_Tracking.cfg` | 3D tracking, alternativní config |
| `xwr68xx_AOP_profile.cfg` | Out-of-Box CFG (best range res, 10 fps) |
| **`tracker_visualizer.py`** | Live visualizer pro People Tracking (target list, ID, trasy) |
| `mmwave_visualizer.py` | Visualizer pro Out-of-Box demo (raw point cloud) |
| `mmwave_reader.py` | Textový reader (debug — výpis XYZ + SNR v terminálu) |
| `Dockerfile` | Reprodukovatelné prostředí |
| `swru546e.pdf` | TI manuál (HW reference, viz níže) |

## TI manuál (swru546e.pdf)

Pro AWR6843AOPEVM Rev G jsou v PDF nejdůležitější:
- **Kapitola 4.6 — Switch Settings** — pinout a popis S1/S2/S3 (SOP0/1/2)
- **Kapitola 4.7 — Muxing Scheme** — kam jde UART, SPI, CAN (S1.1, S2.1, S2.3)
- **Kapitola 4.7.1 — SOP Configuration** — flashing vs functional vs MMWAVEICBOOST mode (tabulka 4-3)
- **Figure 4-12** — vizuální guide pro Modular USB mode (S1.x=OFF, S2.x=OFF, S3=OFF/ON)

TI produktová stránka navíc potvrzuje, že AWR6843AOPEVM **podporuje point-cloud data přes USB** a **single USB cable for power and data** (jeden kabel stačí pro běžné použití).

## Co mmWave radar reálně umí

**Umí:**
- Detekovat přítomnost a počet objektů (point cloud + tracker)
- Měřit vzdálenost (±4 cm), rychlost (doppler ±0.13 m/s), úhel (±50° FOV s tímto CFG)
- Funguje ve tmě, mlze, kouři, dešti

**NEumí:**
- Obrys / siluetu osoby jako kamera (body jsou řídké, ne souvislá kontura)
- Identifikaci konkrétní osoby (kdo to je)
- Detaily obličeje / oblečení

**S firmware v tomto repu uvidíš:**
- ID číslo každé sledované osoby (#1, #2, …)
- Pozici (X, Y, Z) v rámci `boundaryBox -1.8 1.8 0.2 6.5 0.0 2.0` (X×Y×Z v metrech)
- Vektor pohybu + trasu kudy šel
- Výškový sloupec (od `minZ` do `maxZ` z TLV 1012)

## Tipy na dobré detekce

1. **Postav radar napevno** (na stůl / trojnožku), anténa (černá ploška) kolmo dopředu
2. **Vyklid prostor** 0–7 m před radarem od kovových objektů (monitor, notebook)
3. **Stoj 1.5–3 m před ním** ve směru Y (vpřed od antény)
4. Tracker potřebuje **2–3 sekundy** na "lock-in"
5. Pokud vidíš moc falešných tracků, zkus `cfg/6843AOP_Tracking_Strict.cfg`

## Licence firmwaru

Binary v `firmware/` jsou převzaty z TI veřejného git repa:
```
https://git.ti.com/git/mmwave_radar/mmwave_ti_ros.git
```
Copyright (C) Texas Instruments Incorporated. Použití podléhá TI mmWave SDK License.
