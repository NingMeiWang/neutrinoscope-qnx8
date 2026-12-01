import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mcp_server"))

from neutrinoscope_mcp import TelemetryEngine, handle_mcp_request


def test_deadlock_cycle_detection():
    engine = TelemetryEngine()
    engine.set_scenario("ipc_deadlock")
    snap = engine.fetch_snapshot()
    dl = engine.detect_deadlocks(snap)
    assert dl["deadlock_detected"] is True
    assert dl["cycle_count"] == 1
    assert dl["severity"] == "CRITICAL"
    pids = {e["from_pid"] for e in dl["cycles"][0]}
    assert pids == {4208, 4315, 4420}
    fix = engine.generate_fix_patch(snap)
    assert fix["category"] == "CIRCULAR_IPC_DEADLOCK"
    assert "MsgSendPulse" in fix["c_patch"]


def test_priority_inversion_detection():
    engine = TelemetryEngine()
    engine.set_scenario("priority_inversion")
    snap = engine.fetch_snapshot()
    assert engine.detect_deadlocks(snap)["deadlock_detected"] is False
    pi = engine.diagnose_priority_inversion(snap)
    assert pi["inversion_detected"] is True
    assert pi["severity"] == "CRITICAL"
    assert pi["findings"][0]["priority_gap"] == 50
    assert len(pi["findings"][0]["mid_priority_preemptors"]) >= 1
    fix = engine.generate_fix_patch(snap)
    assert "PTHREAD_PRIO_INHERIT" in fix["c_patch"]


def test_pulse_storm_detection():
    engine = TelemetryEngine()
    engine.set_scenario("pulse_storm")
    snap = engine.fetch_snapshot()
    pi = engine.diagnose_priority_inversion(snap)
    assert pi["pulse_storm_detected"] is True
    assert pi["pulse_queue_depth"] == 412
    fix = engine.generate_fix_patch(snap)
    assert fix["category"] == "PULSE_BACKPRESSURE"


def test_healthy_zero_false_positives():
    engine = TelemetryEngine()
    engine.set_scenario("healthy_adas")
    snap = engine.fetch_snapshot()
    assert engine.detect_deadlocks(snap)["deadlock_detected"] is False
    pi = engine.diagnose_priority_inversion(snap)
    assert pi["inversion_detected"] is False
    assert pi["pulse_storm_detected"] is False
    assert engine.generate_fix_patch(snap)["category"] == "HEALTHY"


def test_mcp_jsonrpc_protocol_compliance():
    engine = TelemetryEngine()
    init_resp = handle_mcp_request(engine, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp["result"]["serverInfo"]["name"] == "neutrinoscope-qnx8"

    list_resp = handle_mcp_request(engine, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = [t["name"] for t in list_resp["result"]["tools"]]
    assert "qnx_detect_deadlocks" in names
    assert "qnx_generate_fix_patch" in names
    assert len(names) == 6

    call_resp = handle_mcp_request(
        engine,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "qnx_detect_deadlocks", "arguments": {}},
        },
    )
    assert call_resp["result"]["structuredContent"]["deadlock_detected"] is True
