#!/usr/bin/env python3
"""
Live visualizer pro TI 3D People Tracking demo na AWR6843AOPEVM.

Co dela:
  1. Posle CFG (default 6843AOP_Tracking.cfg) na CLI port (/dev/ttyUSB0)
  2. Cte data port (/dev/ttyUSB1, 921600 baud)
  3. Parsuje TLV stream:
       Type 1   - Detected points (bg point cloud, sede tecky)
       Type 1010 - Target list (osoby s ID, X/Y/Z/velocity)
       Type 1012 - Target height (max/min Z)
  4. Maluje:
       - 2D top-down mapu (X-Y) s detected points + tracked osobami (kruhy + ID + trasa)
       - 3D scatter

Spusti:
  python3 tracker_visualizer.py
  python3 tracker_visualizer.py --cfg cfg/6843AOP_FineMotion.cfg
"""

import argparse
import struct
import sys
import time
from collections import deque, defaultdict
from pathlib import Path

import matplotlib
# Pokus o TkAgg (cisty), pri selhani fallback na default
for _bk in ("TkAgg", "Qt5Agg", "QtAgg", "WxAgg"):
    try:
        matplotlib.use(_bk, force=True)
        import matplotlib.pyplot as _test_plt
        break
    except Exception:
        continue

import matplotlib.pyplot as plt
import numpy as np
import serial
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Circle, FancyBboxPatch

print(f"[VIS] matplotlib backend: {matplotlib.get_backend()}", flush=True)

MAGIC = b"\x02\x01\x04\x03\x06\x05\x08\x07"
HEADER_FMT = "<IIIIIIII"
HEADER_LEN = struct.calcsize(HEADER_FMT)

# TLV types - z TI Industrial Toolbox People Tracking demo
TLV_DETECTED_POINTS = 1
TLV_SIDE_INFO = 7
TLV_TARGET_LIST = 1010
TLV_TARGET_INDEX = 1011
TLV_TARGET_HEIGHT = 1012
TLV_PRESENCE = 1021

# Target list struct: targetID(u32) + 9 floats (pos+vel+acc) + 16 floats EC + G + confidence = 28 floats + uint32
# = 4 + 9*4 + 16*4 + 4 + 4 = 112 bytes per target
TARGET_SIZE = 112
TARGET_FMT = "<I9f16ff f"  # uint32 + 9 floats + 16 floats + G + confidence

# Trail pamet pro kazdy track ID
TRAIL_LEN = 30
trails: dict[int, deque] = defaultdict(lambda: deque(maxlen=TRAIL_LEN))

# ID barvy
def color_for_id(tid: int):
    cmap = plt.get_cmap("tab20")
    return cmap(tid % 20)


def send_config(cli_port: str, cfg_path: Path) -> None:
    print(f"[CFG] {cfg_path} -> {cli_port}", flush=True)
    cli = serial.Serial(cli_port, 115200, timeout=0.5)
    cli.reset_input_buffer()
    lines = cfg_path.read_text().splitlines()
    err_count = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith(("%", "#")):
            continue
        cli.write((line + "\n").encode())
        time.sleep(0.05)
        resp = cli.read(2048).decode("utf-8", errors="replace")
        if "Done" in resp:
            print(f"  OK  {line[:70]}", flush=True)
        elif "Error" in resp or "error" in resp.lower():
            err_count += 1
            print(f"  ERR {line[:70]}", flush=True)
            print(f"      → {resp.strip()[:200]}", flush=True)
        else:
            print(f"  ..  {line[:70]}", flush=True)
    cli.close()
    if err_count:
        print(f"[CFG] {err_count} chyb behem konfigurace - chip mozna pouziva jiny set prikazu", flush=True)
    else:
        print("[CFG] OK, sensor bezi", flush=True)


def parse_target_list(payload: bytes) -> list[dict]:
    targets = []
    n = len(payload) // TARGET_SIZE
    for i in range(n):
        off = i * TARGET_SIZE
        try:
            unpacked = struct.unpack_from("<I9f16ff f", payload, off)
        except struct.error:
            break
        tid = unpacked[0]
        x, y, z, vx, vy, vz, ax, ay, az = unpacked[1:10]
        # EC matrix unpacked[10:26], G = unpacked[26], conf = unpacked[27]
        conf = unpacked[27]
        targets.append({
            "id": tid, "x": x, "y": y, "z": z,
            "vx": vx, "vy": vy, "vz": vz,
            "conf": conf,
        })
    return targets


def parse_detected_points(payload: bytes) -> np.ndarray:
    # x, y, z, doppler - 4 floats per point = 16B
    n = len(payload) // 16
    if n == 0:
        return np.zeros((0, 4))
    arr = np.frombuffer(payload[:n * 16], dtype=np.float32).reshape(n, 4)
    return arr


