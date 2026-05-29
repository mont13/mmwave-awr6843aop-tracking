# Flash People Tracking firmware na AWR6843AOPEVM

## Co flashneme

**Binary:** `<repo>/firmware/3D_people_track_6843_and_6843AOP.bin` (625 KB)

To je oficiální TI **3D People Tracking** firmware z TI's git repo `git.ti.com/git/mmwave_radar/mmwave_ti_ros.git`. Po flashi bude chip:
- Detekovat osoby (clustery z point cloudu)
- Tracker přiřadí každé osobě **unikátní ID číslo** (#1, #2, #3, …)
- Vypočítá pozici, výšku, rychlost
- Posílá rozšířený TLV stream s **Target list TLVs** (typ 1010+)

## Postup

### KROK 1: Otevři UniFlash GUI

```
~/ti/uniflash_9.5.0/uniFlashGUI.sh
```

(Možná už ho máš otevřený.)

### KROK 2: Vyber chip a connection

1. Do searchboxu "Enter Device Name" napiš **`6843`**
2. Vyber **`IWR6843AOPEVM`** (nebo `AWR6843AOPEVM`, jsou identické pro flashing)
3. V sekci **"Choose Your Connection"** vyber **`Serial Connection`**
4. Klikni **`Start`** dole

### KROK 3: Konfiguruj flash session

Otevře se flash editor. Tam:

1. V **Program** sekci (vlevo):
   - **Flash Image(s):** klik `Browse` → vyber:
     ```
     <repo>/firmware/3D_people_track_6843_and_6843AOP.bin
     ```
   - Binary type: `[Application]` (default)

2. V **Settings & Utilities** (vlevo):
   - **COM Port:** zadej `/dev/ttyUSB0`
   - **Bin Type:** `META_IMAGE1` (nebo `Application`)

### KROK 4: Přepni chip do flashing modu

⚠️ **Toto je důležité:**

1. **S3 = ON** (SOP2 pulled up → flashing bootloader režim)
2. **Stiskni SW2 (reset)** — chip naskočí v bootloaderu, čeká na flash

### KROK 5: Flashni

Klikni **`Load Image`** vlevo nahoře (zelené tlačítko).

UniFlash:
- Otevře `/dev/ttyUSB0`
- Pošle binary přes xmodem-1k
- Verifikuje
- Trvá ~30-60 sekund

Hláška **`[FLASH] Success`** = hotovo ✓

### KROK 6: Vrať chip do functional modu

1. **S3 = OFF** (SOP2 pulled down → běží user firmware)
2. **Stiskni SW2 (reset)** — chip nabootuje People Tracking demo

### KROK 7: Ověř banner

```
python3 -m serial.tools.miniterm /dev/ttyUSB0 115200 --raw
```

Stiskni reset SW2 v terminálu. Měl bys vidět něco jako:
```
mmWave Industrial Toolbox - People Tracking Demo
SDK Version: x.x.x.x
mmwDemo:/>
```

Pokud ano → flash úspěšný!

### KROK 8: Pusť visualizer

Pro Tracker output budeme potřebovat **rozšířený parser** (Out-of-Box visualizer parsuje jen detected points, ne tracker target list). Po flashi napíšu novy visualizer.

## Návrat na Out-of-Box demo (kdyby něco)

Stejný postup s binary:
```
~/ti/mmwave_sdk_03_06_02_00-LTS/packages/ti/demo/xwr64xx/mmw/xwr64xxAOP_mmw_demo.bin
```
(po instalaci TI mmWave SDK do `~/ti/`)

nebo (alternativně, již v repu):
```
<repo>/firmware/xwr64xxAOP_(6843AOP)_mmw_demo.bin
```

Oba dají stejnou funkcionalitu: raw point cloud (banner `xWR64xx MMW Demo`).
