#!/usr/bin/env python3
"""Flash OpenWrt rootfs to Cudy WR300 over U-Boot TFTP using the UART console.

The PC must run a TFTP server rooted at the directory containing the image
(by default serve from the current directory or pass --tftp-root), and the
router must be reachable by U-Boot at 192.168.10.1 (U-Boot default).
The UART console is /dev/ttyUSB0 at 115200 8N1.

What it does:
  * waits for "Hit any key to stop autoboot", stops autoboot;
  * at the U-Boot prompt runs: sf probe, tftpboot, sf erase rootfs,
    sf write rootfs, sf erase rootfs_data, boot.

Example:
  python3 scripts/flash_rootfs_uart.py \
      --image images/ow_rootfs_custom.squashfs --size 0x36e000
"""
import argparse
import sys
import time

import serial


def read_until(ser, needles, timeout):
    raw = bytearray()
    end = time.time() + timeout
    while time.time() < end:
        if ser.in_waiting:
            data = ser.read(8192)
            raw += data
            tail = bytes(raw[-512:])
            for n in needles:
                if n in tail:
                    return bytes(raw), n
        else:
            time.sleep(0.01)
    return bytes(raw), None


def run_cmd(ser, cmd, timeout=60):
    ser.reset_input_buffer()
    ser.write((cmd + "\r").encode())
    raw, found = read_until(ser, [b"=> "], timeout)
    text = raw.decode("utf-8", "replace")
    print(text, end="")
    if not found:
        raise RuntimeError(f"timeout waiting for U-Boot prompt after: {cmd}")
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--image", default="ow_rootfs_custom.squashfs",
                    help="TFTP filename of the squashfs image")
    ap.add_argument("--size", default="0x36e000",
                    help="image size in hex (length for sf write)")
    ap.add_argument("--rootfs-offset", default="0x3f0000")
    ap.add_argument("--rootfs-erase", default="0x380000")
    ap.add_argument("--overlay-offset", default="0x770000")
    ap.add_argument("--overlay-erase", default="0x80000")
    ap.add_argument("--serverip", default="192.168.10.2")
    ap.add_argument("--autostop", action="store_true",
                    help="stop autoboot automatically (power-cycle the router now)")
    args = ap.parse_args()

    ser = serial.Serial(args.port, args.baud, timeout=0.05)
    try:
        if args.autostop:
            print("Waiting for U-Boot autoboot prompt (power-cycle the router)...")
            raw, found = read_until(ser, [b"Hit any key to stop autoboot"], 60)
            if not found:
                print(raw.decode("utf-8", "replace")[-2000:])
                sys.exit("autoboot prompt not found")
            for _ in range(5):
                ser.write(b" ")
                time.sleep(0.05)
            raw, found = read_until(ser, [b"=> "], 15)
            if not found:
                sys.exit("U-Boot prompt not reached")
        else:
            ser.write(b"\r")
            time.sleep(0.3)
            ser.read(4096)
            print("Assuming U-Boot is at the => prompt.")

        cmds = [
            "sf probe",
            f"setenv serverip {args.serverip}",
            f"tftpboot 0x82000000 {args.image}",
            f"sf erase {args.rootfs_offset} {args.rootfs_erase}",
            f"sf write 0x82000000 {args.rootfs_offset} {args.size}",
            f"sf erase {args.overlay_offset} {args.overlay_erase}",
            "boot",
        ]
        for cmd in cmds:
            print(f"\n### {cmd}")
            run_cmd(ser, cmd, timeout=90 if cmd.startswith("tftpboot") else 45)
            if cmd == "boot":
                break
        print("\nRootfs flashed, router is booting.")
    finally:
        ser.close()


if __name__ == "__main__":
    main()