def parse_target_height(payload: bytes) -> dict[int, tuple[float, float]]:
    # uint32 tid, float maxZ, float minZ = 12 bytes
    h = {}
    n = len(payload) // 12
    for i in range(n):
        off = i * 12
        tid, maxz, minz = struct.unpack_from("<Iff", payload, off)
        h[tid] = (minz, maxz)
    return h


def parse_frame(packet: bytes):
    header = struct.unpack_from(HEADER_FMT, packet, len(MAGIC))
    frame_num = header[3]
    num_obj = header[5]
    num_tlvs = header[6]

    targets, points, heights = [], np.zeros((0, 4)), {}
    off = len(MAGIC) + HEADER_LEN
    for _ in range(num_tlvs):
        if off + 8 > len(packet):
            break
        ttype, tlen = struct.unpack_from("<II", packet, off)
        off += 8
        pl = packet[off:off + tlen]
        off += tlen
        if ttype == TLV_TARGET_LIST:
            targets = parse_target_list(pl)
        elif ttype == TLV_DETECTED_POINTS:
            points = parse_detected_points(pl)
        elif ttype == TLV_TARGET_HEIGHT:
            heights = parse_target_height(pl)
    return frame_num, num_obj, targets, points, heights


def setup_plot():
    fig = plt.figure(figsize=(14, 7))
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1, 1.2])
    ax2d = fig.add_subplot(gs[0, 0])
    ax3d = fig.add_subplot(gs[0, 1], projection="3d")

    # 2D top-down (X-Y), bird's eye
    ax2d.set_xlabel("X [m] (-vlevo / +vpravo)"); ax2d.set_ylabel("Y [m] (range vpred)")
    ax2d.set_xlim(-2.5, 2.5); ax2d.set_ylim(-0.5, 7)
    ax2d.set_aspect("equal")
    ax2d.grid(True, alpha=0.3, which="both")
    ax2d.minorticks_on()
    ax2d.set_title("Top-down view (osoby s ID, sed = bg point cloud)")
    ax2d.plot(0, 0, "k^", markersize=15, label="radar")

    # 3D
    ax3d.set_xlabel("X [m]"); ax3d.set_ylabel("Y [m]"); ax3d.set_zlabel("Z [m] (vyska)")
    ax3d.set_xlim(-2.5, 2.5); ax3d.set_ylim(0, 7); ax3d.set_zlim(0, 2.5)
    ax3d.set_title("3D point cloud + tracker (sloupce = osoby)")

    info = fig.text(0.5, 0.02, "", ha="center", fontsize=10, family="monospace")
    fig.suptitle("AWR6843AOPEVM - 3D People Tracking (live)")
    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    return fig, ax2d, ax3d, info


BOUNDARY_X = (-1.8, 1.8)
BOUNDARY_Y = (0.2, 6.5)
BOUNDARY_Z = (0.0, 2.0)


