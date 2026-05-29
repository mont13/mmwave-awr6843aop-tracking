#!/usr/bin/env python3
"""
mmWave reader pro xWR6843AOPEVM s Out-of-Box mmW Demo (SDK 3.5).

Postup:
  1. Otevre CLI port (ttyUSB0 @ 115200), posle CFG radek po radku.
  2. Otevre DATA port (ttyUSB1 @ 921600), poslouchá binarni TLV stream.
  3. Pro kazdy frame vypise pocet detected points a souradnice X,Y,Z + doppler.

Pouziti:
  python3 mmwave_reader.py                                  # default cesty
  python3 mmwave_reader.py --cfg xwr68xx_AOP_profile.cfg
  python3 mmwave_reader.py --cli /dev/ttyUSB0 --dat /dev/ttyUSB1
  python3 mmwave_reader.py --stop                           # jen posle sensorStop
"""

import argparse
import struct
import sys
import time
from pathlib import Path

import serial

MAGIC = b"\x02\x01\x04\x03\x06\x05\x08\x07"
HEADER_FMT = "<IIIIIIII"  # version, totalLen, platform, frameNum, cpuCycles, numObj, numTLVs, subFrame
HEADER_LEN = struct.calcsize(HEADER_FMT)

# TLV types z mmWave SDK 3.5 demo
TLV_DETECTED_POINTS = 1
TLV_RANGE_PROFILE = 2
TLV_NOISE_PROFILE = 3
TLV_AZIMUT_STATIC_HEAT_MAP = 4
TLV_RANGE_DOPPLER_HEAT_MAP = 5
TLV_STATS = 6
TLV_DETECTED_POINTS_SIDE_INFO = 7


def send_config(cli_port: str, cfg_path: Path) -> None:
    print(f"[CFG] Posilam {cfg_path} -> {cli_port}", flush=True)
    cli = serial.Serial(cli_port, 115200, timeout=0.5)
    cli.reset_input_buffer()
    lines = cfg_path.read_text().splitlines()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("%") or line.startswith("#"):
            continue
        cli.write((line + "\n").encode())
        time.sleep(0.05)
        # precti odezvu (Done / Error)
        resp = cli.read(1024).decode("utf-8", errors="replace")
        marker = "OK" if "Done" in resp else ("ERR" if "Error" in resp else "..")
        print(f"  [{marker}] {line}", flush=True)
        if "Error" in resp:
            print(f"     >>> {resp.strip()}", flush=True)
    cli.close()
    print("[CFG] hotovo, sensor by mel bezet", flush=True)


def send_stop(cli_port: str) -> None:
    print(f"[STOP] sensorStop -> {cli_port}", flush=True)
    cli = serial.Serial(cli_port, 115200, timeout=0.5)
    cli.write(b"sensorStop\n")
    time.sleep(0.2)
    resp = cli.read(1024).decode("utf-8", errors="replace")
    print(resp)
    cli.close()


def find_magic(buf: bytes, start: int = 0) -> int:
    return buf.find(MAGIC, start)


def parse_detected_points(payload: bytes, num_obj: int) -> list:
    # SDK 3.5: kazdy point je 4 floaty (x, y, z, velocity) = 16 bytes
    point_fmt = "<ffff"
    point_size = struct.calcsize(point_fmt)
    points = []
    for i in range(num_obj):
        off = i * point_size
        if off + point_size > len(payload):
            break
        x, y, z, v = struct.unpack_from(point_fmt, payload, off)
        points.append((x, y, z, v))
    return points


def parse_side_info(payload: bytes, num_obj: int) -> list:
    # SDK 3.5: kazdy zaznam = 2 int16 (snr, noise), kazde * 0.1 dB
    side = []
    for i in range(num_obj):
        off = i * 4
        if off + 4 > len(payload):
            break
        snr, noise = struct.unpack_from("<hh", payload, off)
        side.append((snr * 0.1, noise * 0.1))
    return side


