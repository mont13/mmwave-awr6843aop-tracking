# Instalace — AWR6843AOPEVM People Tracking

3 cesty podle prostředí:
- **A) Native Linux** (Ubuntu 24.04) — to co používáme my
- **B) Native Windows** — nejjednodušší pro Windows kolegu, jen Python
- **C) Docker** (Linux host nebo WSL2) — reprodukovatelné prostředí

---

## A) Native Linux (Ubuntu 24.04)

### 1. System libraries

```bash
sudo apt update
sudo apt install -y \
  python3-pip python3-tk python3-pil.imagetk \
  libusb-0.1-4
```

`libgconf-2-4` byl odstraněn v Ubuntu 24, ale UniFlash ho vyžaduje — stáhnout z 22.04:

```bash
cd /tmp
wget http://archive.ubuntu.com/ubuntu/pool/universe/g/gconf/gconf2-common_3.2.6-7ubuntu2_all.deb
wget http://archive.ubuntu.com/ubuntu/pool/universe/g/gconf/libgconf-2-4_3.2.6-7ubuntu2_amd64.deb
sudo dpkg -i gconf2-common_3.2.6-7ubuntu2_all.deb libgconf-2-4_3.2.6-7ubuntu2_amd64.deb
```

### 2. Python balíčky

```bash
pip3 install --user pyserial matplotlib numpy
```

(Volitelně pro download skripty: `pip3 install --user playwright && playwright install chromium`)

### 3. TI UniFlash (pro flash firmwaru)

1. `https://www.ti.com/tool/UNIFLASH` → Download → Linux 64-bit (~300 MB)
2. Vyžaduje TI account zdarma
3. `chmod +x uniflash_setup_*.run && ./uniflash_setup_*.run`
4. Default cesta `~/ti/uniflash_9.5.0/`

### 4. User v dialout group (přístup k /dev/ttyUSB*)

```bash
sudo usermod -aG dialout $USER
# reload login (logout/login nebo nový terminál)
```

---

## B) Native Windows (jen vizualizace, bez flashe)

Pokud kolega nemá flashovat firmware (radar už je flashed), stačí mu **Python + USB driver**.

### 1. Python 3.10+

Stáhnout z `https://www.python.org/downloads/` → instalátor → **zaškrtnout "Add Python to PATH"**.

### 2. CP210x USB-to-UART driver (pravděpodobně už máš)

`https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers` → Windows driver

Po instalaci se AOPEVM v Device Manageru objeví jako **dva COM porty**:
- `Silicon Labs Dual CP2105 USB to UART Bridge: Enhanced COM Port (COMx)` — CLI
- `Silicon Labs Dual CP2105 USB to UART Bridge: Standard COM Port (COMy)` — data

Zapamatuj si čísla `COMx` a `COMy`.

### 3. Python balíčky

```cmd
pip install pyserial matplotlib numpy
```

### 4. Spuštění visualizeru

Naklonuj / stáhni repo:

```cmd
git clone <repo-url>
cd mmwave-60ghz
python tracker_visualizer.py --cli COM3 --dat COM4
```

(nahraď `COM3`/`COM4` reálnými čísly z Device Manageru)

### 5. UniFlash pro Windows (jen pokud chce flashovat)

`https://www.ti.com/tool/UNIFLASH` → Windows installer.

---

## C) Docker (Linux host / WSL2)

Repo obsahuje `Dockerfile`. Build + spuštění:

```bash
docker build -t mmwave-tracker .

# Linux: USB passthrough přes --device
docker run --rm -it \
  --device=/dev/ttyUSB0 --device=/dev/ttyUSB1 \
  -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
  mmwave-tracker

# WSL2 (Windows): nejdřív USB attach do WSL přes usbipd-win
# https://learn.microsoft.com/en-us/windows/wsl/connect-usb
```

⚠️ **Windows + Docker Desktop:** USB passthrough do containeru je komplikované (vyžaduje `usbipd-win`). Pro pure visualization je **Variant B (native Python)** jednodušší.

---

## Co je v repu

Po `git clone` máš všechno potřebné — **bez stahování čehokoliv jiného** můžeš spustit visualizer:

| Soubor | Účel |
|---|---|
| `firmware/3D_people_track_6843_and_6843AOP.bin` | TI People Tracking firmware (z `git.ti.com/git/mmwave_radar/mmwave_ti_ros.git`) |
| `firmware/xwr64xxAOP_(6843AOP)_mmw_demo.bin` | TI Out-of-Box demo (pro návrat) |
| `cfg/6843AOP_Tracking.cfg` | CFG pro tracking |
| `cfg/6843AOP_Tracking_Strict.cfg` | Přísnější filtrace falešných tracků |
| `cfg/6843AOP_*.cfg` | Další varianty (FineMotion, Standard, StaticTracking) |
| `tracker_visualizer.py` | Live visualizer pro tracker output |
| `mmwave_visualizer.py` | Visualizer pro Out-of-Box demo (raw point cloud) |
| `mmwave_reader.py` | Textový reader (debug, výpis v terminálu) |
| `FLASH_INSTRUKCE.md` | Postup pro UniFlash GUI |

## Co potřebuje TI account

Jen tyto věci (a jen pokud flashuješ jiný firmware nebo upgraduješ):
- **UniFlash** (pro flash) — `https://www.ti.com/tool/UNIFLASH`
- **mmWave SDK** (pokud chce stahovat originální Out-of-Box demo) — `https://www.ti.com/tool/MMWAVE-SDK`

Pro běh dodaného People Tracking firmware **TI account není potřeba** — máš vše v repu.
