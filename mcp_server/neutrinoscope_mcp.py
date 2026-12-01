#!/usr/bin/env python3
"""
NeutrinoScope — QNX Neutrino 8.0 Microkernel IPC Diagnostics Engine,
Model Context Protocol (MCP) JSON-RPC 2.0 Server, and Live Editorial Dashboard Host.

Modes:
  1. MCP stdio mode (for Claude Desktop / Cursor / Antigravity):
       python neutrinoscope_mcp.py --mcp
  2. Live Dashboard & REST API mode (for browser inspection & QEMU bridge):
       python neutrinoscope_mcp.py --http --port 3382 [--qnx-host 127.0.0.1 --qnx-port 9840]
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import sys
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = ROOT_DIR / "dashboard"
CODELAB_DIR = ROOT_DIR / "codelab"


# ---------------------------------------------------------------------------
# Authentic QNX Neutrino 8.0 Real-Time Fault Scenarios (Automotive / Robotics)
# ---------------------------------------------------------------------------

SCENARIOS: dict[str, dict[str, Any]] = {
    "ipc_deadlock": {
        "id": "ipc_deadlock",
        "label": "ADAS Circular MsgSend Deadlock",
        "target": "qnx-neutrino-8.0 (QEMU x86_64 · procnto-smp-instr)",
        "summary": "3-node synchronous MsgSend/STATE_REPLY deadlock cycle between sensor_fusion, path_planner, and safety_watchdog.",
        "pulse_queue_depth": 14,
        "threads": [
            {"pid": 1, "tid": 1, "process": "procnto-smp-instr", "state": "READY", "priority": 255, "real_priority": 255, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 412.8},
            {"pid": 4102, "tid": 1, "process": "lidar_driver", "state": "RECEIVE", "priority": 42, "real_priority": 42, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": 1, "cpu_ms": 88.4},
            {"pid": 4208, "tid": 1, "process": "sensor_fusion", "state": "REPLY", "priority": 55, "real_priority": 55, "policy": "SCHED_FIFO", "blocked_pid": 4315, "blocked_chid": 2, "cpu_ms": 195.2},
            {"pid": 4208, "tid": 2, "process": "sensor_fusion", "state": "RECEIVE", "priority": 55, "real_priority": 55, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": 1, "cpu_ms": 63.1},
            {"pid": 4315, "tid": 1, "process": "path_planner", "state": "REPLY", "priority": 55, "real_priority": 55, "policy": "SCHED_FIFO", "blocked_pid": 4420, "blocked_chid": 3, "cpu_ms": 224.6},
            {"pid": 4420, "tid": 1, "process": "safety_watchdog", "state": "SEND", "priority": 60, "real_priority": 60, "policy": "SCHED_FIFO", "blocked_pid": 4208, "blocked_chid": 1, "cpu_ms": 51.0},
            {"pid": 4510, "tid": 1, "process": "canbus_gateway", "state": "REPLY", "priority": 48, "real_priority": 48, "policy": "SCHED_FIFO", "blocked_pid": 4315, "blocked_chid": 2, "cpu_ms": 34.7},
            {"pid": 4622, "tid": 1, "process": "telemetry_logger", "state": "NANOSLEEP", "priority": 10, "real_priority": 10, "policy": "SCHED_RR", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 12.9},
        ],
    },
    "priority_inversion": {
        "id": "priority_inversion",
        "label": "Real-Time Priority Inversion (Missing PTHREAD_PRIO_INHERIT)",
        "target": "qnx-neutrino-8.0 (QEMU x86_64 · procnto-smp-instr)",
        "summary": "High-priority brake_actuator (prio 62) blocked on low-priority calib_store (prio 12) without priority inheritance while map_indexer (prio 35) hogs CPU.",
        "pulse_queue_depth": 9,
        "threads": [
            {"pid": 1, "tid": 1, "process": "procnto-smp-instr", "state": "READY", "priority": 255, "real_priority": 255, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 389.1},
            {"pid": 5100, "tid": 1, "process": "brake_actuator", "state": "MUTEX", "priority": 62, "real_priority": 62, "policy": "SCHED_FIFO", "blocked_pid": 5300, "blocked_chid": 4, "cpu_ms": 44.0},
            {"pid": 5200, "tid": 1, "process": "map_indexer", "state": "RUNNING", "priority": 35, "real_priority": 35, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 982.4},
            {"pid": 5200, "tid": 2, "process": "map_indexer", "state": "READY", "priority": 35, "real_priority": 35, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 612.7},
            {"pid": 5300, "tid": 1, "process": "calib_store", "state": "READY", "priority": 12, "real_priority": 12, "policy": "SCHED_RR", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 9.3},
            {"pid": 5400, "tid": 1, "process": "imu_sampler", "state": "RECEIVE", "priority": 50, "real_priority": 50, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": 1, "cpu_ms": 115.2},
        ],
    },
    "pulse_storm": {
        "id": "pulse_storm",
        "label": "ISR Pulse Queue Backpressure Storm",
        "target": "qnx-neutrino-8.0 (QEMU x86_64 · procnto-smp-instr)",
        "summary": "High-frequency camera ISR firing MsgSendPulse faster than vision_pipeline drains chid=2 (queue depth 412 > 128 threshold), risking ENOMEM pulse drops.",
        "pulse_queue_depth": 412,
        "threads": [
            {"pid": 1, "tid": 1, "process": "procnto-smp-instr", "state": "READY", "priority": 255, "real_priority": 255, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 502.3},
            {"pid": 6100, "tid": 1, "process": "cam_isr_bridge", "state": "RUNNING", "priority": 58, "real_priority": 58, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 470.5},
            {"pid": 6200, "tid": 1, "process": "vision_pipeline", "state": "READY", "priority": 24, "real_priority": 24, "policy": "SCHED_RR", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 841.9},
            {"pid": 6300, "tid": 1, "process": "hud_renderer", "state": "REPLY", "priority": 30, "real_priority": 30, "policy": "SCHED_FIFO", "blocked_pid": 6200, "blocked_chid": 2, "cpu_ms": 74.1},
        ],
    },
    "healthy_adas": {
        "id": "healthy_adas",
        "label": "Healthy Deterministic ADAS Microkernel",
        "target": "qnx-neutrino-8.0 (QEMU x86_64 · procnto-smp-instr)",
        "summary": "All QNX resource managers follow strict DAG message hierarchy with priority inheritance enabled and bounded pulse latency.",
        "pulse_queue_depth": 3,
        "threads": [
            {"pid": 1, "tid": 1, "process": "procnto-smp-instr", "state": "READY", "priority": 255, "real_priority": 255, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 210.4},
            {"pid": 7100, "tid": 1, "process": "lidar_driver", "state": "RECEIVE", "priority": 58, "real_priority": 58, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": 1, "cpu_ms": 94.2},
            {"pid": 7200, "tid": 1, "process": "sensor_fusion", "state": "RECEIVE", "priority": 52, "real_priority": 52, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": 2, "cpu_ms": 141.0},
            {"pid": 7300, "tid": 1, "process": "path_planner", "state": "REPLY", "priority": 46, "real_priority": 46, "policy": "SCHED_FIFO", "blocked_pid": 7200, "blocked_chid": 2, "cpu_ms": 82.6},
            {"pid": 7400, "tid": 1, "process": "safety_watchdog", "state": "NANOSLEEP", "priority": 63, "real_priority": 63, "policy": "SCHED_FIFO", "blocked_pid": -1, "blocked_chid": -1, "cpu_ms": 18.5},
        ],
    },
}


class TelemetryEngine:
    def __init__(self, qnx_host: str | None = None, qnx_port: int = 9840):
        self.qnx_host = qnx_host
        self.qnx_port = qnx_port
        self.active_scenario = "ipc_deadlock"

    def fetch_snapshot(self) -> dict[str, Any]:
        # Try live QNX QEMU socket if configured
        if self.qnx_host:
            try:
                with socket.create_connection((self.qnx_host, self.qnx_port), timeout=1.5) as sock:
                    chunks = []
                    while True:
                        buf = sock.recv(8192)
                        if not buf:
                            break
                        chunks.append(buf)
                    raw = b"".join(chunks).decode("utf-8", errors="ignore").strip()
                    if raw:
                        data = json.loads(raw.splitlines()[0])
                        data["source"] = f"live-qnx://{self.qnx_host}:{self.qnx_port}"
                        data.setdefault("pulse_queue_depth", 0)
                        return data
            except OSError:
                pass

        snap = json.loads(json.dumps(SCENARIOS[self.active_scenario]))
        snap["timestamp"] = int(time.time())
        snap["source"] = "qnx8-qemu-simulator"
        return snap

    def set_scenario(self, scenario_id: str) -> dict[str, Any]:
        if scenario_id not in SCENARIOS:
            raise ValueError(f"Unknown scenario '{scenario_id}'. Valid: {list(SCENARIOS.keys())}")
        self.active_scenario = scenario_id
        return self.fetch_snapshot()

    def build_ipc_graph(self, snap: dict[str, Any]) -> dict[str, Any]:
        proc_by_pid: dict[int, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        for t in snap["threads"]:
            pid = int(t["pid"])
            if pid not in proc_by_pid:
                proc_by_pid[pid] = {
                    "pid": pid,
                    "process": t["process"],
                    "max_priority": int(t["priority"]),
                    "states": [t["state"]],
                    "threads": 1,
                }
            else:
                proc_by_pid[pid]["max_priority"] = max(proc_by_pid[pid]["max_priority"], int(t["priority"]))
                proc_by_pid[pid]["states"].append(t["state"])
                proc_by_pid[pid]["threads"] += 1

            bpid = int(t.get("blocked_pid", -1))
            if bpid > 0 and t["state"] in ("SEND", "REPLY", "MUTEX"):
                edges.append(
                    {
                        "from_pid": pid,
                        "from_tid": int(t["tid"]),
                        "from_process": t["process"],
                        "to_pid": bpid,
                        "to_chid": int(t.get("blocked_chid", -1)),
                        "state": t["state"],
                        "waiter_priority": int(t["priority"]),
                    }
                )

        for e in edges:
            e["to_process"] = proc_by_pid.get(e["to_pid"], {}).get("process", f"pid:{e['to_pid']}")

        return {"nodes": list(proc_by_pid.values()), "edges": edges}

    def detect_deadlocks(self, snap: dict[str, Any]) -> dict[str, Any]:
        graph = self.build_ipc_graph(snap)
        adj: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for e in graph["edges"]:
            adj[e["from_pid"]].append(e)

        visited: set[int] = set()
        in_stack: set[int] = set()
        stack_nodes: list[int] = []
        cycles: list[list[dict[str, Any]]] = []
        seen_sigs: set[tuple[int, ...]] = set()

        def dfs(u: int, path_edges: list[dict[str, Any]]):
            visited.add(u)
            in_stack.add(u)
            stack_nodes.append(u)
            for edge in adj.get(u, []):
                v = edge["to_pid"]
                if v in in_stack:
                    idx = stack_nodes.index(v)
                    cycle_pids = stack_nodes[idx:]
                    min_i = cycle_pids.index(min(cycle_pids))
                    norm = tuple(cycle_pids[min_i:] + cycle_pids[:min_i])
                    if norm not in seen_sigs:
                        seen_sigs.add(norm)
                        # Slice matching edges
                        cycle_edges = path_edges[idx:] + [edge]
                        cycles.append(cycle_edges)
                elif v not in visited:
                    dfs(v, path_edges + [edge])
            stack_nodes.pop()
            in_stack.remove(u)

        for node in graph["nodes"]:
            pid = node["pid"]
            if pid not in visited:
                dfs(pid, [])

        return {
            "deadlock_detected": len(cycles) > 0,
            "cycle_count": len(cycles),
            "cycles": cycles,
            "severity": "CRITICAL" if cycles else "OK",
        }

    def diagnose_priority_inversion(self, snap: dict[str, Any]) -> dict[str, Any]:
        threads = snap["threads"]
        by_pid: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for t in threads:
            by_pid[int(t["pid"])].append(t)

        findings: list[dict[str, Any]] = []
        running_or_ready = [t for t in threads if t["state"] in ("RUNNING", "READY") and t["pid"] != 1]

        for t in threads:
            bpid = int(t.get("blocked_pid", -1))
            if bpid <= 0 or t["state"] not in ("SEND", "REPLY", "MUTEX"):
                continue
            holders = by_pid.get(bpid, [])
            if not holders:
                continue
            holder = max(holders, key=lambda h: int(h["priority"]))
            waiter_prio = int(t["priority"])
            holder_eff_prio = int(holder["priority"])
            if waiter_prio > holder_eff_prio:
                interferers = [
                    r
                    for r in running_or_ready
                    if r["pid"] not in (t["pid"], bpid)
                    and holder_eff_prio < int(r["priority"]) < waiter_prio
                ]
                findings.append(
                    {
                        "waiter": f"{t['process']} (pid {t['pid']}, prio {waiter_prio})",
                        "holder": f"{holder['process']} (pid {bpid}, eff_prio {holder_eff_prio})",
                        "wait_state": t["state"],
                        "priority_gap": waiter_prio - holder_eff_prio,
                        "mid_priority_preemptors": [
                            f"{r['process']} (pid {r['pid']}, prio {r['priority']}, state {r['state']})"
                            for r in interferers
                        ],
                        "bounded": len(interferers) == 0,
                        "severity": "CRITICAL" if interferers else "WARNING",
                    }
                )

        pulse_depth = int(snap.get("pulse_queue_depth", 0))
        pulse_alert = pulse_depth > 128

        return {
            "inversion_detected": len(findings) > 0,
            "findings": findings,
            "pulse_queue_depth": pulse_depth,
            "pulse_storm_detected": pulse_alert,
            "severity": "CRITICAL" if any(f["severity"] == "CRITICAL" for f in findings) or pulse_alert else ("WARNING" if findings else "OK"),
        }

    def generate_fix_patch(self, snap: dict[str, Any]) -> dict[str, Any]:
        dl = self.detect_deadlocks(snap)
        pi = self.diagnose_priority_inversion(snap)

        if dl["deadlock_detected"]:
            cycle = dl["cycles"][0]
            chain = " -> ".join(f"{e['from_process']}(pid {e['from_pid']})" for e in cycle)
            chain += f" -> {cycle[0]['from_process']}"
            return {
                "category": "CIRCULAR_IPC_DEADLOCK",
                "headline": f"Break synchronous MsgSend cycle: {chain}",
                "root_cause": "QNX Neutrino MsgSend() blocks the caller until MsgReply(). Circular client->server->client sends deadlock permanently unless broken by async pulses or strict rank ordering.",
                "c_patch": (
                    "/* Replace back-edge MsgSend() in safety_watchdog with non-blocking MsgSendPulse() */\n"
                    "int rc = MsgSendPulse(coid_sensor_fusion, SIGEV_PULSE_PRIO_INHERIT, PULSE_CODE_HEALTH, status_val);\n"
                    "if (rc == -1) { slogf(_SLOGC_SAFETY, _SLOG_ERROR, \"pulse send failed: %s\", strerror(errno)); }\n"
                    "/* Also arm kernel TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, ...) */"
                ),
            }

        if pi["inversion_detected"] and any(f["severity"] == "CRITICAL" for f in pi["findings"]):
            f = next(x for x in pi["findings"] if x["severity"] == "CRITICAL")
            return {
                "category": "PRIORITY_INVERSION",
                "headline": f"Enable PTHREAD_PRIO_INHERIT between {f['waiter']} and {f['holder']}",
                "root_cause": "Mutex/channel holder lacks priority inheritance; mid-priority FIFO threads preempt the holder and starve the high-priority real-time task.",
                "c_patch": (
                    "pthread_mutexattr_t attr;\n"
                    "pthread_mutexattr_init(&attr);\n"
                    "pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);\n"
                    "pthread_mutex_init(&calib_lock, &attr);\n"
                    "/* Ensure QNX resource manager channels omit _NTO_CHF_FIXED_PRIORITY so MsgSend inherits client priority */"
                ),
            }

        if pi["pulse_storm_detected"]:
            return {
                "category": "PULSE_BACKPRESSURE",
                "headline": f"Coalesce ISR pulses (queue depth {pi['pulse_queue_depth']} > 128) via shared-memory ring + single pulse",
                "root_cause": "Firing MsgSendPulse() per raw camera frame overwhelms receiver thread priority and exhausts kernel pulse pool.",
                "c_patch": (
                    "/* Write frame metadata into lock-free ring buffer, emit pulse only on empty->non-empty transition */\n"
                    "if (atomic_fetch_add(&ring->pending, 1) == 0) {\n"
                    "    MsgSendPulse(coid_vision, 45, PULSE_CODE_FRAME_READY, ring->write_idx);\n"
                    "}\n"
                    "/* Raise vision_pipeline consumer thread above background tasks (SCHED_FIFO prio 45) */"
                ),
            }

        if pi["inversion_detected"]:
            f = pi["findings"][0]
            return {
                "category": "PRIORITY_INVERSION",
                "headline": f"Enable PTHREAD_PRIO_INHERIT between {f['waiter']} and {f['holder']}",
                "root_cause": "Waiter priority exceeds server effective priority; verify priority inheritance on channel/mutex.",
                "c_patch": "pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);",
            }

        return {
            "category": "HEALTHY",
            "headline": "Microkernel IPC graph is acyclic with bounded real-time latency",
            "root_cause": "No circular MsgSend wait cycles, no unbounded priority inversions, and pulse queue depth is nominal.",
            "c_patch": "/* System healthy — no corrective patch required. Keep _NTO_CHF_UNBLOCK enabled on all channels. */",
        }

    def full_report(self) -> dict[str, Any]:
        snap = self.fetch_snapshot()
        return {
            "snapshot": snap,
            "ipc_graph": self.build_ipc_graph(snap),
            "deadlocks": self.detect_deadlocks(snap),
            "priority_inversion": self.diagnose_priority_inversion(snap),
            "remediation": self.generate_fix_patch(snap),
            "available_scenarios": [
                {"id": k, "label": v["label"]} for k, v in SCENARIOS.items()
            ],
        }


# ---------------------------------------------------------------------------
# Standard Model Context Protocol (MCP) JSON-RPC 2.0 Dispatcher
# ---------------------------------------------------------------------------

MCP_TOOLS = [
    {
        "name": "qnx_list_processes",
        "description": "List live QNX Neutrino 8.0 processes, thread states (SEND/REPLY/RECEIVE/MUTEX/RUNNING), and real-time priorities.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "qnx_inspect_ipc_graph",
        "description": "Build the microkernel message-passing dependency graph (client PID -> server PID:CHID wait edges).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "qnx_detect_deadlocks",
        "description": "Run exact cycle detection on QNX MsgSend/STATE_REPLY/STATE_MUTEX blocking chains to pinpoint IPC deadlocks.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "qnx_diagnose_priority_inversion",
        "description": "Detect unbounded real-time priority inversions and ISR pulse queue backpressure storms on QNX 8.0.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "qnx_inject_scenario",
        "description": "Switch simulator telemetry scenario: ipc_deadlock, priority_inversion, pulse_storm, or healthy_adas.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scenario": {
                    "type": "string",
                    "enum": ["ipc_deadlock", "priority_inversion", "pulse_storm", "healthy_adas"],
                }
            },
            "required": ["scenario"],
        },
    },
    {
        "name": "qnx_generate_fix_patch",
        "description": "Generate an actionable QNX 8.0 C11 remediation patch (MsgSendPulse, TimerTimeout, PTHREAD_PRIO_INHERIT) for the active fault.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def handle_mcp_request(engine: TelemetryEngine, req: dict[str, Any]) -> dict[str, Any]:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "neutrinoscope-qnx8", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "qnx_list_processes":
                data = engine.fetch_snapshot()
            elif name == "qnx_inspect_ipc_graph":
                data = engine.build_ipc_graph(engine.fetch_snapshot())
            elif name == "qnx_detect_deadlocks":
                data = engine.detect_deadlocks(engine.fetch_snapshot())
            elif name == "qnx_diagnose_priority_inversion":
                data = engine.diagnose_priority_inversion(engine.fetch_snapshot())
            elif name == "qnx_inject_scenario":
                data = engine.set_scenario(str(args.get("scenario", "ipc_deadlock")))
            elif name == "qnx_generate_fix_patch":
                data = engine.generate_fix_patch(engine.fetch_snapshot())
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
                    "structuredContent": data,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": str(exc)},
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Unsupported method: {method}"},
    }


def run_mcp_stdio(engine: TelemetryEngine) -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "id" not in req:
            continue
        resp = handle_mcp_request(engine, req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


# ---------------------------------------------------------------------------
# HTTP Telemetry Workbench & Interactive Codelab Server
# ---------------------------------------------------------------------------

def make_http_handler(engine: TelemetryEngine):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, payload: Any, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, file_path: Path) -> None:
            if not file_path.is_file():
                self.send_error(404, "Not Found")
                return
            mime, _ = mimetypes.guess_type(str(file_path))
            raw = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/health":
                self._send_json({"ok": True, "service": "neutrinoscope", "scenario": engine.active_scenario})
                return
            if parsed.path == "/api/report":
                qs = parse_qs(parsed.query)
                if "scenario" in qs and qs["scenario"][0] in SCENARIOS:
                    engine.active_scenario = qs["scenario"][0]
                self._send_json(engine.full_report())
                return
            if parsed.path == "/api/mcp/tools":
                self._send_json({"tools": MCP_TOOLS})
                return
            if parsed.path in ("/", "/index.html"):
                self._send_file(DASHBOARD_DIR / "index.html")
                return
            if parsed.path in ("/codelab", "/codelab/", "/codelab/index.html"):
                self._send_file(CODELAB_DIR / "index.html")
                return
            self.send_error(404, "Not Found")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw_body = self.rfile.read(length).decode("utf-8", errors="ignore") if length else "{}"
            try:
                body = json.loads(raw_body)
            except json.JSONDecodeError:
                self._send_json({"error": "Invalid JSON"}, status=400)
                return

            if parsed.path == "/api/scenario":
                try:
                    engine.set_scenario(str(body.get("scenario", "")))
                    self._send_json(engine.full_report())
                except ValueError as e:
                    self._send_json({"error": str(e)}, status=400)
                return

            if parsed.path == "/api/mcp/rpc":
                resp = handle_mcp_request(engine, body)
                self._send_json(resp)
                return

            self.send_error(404, "Not Found")

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="NeutrinoScope QNX 8.0 MCP & Telemetry Server")
    parser.add_argument("--mcp", action="store_true", help="Run as JSON-RPC 2.0 MCP server on stdio")
    parser.add_argument("--http", action="store_true", help="Run HTTP dashboard & API server")
    parser.add_argument("--port", type=int, default=3382, help="HTTP port (default: 3382)")
    parser.add_argument("--qnx-host", type=str, default=None, help="Optional live QNX QEMU host IP (e.g. 127.0.0.1)")
    parser.add_argument("--qnx-port", type=int, default=9840, help="Optional live QNX agent TCP port (default: 9840)")
    args = parser.parse_args()

    engine = TelemetryEngine(qnx_host=args.qnx_host, qnx_port=args.qnx_port)

    if args.mcp:
        run_mcp_stdio(engine)
        return

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_http_handler(engine))
    print(f"NeutrinoScope Dashboard: http://127.0.0.1:{args.port}/")
    print(f"NeutrinoScope Codelab:   http://127.0.0.1:{args.port}/codelab/")
    server.serve_forever()


if __name__ == "__main__":
    main()
