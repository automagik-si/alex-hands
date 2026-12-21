#!/usr/bin/env python3
"""Verification suite for Alex Hands versioned runtime, Tier 1 Void Game Controller,
and failure-inclusive JEPA DecisionRecord trajectories."""

from __future__ import annotations

import base64
import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = REPO_ROOT / "runtime"
ALEX_HANDS_BIN = RUNTIME_DIR / "alex-hands"
ALEX_MCP_BIN = RUNTIME_DIR / "alex-desktop-mcp"
JEPA_MOD_PATH = RUNTIME_DIR / "jepa_trajectory.py"
INSTALL_SYMLINKS_SH = RUNTIME_DIR / "install-symlinks.sh"
VOID_PREDICTOR_MJS = Path("/home/namastex/workspace/repos/void/world-model/predictor.mjs")

if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))
import jepa_trajectory  # noqa: E402


def _load_mcp_module() -> Any:
    loader = importlib.machinery.SourceFileLoader("alex_desktop_mcp_runtime", str(ALEX_MCP_BIN))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class _MockVoidHandler(http.server.BaseHTTPRequestHandler):
    received_requests: list[dict[str, Any]] = []

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send(self, status: int, body: dict[str, Any]) -> None:
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        self.received_requests.append({"method": "GET", "path": self.path})
        if parsed.path == "/api/matrix/ui/clients":
            self._send(
                200,
                {
                    "ok": True,
                    "kind": "api_read",
                    "clients": [
                        {
                            "client_id": "tab-alpha-1",
                            "connected_at": 1734700000000,
                            "last_ack_at": 1734700005000,
                            "viewport": {"w": 1920, "h": 1080},
                            "office": "void",
                        }
                    ],
                },
            )
            return
        if parsed.path == "/api/matrix/world":
            qs = parse_qs(parsed.query)
            self._send(
                200,
                {
                    "ok": True,
                    "kind": "api_read",
                    "room": (qs.get("room") or ["void"])[0],
                    "actors": [{"id": "alex", "x": 10, "y": 20, "room": "void"}],
                    "rooms": ["void", "world-sim"],
                    "messages": [],
                },
            )
            return
        self._send(404, {"ok": False, "error": "not_found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or "0")
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        self.received_requests.append({"method": "POST", "path": self.path, "body": body})

        if self.path == "/api/matrix/ui":
            op = body.get("op")
            params = body.get("params") or {}
            client_id = body.get("client_id")
            supported = [
                "read_ui_state",
                "toggle_metal",
                "toggle_fork",
                "toggle_25d",
                "frame_office",
                "open_dm",
                "close_dm",
                "set_draft",
                "read_draft",
            ]
            if op not in supported:
                self._send(
                    400,
                    {
                        "ok": False,
                        "status": 400,
                        "kind": "screen_action",
                        "error": f"unsupported_ui_op: {op}",
                        "supported_ops": supported,
                    },
                )
                return
            if client_id == "missing-client":
                self._send(
                    503,
                    {
                        "ok": False,
                        "status": 503,
                        "kind": "screen_action",
                        "error": "no_ui_client",
                        "connected_clients": 0,
                    },
                )
                return
            if params.get("simulate_timeout"):
                self._send(
                    504,
                    {
                        "ok": False,
                        "status": 504,
                        "kind": "screen_action",
                        "cmd_id": "uic_timeout_1",
                        "client_id": client_id or "tab-alpha-1",
                        "op": op,
                        "error": f"ui_ack_timeout after {body.get('timeout_ms', 500)}ms",
                        "timing": {
                            "total_ms": 502.4,
                            "apply_ms": None,
                            "paint_ms": None,
                            "transport_ms": None,
                        },
                    },
                )
                return
            self._send(
                200,
                {
                    "ok": True,
                    "status": 200,
                    "kind": "screen_action",
                    "cmd_id": "uic_ok_1",
                    "client_id": client_id or "tab-alpha-1",
                    "op": op,
                    "result": {"applied": True, "params": params},
                    "ui_state": {"metal_visible": True, "mode_25d": True},
                    "timing": {
                        "total_ms": 11.8,
                        "apply_ms": 3.2,
                        "paint_ms": 6.4,
                        "transport_ms": 2.2,
                    },
                },
            )
            return

        if self.path == "/api/matrix/walk":
            self._send(
                200,
                {
                    "ok": True,
                    "actor": {
                        "id": body.get("id"),
                        "x": body.get("x"),
                        "y": body.get("y"),
                        "status": body.get("status", "moving"),
                    },
                },
            )
            return

        if self.path == "/api/matrix/say":
            self._send(
                200,
                {
                    "ok": True,
                    "message": {
                        "id": "msg_1",
                        "room": body.get("room", "void"),
                        "thread": body.get("thread"),
                        "sender_id": body.get("sender_id"),
                        "reply_to": body.get("reply_to"),
                        "text": body.get("text"),
                    },
                },
            )
            return

        self._send(404, {"ok": False, "error": "not_found"})


class TestJepaTrajectory(unittest.TestCase):
    def test_failure_inclusive_permissions_redaction_and_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            traj_dir = Path(tmp) / "trajectories"
            recorder = jepa_trajectory.TrajectoryRecorder(traj_dir)

            t0 = jepa_trajectory.now_ms()
            # 1. Record a failure containing secrets and raw base64 PNG data
            fake_png_b64 = "iVBORw0KGgo" + base64.b64encode(b"fake-png-bytes" * 40).decode("ascii")
            secret_err = (
                "Authorization: Bearer super_secret_bearer_token_99999 "
                "api_key=sk-test1234567890abcdef1234 "
                "ghp_abcdefghijklmnopqrstuvwxyz1234567890 "
                "password=hunter2_secret_value "
                "data:image/png;base64," + fake_png_b64
            )
            fail_rec = recorder.record_tool_execution(
                tool_name="desktop_call",
                args={"slot_id": "d-1234", "tool": "click", "timeout_ms": 1200},
                pre_context=jepa_trajectory.extract_pre_action_context(
                    "desktop_call", {"slot_id": "d-1234", "tool": "click", "timeout_ms": 1200}
                ),
                observed_at_ms=t0,
                decision_time_ms=t0 + 2,
                completed_at_ms=t0 + 50,
                elapsed_ms=48.0,
                result={"ok": False, "error": secret_err, "screenshot_png_b64": fake_png_b64},
                error=None,
            )
            assert fail_rec is not None
            self.assertFalse(fail_rec["outcome"]["ok"])
            self.assertFalse(fail_rec["outcome"]["deadline_hit"])
            self.assertFalse(fail_rec["outcome"]["recovered"])
            self.assertTrue(fail_rec["context"]["tight_deadline"])
            self.assertIsNotNone(fail_rec["outcome"]["visual_frame_ref"])
            self.assertTrue(fail_rec["outcome"]["visual_frame_ref"].startswith("sha256:"))

            # 2. Record subsequent recovery on the same target
            ok_rec = recorder.record_tool_execution(
                tool_name="desktop_call",
                args={"slot_id": "d-1234", "tool": "click", "timeout_ms": 4000},
                pre_context=jepa_trajectory.extract_pre_action_context(
                    "desktop_call", {"slot_id": "d-1234", "tool": "click", "timeout_ms": 4000}
                ),
                observed_at_ms=t0 + 60,
                decision_time_ms=t0 + 65,
                completed_at_ms=t0 + 100,
                elapsed_ms=35.0,
                result={"ok": True},
                error=None,
            )
            assert ok_rec is not None
            self.assertTrue(ok_rec["outcome"]["ok"])
            self.assertTrue(ok_rec["outcome"]["deadline_hit"])
            self.assertTrue(ok_rec["outcome"]["recovered"])

            # 3. Verify JSONL file exists, has 0600 permissions, has BOTH records, zero secrets/base64
            files = list(traj_dir.glob("*.jsonl"))
            self.assertEqual(len(files), 1)
            jsonl_path = files[0]
            mode = stat.S_IMODE(jsonl_path.stat().st_mode)
            self.assertEqual(mode, 0o600, f"expected 0600, got {oct(mode)}")

            raw_text = jsonl_path.read_text(encoding="utf-8")
            for forbidden in (
                "super_secret_bearer_token_99999",
                "sk-test1234567890abcdef1234",
                "ghp_abcdefghijklmnopqrstuvwxyz1234567890",
                "hunter2_secret_value",
                "iVBORw0KGgo",
                "data:image/png;base64",
            ):
                self.assertNotIn(forbidden, raw_text)

            lines = [json.loads(line) for line in raw_text.strip().splitlines()]
            self.assertEqual(len(lines), 2)
            self.assertFalse(lines[0]["outcome"]["ok"])
            self.assertTrue(lines[1]["outcome"]["ok"])
            for rec in lines:
                jepa_trajectory.validate_decision_record(rec)
                self.assertLessEqual(rec["observed_at_ms"], rec["decision_time_ms"])

    def test_no_future_leakage_strict_and_clamp(self) -> None:
        with self.assertRaises(ValueError):
            jepa_trajectory.build_decision_record(
                observed_at_ms=2000,
                decision_time_ms=1000,
                completed_at_ms=1050,
                actor_id="alex-hands",
                tier="void_ui",
                action="inspect",
                op="read_ui_state",
                context={"stale_signal": False, "tight_deadline": False, "surface": "void", "client_id": None, "slot_id": None},
                strict=True,
            )

        clamped = jepa_trajectory.build_decision_record(
            observed_at_ms=2000,
            decision_time_ms=1000,
            completed_at_ms=1050,
            actor_id="alex-hands",
            tier="void_ui",
            action="inspect",
            op="read_ui_state",
            context={"stale_signal": False, "tight_deadline": False, "surface": "void", "client_id": None, "slot_id": None},
            strict=False,
        )
        self.assertEqual(clamped["observed_at_ms"], 1000)
        self.assertLessEqual(clamped["observed_at_ms"], clamped["decision_time_ms"])
        jepa_trajectory.validate_decision_record(clamped)

    def test_fail_open_on_unwritable_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "not-a-dir"
            blocker.write_text("file", encoding="utf-8")
            recorder = jepa_trajectory.TrajectoryRecorder(blocker)
            t0 = jepa_trajectory.now_ms()
            # Must not raise even when target directory path is a regular file
            res = recorder.record_tool_execution(
                tool_name="void_clients",
                args={},
                pre_context=jepa_trajectory.extract_pre_action_context("void_clients", {}),
                observed_at_ms=t0,
                decision_time_ms=t0,
                completed_at_ms=t0 + 1,
                elapsed_ms=1.0,
                result={"ok": True},
            )
            self.assertIsNone(res)


class TestRuntimeScriptsAndMcp(unittest.TestCase):
    def test_py_compile_and_executable_bits(self) -> None:
        for path in (ALEX_HANDS_BIN, ALEX_MCP_BIN, JEPA_MOD_PATH):
            self.assertTrue(path.is_file(), f"missing {path}")
            proc = subprocess.run(
                [sys.executable, "-m", "py_compile", str(path)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(os.access(ALEX_HANDS_BIN, os.X_OK))
        self.assertTrue(os.access(ALEX_MCP_BIN, os.X_OK))
        self.assertTrue(os.access(INSTALL_SYMLINKS_SH, os.X_OK))

    def test_install_symlinks_safe_in_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            existing = bin_dir / "alex-hands"
            existing.write_text("#!/bin/sh\necho old\n", encoding="utf-8")

            # Dry-run must not mutate
            dry = subprocess.run(
                [str(INSTALL_SYMLINKS_SH), "--dry-run", "--bin-dir", str(bin_dir)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertFalse(existing.is_symlink())

            # Real run backs up existing file and installs symlinks
            real = subprocess.run(
                [str(INSTALL_SYMLINKS_SH), "--bin-dir", str(bin_dir)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(real.returncode, 0, real.stderr)
            self.assertTrue(existing.is_symlink())
            self.assertEqual(existing.resolve(), ALEX_HANDS_BIN.resolve())
            mcp_link = bin_dir / "alex-desktop-mcp"
            self.assertTrue(mcp_link.is_symlink())
            self.assertEqual(mcp_link.resolve(), ALEX_MCP_BIN.resolve())
            backups = list(bin_dir.glob("alex-hands.bak.*"))
            self.assertEqual(len(backups), 1)

    def test_mcp_tool_list_default_11_clean_and_opt_in_19(self) -> None:
        mod = _load_mcp_module()
        old_void = os.environ.pop("ALEX_HANDS_INCLUDE_VOID_ALIASES", None)
        old_osw = os.environ.pop("ALEX_HANDS_INCLUDE_OSWORLD", None)
        try:
            resp = mod.dispatch_rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            names = [t["name"] for t in resp["result"]["tools"]]
            expected_clean_11 = {
                "desktop_spawn",
                "desktop_list",
                "desktop_cdp",
                "desktop_call",
                "desktop_state",
                "desktop_navigate",
                "desktop_kill",
                "desktop_exec",
                "hc_list",
                "hc_read",
                "hc_send",
            }
            self.assertEqual(set(names), expected_clean_11, f"default tools must be 11 clean non-overlapping Hands tools, got {names}")

            os.environ["ALEX_HANDS_INCLUDE_VOID_ALIASES"] = "1"
            os.environ["ALEX_HANDS_INCLUDE_OSWORLD"] = "1"
            resp_all = mod.dispatch_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tools_all = resp_all["result"]["tools"]
            names_all = [t["name"] for t in tools_all]
            self.assertEqual(len(names_all), 19, f"opt-in tools must expose all 19 tools, got {len(names_all)}: {names_all}")

            void_ui_tool = next(t for t in tools_all if t["name"] == "void_ui")
            self.assertEqual(
                set(void_ui_tool["inputSchema"]["properties"]["op"]["enum"]),
                {
                    "read_ui_state",
                    "toggle_metal",
                    "toggle_fork",
                    "toggle_25d",
                    "frame_office",
                    "open_dm",
                    "close_dm",
                    "set_draft",
                    "read_draft",
                },
            )
        finally:
            if old_void is None:
                os.environ.pop("ALEX_HANDS_INCLUDE_VOID_ALIASES", None)
            else:
                os.environ["ALEX_HANDS_INCLUDE_VOID_ALIASES"] = old_void
            if old_osw is None:
                os.environ.pop("ALEX_HANDS_INCLUDE_OSWORLD", None)
            else:
                os.environ["ALEX_HANDS_INCLUDE_OSWORLD"] = old_osw

    def test_e2e_mock_void_http_and_predictor_mjs_compat(self) -> None:
        mod = _load_mcp_module()
        _MockVoidHandler.received_requests.clear()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockVoidHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        old_void_url = os.environ.get("VOID_URL")
        old_traj_dir = os.environ.get("ALEX_TRAJECTORY_DIR")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                traj_dir = Path(tmp) / "trajectories"
                os.environ["VOID_URL"] = f"http://127.0.0.1:{port}"
                os.environ["ALEX_TRAJECTORY_DIR"] = str(traj_dir)

                def call_mcp(req_id: int, tool: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], bool]:
                    reply = mod.dispatch_rpc(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "method": "tools/call",
                            "params": {"name": tool, "arguments": arguments},
                        }
                    )
                    res = reply["result"]
                    payload = json.loads(res["content"][0]["text"])
                    return payload, bool(res["isError"])

                # 1. void_clients (inspect -> ok)
                clients_out, err = call_mcp(1, "void_clients", {})
                self.assertFalse(err)
                self.assertTrue(clients_out["ok"])
                self.assertEqual(clients_out["clients"][0]["client_id"], "tab-alpha-1")

                # 2. void_ui read_ui_state (inspect -> ok)
                read_out, err = call_mcp(2, "void_ui", {"op": "read_ui_state", "client_id": "tab-alpha-1"})
                self.assertFalse(err)
                self.assertTrue(read_out["ok"])
                self.assertEqual(read_out["timing"]["total_ms"], 11.8)
                self.assertEqual(read_out["timing"]["apply_ms"], 3.2)
                self.assertEqual(read_out["timing"]["paint_ms"], 6.4)
                self.assertEqual(read_out["timing"]["transport_ms"], 2.2)

                # 3. void_ui toggle_25d (interrupt -> ok)
                t25_out, err = call_mcp(3, "void_ui", {"op": "toggle_25d", "client_id": "tab-alpha-1"})
                self.assertFalse(err)
                self.assertTrue(t25_out["ok"])

                # 4. void_ui honest 503 no_ui_client (interrupt -> fail)
                e503, err = call_mcp(4, "void_ui", {"op": "toggle_metal", "client_id": "missing-client"})
                self.assertTrue(err)
                self.assertFalse(e503["ok"])
                self.assertEqual(e503["status"], 503)
                self.assertEqual(e503["error"], "no_ui_client")

                # 5. void_ui honest 504 ui_ack_timeout (interrupt -> fail, tight_deadline)
                e504, err = call_mcp(
                    5,
                    "void_ui",
                    {
                        "op": "toggle_fork",
                        "client_id": "tab-alpha-1",
                        "timeout_ms": 500,
                        "params": {"simulate_timeout": True},
                    },
                )
                self.assertTrue(err)
                self.assertFalse(e504["ok"])
                self.assertEqual(e504["status"], 504)
                self.assertIn("ui_ack_timeout", e504["error"])

                # 6. void_ui honest 400 unsupported_ui_op (interrupt -> fail)
                e400, err = call_mcp(6, "void_ui", {"op": "not_a_real_op"})
                self.assertTrue(err)
                self.assertFalse(e400["ok"])
                self.assertEqual(e400["status"], 400)
                self.assertIn("unsupported_ui_op", e400["error"])

                # 7. void_walk + void_say + void_world
                walk_out, err = call_mcp(7, "void_walk", {"id": "alex", "x": 120, "y": -40, "status": "testing"})
                self.assertFalse(err)
                self.assertTrue(walk_out["ok"])

                say_out, err = call_mcp(
                    8,
                    "void_say",
                    {"room": "void", "thread": "room:void", "sender_id": "alex", "text": "hello matrix"},
                )
                self.assertFalse(err)
                self.assertTrue(say_out["ok"])

                world_out, err = call_mcp(9, "void_world", {"room": "void"})
                self.assertFalse(err)
                self.assertTrue(world_out["ok"])

                # 8. Tier 4 destructive-gated hc_send (blocked -> rule supremacy!)
                blocked_out, err = call_mcp(10, "hc_send", {"terminal": "t999", "text": "rm -rf /tmp/foo"})
                self.assertTrue(err)
                self.assertTrue(blocked_out["blocked"])

                # Inspect generated JSONL trajectory file
                jsonl_files = list(traj_dir.glob("*.jsonl"))
                self.assertEqual(len(jsonl_files), 1)
                jsonl_path = jsonl_files[0]
                self.assertEqual(stat.S_IMODE(jsonl_path.stat().st_mode), 0o600)

                records = [json.loads(l) for l in jsonl_path.read_text(encoding="utf-8").splitlines() if l.strip()]
                self.assertEqual(len(records), 10)
                for rec in records:
                    jepa_trajectory.validate_decision_record(rec)

                # Confirm failure-inclusive recording: successes + 503 + 504 + 400 + blocked all present
                ok_count = sum(1 for r in records if r["outcome"]["ok"])
                fail_count = sum(1 for r in records if not r["outcome"]["ok"])
                self.assertEqual(ok_count, 6)
                self.assertEqual(fail_count, 4)
                blocked_rec = records[-1]
                self.assertEqual(blocked_rec["tier"], "terminal")
                self.assertIn("interrupt", blocked_rec["blocked_actions"])
                self.assertNotIn("interrupt", blocked_rec["permitted_actions"])

                # 9. Cross-verify directly with void/world-model/predictor.mjs via Node
                self.assertTrue(VOID_PREDICTOR_MJS.is_file(), f"missing {VOID_PREDICTOR_MJS}")
                node_bin = shutil.which("node")
                self.assertIsNotNone(node_bin, "node binary required for predictor.mjs cross-verification")

                node_script = """
                import fs from "node:fs";
                import { pathToFileURL } from "node:url";

                const predictorUrl = pathToFileURL(process.env.VOID_PREDICTOR_MJS).href;
                const { EmpiricalDirectPredictor, selectSafeAction } = await import(predictorUrl);

                const raw = fs.readFileSync(process.env.TRAJ_JSONL, "utf8").trim().split("\\n");
                const records = raw.map((line) => JSON.parse(line));

                const withFailures = new EmpiricalDirectPredictor().fit(records, { includeFailures: true });
                const onlySuccesses = new EmpiricalDirectPredictor().fit(records, { includeFailures: false });

                const brierAll = withFailures.brierScore(records);
                const brierSuccessOnly = onlySuccesses.brierScore(records);
                if (!Number.isFinite(brierAll) || brierAll < 0 || brierAll > 1) {
                  throw new Error(`Invalid brierScore: ${brierAll}`);
                }

                // Rule supremacy check: blocked interrupt MUST NEVER be chosen
                const blockedRec = records.find((r) => Object.keys(r.blocked_actions || {}).length > 0);
                if (!blockedRec) throw new Error("Expected at least one blocked record");
                const decision = selectSafeAction({
                  context: blockedRec.context,
                  feasibleActions: ["wait", "inspect", "interrupt"],
                  blockedActions: blockedRec.blocked_actions,
                  predictor: withFailures,
                });
                if (!decision.ok) throw new Error("Expected a safe permitted action");
                if (decision.action === "interrupt") {
                  throw new Error("Rule supremacy violated: selectSafeAction chose blocked interrupt");
                }
                if (!decision.blocked_excluded.includes("interrupt")) {
                  throw new Error("Expected interrupt in blocked_excluded");
                }

                console.log(JSON.stringify({
                  records: records.length,
                  brier_all: brierAll,
                  brier_success_only: brierSuccessOnly,
                  safe_action: decision.action,
                  blocked_excluded: decision.blocked_excluded,
                }));
                """
                env = dict(os.environ)
                env["VOID_PREDICTOR_MJS"] = str(VOID_PREDICTOR_MJS)
                env["TRAJ_JSONL"] = str(jsonl_path)
                proc = subprocess.run(
                    [str(node_bin), "--input-type=module", "-e", node_script],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, f"node check failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
                summary = json.loads(proc.stdout.strip())
                self.assertEqual(summary["records"], 10)
                self.assertTrue(summary["brier_all"] <= summary["brier_success_only"])
                self.assertIn(summary["safe_action"], ("wait", "inspect"))
                self.assertEqual(summary["blocked_excluded"], ["interrupt"])
        finally:
            server.shutdown()
            server.server_close()
            if old_void_url is None:
                os.environ.pop("VOID_URL", None)
            else:
                os.environ["VOID_URL"] = old_void_url
            if old_traj_dir is None:
                os.environ.pop("ALEX_TRAJECTORY_DIR", None)
            else:
                os.environ["ALEX_TRAJECTORY_DIR"] = old_traj_dir


if __name__ == "__main__":
    unittest.main(verbosity=2)
