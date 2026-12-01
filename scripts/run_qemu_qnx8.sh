#!/usr/bin/env bash
# Launch QNX 8.0 x86_64 Quick Start Image in QEMU with port forwarding for NeutrinoScope telemetry (TCP 9840) and SSH (2222)
set -euo pipefail

QNX_IMG="${QNX_IMG:-./qnx800-qemu-x86_64.img}"

if [ ! -f "$QNX_IMG" ]; then
  echo "[INFO] QNX 8.0 QEMU image not found at: $QNX_IMG"
  echo "Download the free non-commercial QNX Everywhere SDP 8.0 Quick Start Image from https://www.qnx.com/getqnx"
  echo "Then re-run: QNX_IMG=/path/to/qnx800.img ./scripts/run_qemu_qnx8.sh"
  exit 1
fi

echo "[NeutrinoScope] Booting QNX Neutrino 8.0 x86_64 in QEMU..."
echo "  SSH forward:       localhost:2222 -> guest:22"
echo "  Telemetry forward: localhost:9840 -> guest:9840"

exec qemu-system-x86_64 \
  -smp 2 \
  -m 2048 \
  -drive "file=${QNX_IMG},format=raw,if=ide" \
  -netdev "user,id=net0,hostfwd=tcp::2222-:22,hostfwd=tcp::9840-:9840" \
  -device e1000,netdev=net0 \
  -nographic