def draw(ax2d, ax3d, points, targets, heights):
    ax2d.clear()
    ax2d.set_xlabel("X [m] (-vlevo / +vpravo)"); ax2d.set_ylabel("Y [m] (range vpred)")
    ax2d.set_xlim(-2.5, 2.5); ax2d.set_ylim(-0.5, 7)
    ax2d.set_aspect("equal")
    ax2d.grid(True, alpha=0.3)

    # Boundary box (kde tracker sleduje)
    from matplotlib.patches import Rectangle
    bx0, bx1 = BOUNDARY_X
    by0, by1 = BOUNDARY_Y
    ax2d.add_patch(Rectangle((bx0, by0), bx1-bx0, by1-by0,
                             fill=False, edgecolor="green", lw=1.5, linestyle="--",
                             alpha=0.6, label="tracking zone"))
    ax2d.text(bx1, by1, " tracking zone", color="green", fontsize=8, va="top")

    # Radar pozice + FOV
    ax2d.plot(0, 0, "k^", markersize=15)
    ax2d.text(0, -0.2, "radar", ha="center", fontsize=8)
    # FOV ±50° kuzel
    import numpy as _np
    for ang_deg in (-50, 50):
        ang = _np.deg2rad(ang_deg)
        ax2d.plot([0, 7*_np.sin(ang)], [0, 7*_np.cos(ang)], "k:", alpha=0.3, lw=1)

    ax3d.clear()
    ax3d.set_xlabel("X [m]"); ax3d.set_ylabel("Y [m]"); ax3d.set_zlabel("Z [m]")
    ax3d.set_xlim(-2.5, 2.5); ax3d.set_ylim(0, 7); ax3d.set_zlim(0, 2.5)

    # Pozadi - point cloud (sedy)
    if len(points):
        ax2d.scatter(points[:, 0], points[:, 1], s=4, c="lightgray", alpha=0.5)
        ax3d.scatter(points[:, 0], points[:, 1], points[:, 2], s=4, c="lightgray", alpha=0.4)

    # Targets - barevne kruhy s ID
    for t in targets:
        col = color_for_id(t["id"])
        tx, ty, tz = t["x"], t["y"], t["z"]

        # 2D kruh + ID label
        ax2d.add_patch(Circle((tx, ty), 0.35, color=col, alpha=0.4, ec=col, lw=2))
        v = np.sqrt(t["vx"]**2 + t["vy"]**2)
        label = f"#{t['id']}\n{v:.1f}m/s"
        ax2d.annotate(label, (tx, ty), ha="center", va="center", fontsize=9, fontweight="bold")

        # Sipka pohybu
        if abs(t["vx"]) > 0.05 or abs(t["vy"]) > 0.05:
            ax2d.arrow(tx, ty, t["vx"]*0.5, t["vy"]*0.5,
                       head_width=0.15, head_length=0.15, fc=col, ec=col, alpha=0.7)

        # Trasa
        trails[t["id"]].append((tx, ty, tz))
        if len(trails[t["id"]]) > 1:
            tr = np.array(trails[t["id"]])
            ax2d.plot(tr[:, 0], tr[:, 1], "-", color=col, alpha=0.4, lw=1.5)

        # 3D - sloupec od minZ do maxZ
        minz, maxz = heights.get(t["id"], (-0.2, 1.8))
        height = maxz - minz
        ax3d.bar3d(tx-0.2, ty-0.2, minz, 0.4, 0.4, height, color=col, alpha=0.4, edgecolor=col)
        ax3d.text(tx, ty, maxz+0.1, f"#{t['id']}", color=col, fontweight="bold")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", default="/dev/ttyUSB0")
    ap.add_argument("--dat", default="/dev/ttyUSB1")
    ap.add_argument("--cfg", default="cfg/6843AOP_Tracking.cfg",
                    help="Vyber: cfg/6843AOP_Tracking.cfg, _FineMotion, _StaticTracking, _Standard, AOP_3d_Tracking.cfg")
    ap.add_argument("--no-send", action="store_true", help="preskoc CFG, radar uz bezi")
    args = ap.parse_args()

    cfg = Path(args.cfg)
    if not args.no_send:
        if not cfg.exists():
            print(f"CFG neexistuje: {cfg}", file=sys.stderr)
            print(f"Dostupne CFG: {list(Path('cfg').glob('*.cfg'))}", file=sys.stderr)
            sys.exit(1)
        send_config(args.cli, cfg)
        time.sleep(0.3)

    print(f"[DAT] otviram {args.dat} @ 921600", flush=True)
    ser = serial.Serial(args.dat, 921600, timeout=0.05)
    ser.reset_input_buffer()

    plt.ion()
    fig, ax2d, ax3d, info_text = setup_plot()
    plt.show(block=False)

    buf = bytearray()
    frames = 0
    fps_t = time.time()
    fps_n = 0

    try:
        while plt.fignum_exists(fig.number):
            chunk = ser.read(16384)
            if chunk:
                buf.extend(chunk)
            while True:
                idx = buf.find(MAGIC)
                if idx < 0:
                    if len(buf) > 262144:
                        buf = buf[-4096:]
                    break
                if idx > 0:
                    del buf[:idx]
                if len(buf) < len(MAGIC) + HEADER_LEN:
                    break
                tl = struct.unpack_from(HEADER_FMT, buf, len(MAGIC))[1]
                if tl < len(MAGIC) + HEADER_LEN or tl > 131072:
                    del buf[:len(MAGIC)]
                    continue
                if len(buf) < tl:
                    break
                packet = bytes(buf[:tl])
                del buf[:tl]
                frames += 1
                fps_n += 1

                fnum, npoints, targets, points, heights = parse_frame(packet)
                draw(ax2d, ax3d, points, targets, heights)

                now = time.time()
                if now - fps_t > 0.5:
                    fps = fps_n / (now - fps_t)
                    fps_n = 0; fps_t = now
                    tids = ",".join(f"#{t['id']}" for t in targets) if targets else "—"
                    info_text.set_text(
                        f"frame={fnum:>5}  points={len(points):>3}  "
                        f"targets={len(targets)} [{tids}]  {fps:.1f} fps"
                    )

            plt.pause(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        ser.close()
        print(f"\n[VIS] konec, {frames} framu prijato", flush=True)


if __name__ == "__main__":
    main()