def read_stream(data_port: str, baud: int = 921600) -> None:
    print(f"[DAT] Otviram {data_port} @ {baud}", flush=True)
    ser = serial.Serial(data_port, baud, timeout=0.05)
    ser.reset_input_buffer()
    buf = bytearray()
    frames_seen = 0

    print("[DAT] Cekam na TLV stream... (Ctrl+C pro ukonceni)\n", flush=True)
    try:
        while True:
            chunk = ser.read(4096)
            if chunk:
                buf.extend(chunk)

            # zpracuj vsechny kompletni framy v bufferu
            while True:
                idx = find_magic(buf)
                if idx < 0:
                    if len(buf) > 65536:
                        buf = buf[-1024:]
                    break

                # zahod data pred magic
                if idx > 0:
                    del buf[:idx]

                # mame magic word, potrebujeme alespon hlavicku
                if len(buf) < len(MAGIC) + HEADER_LEN:
                    break

                header = struct.unpack_from(HEADER_FMT, buf, len(MAGIC))
                version, total_len, platform, frame_num, cpu_cycles, num_obj, num_tlvs, sub_frame = header

                if total_len < len(MAGIC) + HEADER_LEN or total_len > 65536:
                    # vadny header, posun za magic
                    del buf[:len(MAGIC)]
                    continue

                if len(buf) < total_len:
                    break  # cekej na zbytek

                packet = bytes(buf[:total_len])
                del buf[:total_len]
                frames_seen += 1

                # parsuj TLVs
                points = []
                side_info = []
                off = len(MAGIC) + HEADER_LEN
                for _ in range(num_tlvs):
                    if off + 8 > len(packet):
                        break
                    tlv_type, tlv_len = struct.unpack_from("<II", packet, off)
                    off += 8
                    tlv_payload = packet[off:off + tlv_len]
                    off += tlv_len

                    if tlv_type == TLV_DETECTED_POINTS:
                        points = parse_detected_points(tlv_payload, num_obj)
                    elif tlv_type == TLV_DETECTED_POINTS_SIDE_INFO:
                        side_info = parse_side_info(tlv_payload, num_obj)

                # vypis souhrn
                print(f"frame={frame_num:>5}  objects={num_obj:>3}  TLVs={num_tlvs}", flush=True)
                for i, (x, y, z, v) in enumerate(points[:10]):  # max 10 bodu na frame
                    snr = side_info[i][0] if i < len(side_info) else 0.0
                    print(f"  #{i:>2}  x={x:+6.2f}m y={y:+6.2f}m z={z:+6.2f}m  v={v:+5.2f}m/s  SNR={snr:5.1f}dB", flush=True)
                if num_obj > 10:
                    print(f"  ... ({num_obj - 10} dalsich bodu)", flush=True)
    except KeyboardInterrupt:
        print(f"\n[DAT] Konec, prijato {frames_seen} framu.", flush=True)
    finally:
        ser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", default="/dev/ttyUSB0", help="CLI UART (default ttyUSB0)")
    ap.add_argument("--dat", default="/dev/ttyUSB1", help="Data UART (default ttyUSB1)")
    ap.add_argument("--cfg", default="xwr68xx_AOP_profile.cfg", help="cesta k CFG souboru")
    ap.add_argument("--stop", action="store_true", help="jen posli sensorStop a skonci")
    ap.add_argument("--no-send", action="store_true", help="preskoc posilani CFG, jen poslouchej data")
    args = ap.parse_args()

    if args.stop:
        send_stop(args.cli)
        return

    cfg = Path(args.cfg)
    if not args.no_send:
        if not cfg.exists():
            print(f"CFG soubor neexistuje: {cfg}", file=sys.stderr)
            sys.exit(1)
        send_config(args.cli, cfg)
        time.sleep(0.3)

    read_stream(args.dat)


if __name__ == "__main__":
    main()
