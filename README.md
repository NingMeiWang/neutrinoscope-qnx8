# NeutrinoScope — QNX 8.0 Microkernel IPC Telemetry, MCP Server & Interactive Codelab

> **Built for QNX Global Hackathon 2026** (`$50,000 USD` prize pool · 16 cash awards · BlackBerry QNX Canada)  
> **Primary Track**: `Developer Tooling & Host Tools` (`$4,000` / `$2,000`)  
> **Bonus Tracks Targeted**: `Best Codelab or Tutorial` (`$3,500`) + `Best Use of QNX-Specific Technologies` (`$3,500`)

---

## What NeutrinoScope Does

Debugging real-time microkernel systems on **QNX Neutrino 8.0** fails silently when synchronous `MsgSend()` / `MsgReply()` chains form circular deadlocks, when a missing `PTHREAD_PRIO_INHERIT` causes unbounded priority inversion, or when ISR `MsgSendPulse()` bursts overflow receiver queues.

**NeutrinoScope** bridges the QNX 8.0 microkernel directly to modern AI coding agents and engineers via four tightly integrated components:

1. **Native QNX 8.0 C11 Telemetry Daemon (`qnx_agent/neutrinoscope_agent.c`)**:
   - Uses genuine QNX Neutrino 8.0 headers (`<sys/neutrino.h>`, `<sys/procfs.h>`, `<sys/debug.h>`) to inspect `/proc/<pid>/as` via `devctl(DCMD_PROC_INFO)` and `devctl(DCMD_PROC_TIDSTATUS)`.
   - Extracts exact `STATE_SEND`, `STATE_REPLY`, `STATE_RECEIVE`, `STATE_MUTEX`, `blocked.connect.pid`, `blocked.connect.chid`, `priority`, and `real_priority`, streaming lightweight JSON over TCP `9840` (works in QEMU x86_64 or Raspberry Pi 5 aarch64le).
2. **Model Context Protocol (MCP) JSON-RPC 2.0 Server (`mcp_server/neutrinoscope_mcp.py`)**:
   - Exposes 6 typed tools (`qnx_list_processes`, `qnx_inspect_ipc_graph`, `qnx_detect_deadlocks`, `qnx_diagnose_priority_inversion`, `qnx_inject_scenario`, `qnx_generate_fix_patch`) over `stdio` and HTTP `/api/mcp/rpc`.
   - Runs exact DFS cycle detection on IPC wait graphs and detects mid-priority `SCHED_FIFO` preemptors starving high-priority tasks.
3. **Editorial Graphite Darkroom Instrument Dashboard (`dashboard/index.html`)**:
   - Live SVG QNX IPC topology graph highlighting deadlock cycles, full kernel thread state table, interactive MCP JSON-RPC tool console, and C11 remediation patch generator.
4. **Standalone 6-Chapter Interactive Codelab (`codelab/index.html`)**:
   - Step-by-step hands-on tutorial (with interactive knowledge checks) taking any developer from booting QNX 8.0 in QEMU to inspecting `/proc/<pid>/as` in C and connecting an MCP debugger.

---

## Quickstart (5 Seconds Local Demo + QEMU Cross-Compile)

### 1. Run Unit Tests & Launch Dashboard + Codelab Locally
```bash
pytest tests/test_neutrinoscope.py
python mcp_server/neutrinoscope_mcp.py --http --port 3382
```
- Live Dashboard: `http://127.0.0.1:3382/`
- Interactive Codelab: `http://127.0.0.1:3382/codelab/`

### 2. Cross-Compile & Run on QNX SDP 8.0 (QEMU x86_64 or RPi5 aarch64)
```bash
source ~/qnx800/qnxsdp-env.sh
make -C qnx_agent -f Makefile.qnx ARCH=x86_64
./scripts/run_qemu_qnx8.sh
# Inside QNX guest: /tmp/neutrinoscope_agent_x86_64 9840 &
# On host: python mcp_server/neutrinoscope_mcp.py --http --port 3382 --qnx-host 127.0.0.1 --qnx-port 9840
```

### 3. Connect as an MCP Server (Claude Desktop / Cursor / Antigravity)
```json
{
  "mcpServers": {
    "neutrinoscope-qnx8": {
      "command": "python",
      "args": ["mcp_server/neutrinoscope_mcp.py", "--mcp"]
    }
  }
}
```
