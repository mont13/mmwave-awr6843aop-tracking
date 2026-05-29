#!/usr/bin/env python3
"""
Live 3D visualizer pro xWR6843AOPEVM Out-of-Box demo.

Spusti:
  python3 mmwave_visualizer.py

Pred spustenim: stiskni SW2 (reset) na boardu, aby chip byl v idle.
Pro ukonceni: zavri okno, nebo Ctrl+C v terminalu.
"""

import argparse
import struct
import sys
import time
from pathlib import Path

import matplotlib
for _bk in ("TkAgg", "Qt5Agg", "QtAgg", "WxAgg"):
    try:
        matplotlib.use(_bk, force=True)
        break
    except Exception:
        continue

import matplotlib.pyplot as plt
import numpy as np
import serial
from matplotlib.gridspec import GridSpec
print(f"[VIS] matplotlib backend: {matplotlib.get_backend()}", flush=True)

MAGIC = b"\x02\x01\x04\x03\x06\x05\x08\x07"
HEADER_FMT = "<IIIIIIII"
HEADER_LEN = struct.calcsize(HEADER_FMT)
TLV_DETECTED_POINTS = 1
TLV_DETECTED_POINTS_SIDE_INFO = 7


def send_config(cli_port: str, cfg_path: Path) -> None:
    print(f"[CFG] -> {cli_port}", flush=True)
    cli = serial.Serial(cli_port, 115200, timeout=0.5)
    cli.reset_input_buffer()
    for line in cfg_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(("%", "#")):
            continue
        cli.write((line + "\n").encode())
        time.sleep(0.05)
        resp = cli.read(1024).decode("utf-8", errors="replace")
        ok = "Done" in resp
        print(f"  {'OK' if ok else '??'} {line}", flush=True)
    cli.close()
    print("[CFG] sensor running", flush=True)


def parse_frame(packet: bytes):
    """Vraci (frame_num, points[], snrs[])."""
    header = struct.unpack_from(HEADER_FMT, packet, len(MAGIC))
    _, _, _, frame_num, _, num_obj, num_tlvs, _ = header

    points = []
    snrs = []
    off = len(MAGIC) + HEADER_LEN
    for _ in range(num_tlvs):
        if off + 8 > len(packet):
            break
        t, ln = struct.unpack_from("<II", packet, off)
        off += 8
        payload = packet[off:off + ln]
        off += ln
        if t == TLV_DETECTED_POINTS:
            for i in range(num_obj):
                if 16 * i + 16 > len(payload):
                    break
                x, y, z, v = struct.unpack_from("<ffff", payload, 16 * i)
                points.append((x, y, z, v))
        elif t == TLV_DETECTED_POINTS_SIDE_INFO:
            for i in range(num_obj):
                if 4 * i + 4 > len(payload):
                    break
                snr, _ = struct.unpack_from("<hh", payload, 4 * i)
                snrs.append(snr * 0.1)
    return frame_num, points, snrs


def setup_plot():
    fig = plt.figure(figsize=(12, 6))
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1, 1])
    ax3d = fig.add_subplot(gs[0, 0], projection="3d")
    ax2d = fig.add_subplot(gs[0, 1])

    # 3D
    ax3d.set_xlabel("X [m]"); ax3d.set_ylabel("Y range [m]"); ax3d.set_zlabel("Z [m]")
    ax3d.set_xlim(-4, 4); ax3d.set_ylim(0, 8); ax3d.set_zlim(-2, 2)
    ax3d.set_title("3D point cloud")

    # 2D top-down (bird's eye)
    ax2d.set_xlabel("X [m]"); ax2d.set_ylabel("Y range [m]")
    ax2d.set_xlim(-4, 4); ax2d.set_ylim(0, 8)
    ax2d.set_aspect("equal")
    ax2d.grid(True, alpha=0.3)
    ax2d.set_title("Top-down view")
    # radar pozice
    ax2d.plot(0, 0, "k^", markersize=15, label="radar")
    ax2d.legend(loc="upper right")

    sc3d = ax3d.scatter([], [], [], c=[], s=[], cmap="coolwarm", vmin=-2, vmax=2)
    sc2d = ax2d.scatter([], [], c=[], s=[], cmap="coolwarm", vmin=-2, vmax=2)
    cb = fig.colorbar(sc2d, ax=ax2d, label="velocity [m/s]")

    info_text = fig.text(0.5, 0.02, "", ha="center", fontsize=10)
    fig.suptitle("xWR6843AOPEVM mmWave point cloud (live)")
    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    return fig, ax3d, ax2d, sc3d, sc2d, info_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", default="/dev/ttyUSB0")
    ap.add_argument("--dat", default="/dev/ttyUSB1")
    ap.add_argument("--cfg", default="xwr68xx_AOP_profile.cfg")
    ap.add_argument("--no-send", action="store_true", help="preskoc CFG, radar uz bezi")
    args = ap.parse_args()

    cfg = Path(args.cfg)
    if not args.no_send:
        if not cfg.exists():
            print(f"CFG neexistuje: {cfg}", file=sys.stderr)
            sys.exit(1)
        send_config(args.cli, cfg)
        time.sleep(0.3)

    print(f"[DAT] otviram {args.dat} @ 921600", flush=True)
    ser = serial.Serial(args.dat, 921600, timeout=0.05)
    ser.reset_input_buffer()

    plt.ion()
    fig, ax3d, ax2d, sc3d, sc2d, info_text = setup_plot()
    plt.show(block=False)

    buf = bytearray()
    frames = 0
    last_print = time.time()
    fps_count = 0

    print("[VIS] live plot... zavri okno nebo Ctrl+C pro konec", flush=True)
    try:
        while plt.fignum_exists(fig.number):
            chunk = ser.read(8192)
            if chunk:
                buf.extend(chunk)

            # zpracuj framy
            while True:
                idx = buf.find(MAGIC)
                if idx < 0:
                    if len(buf) > 131072:
                        buf = buf[-2048:]
                    break
                if idx > 0:
                    del buf[:idx]
                if len(buf) < len(MAGIC) + HEADER_LEN:
                    break
                header = struct.unpack_from(HEADER_FMT, buf, len(MAGIC))
                total_len = header[1]
                if total_len < len(MAGIC) + HEADER_LEN or total_len > 65536:
                    del buf[:len(MAGIC)]
                    continue
                if len(buf) < total_len:
                    break
                packet = bytes(buf[:total_len])
                del buf[:total_len]

                frame_num, points, snrs = parse_frame(packet)
                frames += 1
                fps_count += 1

                if points:
                    arr = np.array(points)
                    xs, ys, zs, vs = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3]
                    sizes = np.array([max(20, min(200, s * 5)) for s in snrs]) if snrs else np.full(len(points), 40)
                    sc3d._offsets3d = (xs, ys, zs)
                    sc3d.set_array(vs)
                    sc3d.set_sizes(sizes)
                    sc2d.set_offsets(np.column_stack([xs, ys]))
                    sc2d.set_array(vs)
                    sc2d.set_sizes(sizes)
                else:
                    sc3d._offsets3d = ([], [], [])
                    sc2d.set_offsets(np.empty((0, 2)))

                now = time.time()
                if now - last_print > 0.5:
                    fps = fps_count / (now - last_print)
                    fps_count = 0
                    last_print = now
                    info_text.set_text(f"frame #{frame_num}  |  points: {len(points)}  |  {fps:.1f} fps")

            plt.pause(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        ser.close()
        print(f"\n[VIS] konec, prijato {frames} framu", flush=True)


if __name__ == "__main__":
    main()
