#!/usr/bin/env python3
"""Failure-inclusive JEPA DecisionRecord trajectory recorder for Alex Hands.

Captures every tool execution across all 4 Alex Hands tiers (`void_ui`, `cdp`,
`cua`, `terminal`) into daily `0600` JSONL files compatible with
`void/world-model/predictor.mjs` (`EmpiricalDirectPredictor.fit()`,
`brierScore()`, and `selectSafeAction()`).

Core invariants:
  1. Failure-inclusive: NEVER filters out failures, timeouts, or blocked actions.
  2. No future leakage: `observed_at_ms <= decision_time_ms` is strictly enforced;
     `context` only contains fields observed BEFORE the action fired.
  3. Rule supremacy: `permitted_actions` and `blocked_actions` from safety/policy
     gates are recorded separately from model choice; blocked actions never appear
     in `permitted_actions`.
  4. Privacy & lean traces: secrets/tokens are redacted and raw base64 images are
     never written (only `visual_frame_ref` hash or sanitized path).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "void.decision_record.v1"
CANONICAL_ACTIONS: tuple[str, ...] = ("wait", "inspect", "interrupt")

TIER_BY_TOOL: dict[str, str] = {
    # Tier 1: Void Native Game Controller
    "void_ui": "void_ui",
    "void_clients": "void_ui",
    "void_walk": "void_ui",
    "void_say": "void_ui",
    "void_world": "void_ui",
    # Tier 2: Web/App Chrome DevTools Protocol
    "desktop_cdp": "cdp",
    # Tier 3: OS GUI (cua-driver + ephemeral X11 slots + OSWorld)
    "desktop_call": "cua",
    "desktop_spawn": "cua",
    "desktop_list": "cua",
    "desktop_state": "cua",
    "desktop_navigate": "cua",
    "desktop_kill": "cua",
    "osworld_list_tasks": "cua",
    "osworld_prepare_slot": "cua",
    "osworld_grade_slot": "cua",
    # Tier 4: Terminals (hc + isolated slot shell)
    "hc_list": "terminal",
    "hc_read": "terminal",
    "hc_send": "terminal",
    "desktop_exec": "terminal",
}

SURFACE_BY_TOOL: dict[str, str] = {
    "void_ui": "void",
    "void_clients": "void",
    "void_walk": "void",
    "void_say": "void",
    "void_world": "void",
    "desktop_cdp": "chrome_cdp",
    "desktop_call": "x11_cua",
    "desktop_spawn": "x11_cua",
    "desktop_list": "x11_cua",
    "desktop_state": "x11_cua",
    "desktop_navigate": "x11_cua",
    "desktop_kill": "x11_cua",
    "osworld_list_tasks": "x11_cua",
    "osworld_prepare_slot": "x11_cua",
    "osworld_grade_slot": "x11_cua",
    "hc_list": "hc_terminal",
    "hc_read": "hc_terminal",
    "hc_send": "hc_terminal",
    "desktop_exec": "slot_shell",
}

DEFAULT_DEADLINE_MS_BY_TIER: dict[str, float] = {
    "void_ui": 4000.0,
    "cdp": 10000.0,
    "cua": 45000.0,
    "terminal": 45000.0,
}

_INSPECT_TOOLS = {
    "void_clients",
    "void_world",
    "desktop_list",
    "osworld_list_tasks",
    "hc_list",
    "hc_read",
}
_INSPECT_VOID_UI_OPS = {"read_ui_state", "read_draft", "list_clients"}
_INSPECT_CDP_ACTIONS = {"list_tabs", "get_text", "query_deep"}
_INSPECT_CUA_TOOLS = {
    "list_windows",
    "get_window_state",
    "get_desktop_state",
    "get_browser_state",
    "verify_state",
    "list_apps",
    "clipboard_read",
}
_WAIT_OPS = {"wait", "sleep", "idle"}

# Secret & raw base64 redaction patterns
_PEM_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]+PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]+PRIVATE KEY-----"
)
_DATA_URI_B64_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]{24,}")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_KNOWN_TOKEN_RE = re.compile(
    r"\b("
    r"sk-ant-[A-Za-z0-9_-]{12,}"
    r"|sk-[A-Za-z0-9_-]{16,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|xox[baprs]-[A-Za-z0-9-]{12,}"
    r")\b"
)
_KV_SECRET_RE = re.compile(
    r"(?i)(\b(?:api[_-]?key|apikey|secret|token|password|passwd|authorization|cookie|"
    r"access[_-]?token|refresh[_-]?token|private[_-]?key|client[_-]?secret)\b"
    r"[\s\"']*[:=][\s\"']*)([^\s\"',;}{]{4,})"
)
_B64_IMAGE_PREFIX_RE = re.compile(r"^(?:iVBORw0KGgo|/9j/|R0lGOD|UklGR)[A-Za-z0-9+/=\s]{40,}$")


def now_ms() -> int:
    return int(time.time() * 1000)


def default_trajectory_dir() -> Path:
    explicit = os.environ.get("ALEX_TRAJECTORY_DIR")
    if explicit:
        return Path(explicit).expanduser()
    alex_home = Path(os.environ.get("ALEX_HOME", Path.home() / ".alex")).expanduser()
    return alex_home / "runtime" / "trajectories"


def tier_for_tool(tool_name: str) -> str:
    if tool_name in TIER_BY_TOOL:
        return TIER_BY_TOOL[tool_name]
    if tool_name.startswith("void_"):
        return "void_ui"
    if "cdp" in tool_name:
        return "cdp"
    if tool_name.startswith("hc_") or tool_name.endswith("_exec"):
        return "terminal"
    return "cua"


def surface_for_tool(tool_name: str) -> str:
    if tool_name in SURFACE_BY_TOOL:
        return SURFACE_BY_TOOL[tool_name]
    tier = tier_for_tool(tool_name)
    return {
        "void_ui": "void",
        "cdp": "chrome_cdp",
        "cua": "x11_cua",
        "terminal": "hc_terminal",
    }.get(tier, "x11_cua")


def op_for_tool(tool_name: str, args: dict[str, Any]) -> str:
    if tool_name == "void_ui":
        return str(args.get("op") or "void_ui")
    if tool_name == "desktop_cdp":
        return str(args.get("action") or "desktop_cdp")
    if tool_name == "desktop_call":
        return str(args.get("tool") or "desktop_call")
    if tool_name == "desktop_navigate":
        return str(args.get("action") or "desktop_navigate")
    return tool_name


def classify_action(tool_name: str, args: dict[str, Any]) -> str:
    """Map concrete tool+op to Void World Model canonical action class."""
    op = op_for_tool(tool_name, args).lower()
    if op in _WAIT_OPS:
        return "wait"
    if tool_name in _INSPECT_TOOLS:
        return "inspect"
    if tool_name == "void_ui" and op in _INSPECT_VOID_UI_OPS:
        return "inspect"
    if tool_name == "desktop_cdp" and op in _INSPECT_CDP_ACTIONS:
        return "inspect"
    if tool_name == "desktop_call" and op in _INSPECT_CUA_TOOLS:
        return "inspect"
    return "interrupt"


def infer_actor_id(tool_name: str, args: dict[str, Any]) -> str:
    if tool_name == "void_say" and args.get("sender_id"):
        return str(args["sender_id"])
    if tool_name == "void_walk" and args.get("id"):
        return str(args["id"])
    if args.get("actor_id"):
        return str(args["actor_id"])
    return os.environ.get("ALEX_ACTOR_ID", "alex-hands")


def _extract_slot_id(tool_name: str, args: dict[str, Any]) -> str | None:
    if args.get("slot_id") is not None:
        return str(args["slot_id"])
    if tool_name == "desktop_spawn" and args.get("id") is not None:
        return str(args["id"])
    if tool_name.startswith("hc_") and args.get("terminal") is not None:
        return str(args["terminal"])
    return None


def _deadline_budget_ms(tool_name: str, args: dict[str, Any]) -> float:
    if args.get("timeout_ms") is not None:
        try:
            return max(1.0, float(args["timeout_ms"]))
        except (TypeError, ValueError):
            pass
    if args.get("timeout_secs") is not None:
        try:
            return max(1.0, float(args["timeout_secs"]) * 1000.0)
        except (TypeError, ValueError):
            pass
    return DEFAULT_DEADLINE_MS_BY_TIER.get(tier_for_tool(tool_name), 10000.0)


def _infer_tight_deadline(tool_name: str, args: dict[str, Any]) -> bool:
    if "tight_deadline" in args:
        return bool(args["tight_deadline"])
    if args.get("timeout_ms") is not None:
        try:
            return float(args["timeout_ms"]) <= 1500.0
        except (TypeError, ValueError):
            return False
    if args.get("timeout_secs") is not None:
        try:
            return float(args["timeout_secs"]) <= 5.0
        except (TypeError, ValueError):
            return False
    return False


def extract_pre_action_context(tool_name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Extract ONLY pre-action observable context (strictly zero future leakage)."""
    a = args or {}
    return {
        "stale_signal": bool(a.get("stale_signal", False)),
        "tight_deadline": _infer_tight_deadline(tool_name, a),
        "surface": surface_for_tool(tool_name),
        "client_id": str(a["client_id"]) if a.get("client_id") is not None else None,
        "slot_id": _extract_slot_id(tool_name, a),
    }


def _hash_b64_ref(raw_b64: str) -> str:
    digest = hashlib.sha256(raw_b64.encode("utf-8", errors="ignore")).hexdigest()[:16]
    return f"sha256:{digest}"


def redact_text(text: str) -> str:
    """Redact credentials, bearer tokens, API keys, JWTs, PEM keys, and raw image base64."""
    if not text:
        return text
    stripped = text.strip()
    if _B64_IMAGE_PREFIX_RE.match(stripped):
        return _hash_b64_ref(stripped)
    out = _PEM_RE.sub("[REDACTED_PRIVATE_KEY]", text)
    out = _DATA_URI_B64_RE.sub("[OMITTED_BASE64_IMAGE]", out)
    out = _BEARER_RE.sub("Bearer [REDACTED]", out)
    out = _JWT_RE.sub("[REDACTED_JWT]", out)
    out = _KNOWN_TOKEN_RE.sub("[REDACTED_TOKEN]", out)
    out = _KV_SECRET_RE.sub(r"\1[REDACTED]", out)
    return out


def sanitize_value(value: Any, *, key_hint: str = "") -> Any:
    """Recursively redact secrets and replace any raw base64 blobs with short hashes."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        kl = key_hint.lower()
        if (kl.endswith("_b64") or "base64" in kl) and len(value) > 64 and not value.startswith("<omitted"):
            return _hash_b64_ref(value)
        return redact_text(value)
    if isinstance(value, dict):
        return {str(k): sanitize_value(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, key_hint=key_hint) for item in value]
    return redact_text(str(value))


def extract_visual_frame_ref(result: Any) -> str | None:
    """Return a compact hash or path for any visual frame, NEVER raw base64 bytes."""
    if not isinstance(result, dict):
        return None
    existing = result.get("visual_frame_ref")
    if isinstance(existing, str) and existing.strip():
        return redact_text(existing.strip())
    for key in ("screenshot_png_b64", "screenshot_jpeg_b64", "image_b64", "frame_b64"):
        val = result.get(key)
        if isinstance(val, str) and val and not val.startswith("<omitted"):
            return _hash_b64_ref(val)
    for key in ("screenshot_path", "frame_path", "path"):
        val = result.get(key)
        if isinstance(val, str) and val.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            return redact_text(val)
    return None


def _to_float_or_none(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
        return round(f, 2) if f == f else None  # guard NaN
    except (TypeError, ValueError):
        return None


def extract_timing(result: Any, elapsed_ms: float) -> dict[str, float | None]:
    total = round(max(0.0, float(elapsed_ms)), 2)
    transport: float | None = None
    apply_ms: float | None = None
    paint_ms: float | None = None
    if isinstance(result, dict) and isinstance(result.get("timing"), dict):
        t = result["timing"]
        t_tot = _to_float_or_none(t.get("total_ms"))
        if t_tot is not None:
            total = t_tot
        transport = _to_float_or_none(t.get("transport_ms"))
        apply_ms = _to_float_or_none(t.get("apply_ms"))
        paint_ms = _to_float_or_none(t.get("paint_ms"))
    return {
        "total_ms": total,
        "transport_ms": transport,
        "apply_ms": apply_ms,
        "paint_ms": paint_ms,
    }


def build_decision_record(
    *,
    observed_at_ms: int,
    decision_time_ms: int,
    completed_at_ms: int,
    actor_id: str,
    tier: str,
    action: str,
    op: str,
    context: dict[str, Any],
    permitted_actions: list[str] | None = None,
    blocked_actions: dict[str, str] | None = None,
    timing: dict[str, Any] | None = None,
    outcome: dict[str, Any] | None = None,
    tool: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Construct a schema-valid, redacted `void.decision_record.v1` dict."""
    obs_ms = int(observed_at_ms)
    dec_ms = int(decision_time_ms)
    comp_ms = int(completed_at_ms)

    # Invariant 2: No future leakage (observed_at_ms <= decision_time_ms)
    if obs_ms > dec_ms:
        if strict:
            raise ValueError(
                f"No-future-leakage violation: observed_at_ms ({obs_ms}) > decision_time_ms ({dec_ms})"
            )
        obs_ms = dec_ms
    if comp_ms < dec_ms:
        comp_ms = dec_ms

    # Invariant 3: Rule supremacy (blocked actions excluded from permitted_actions)
    raw_blocked = blocked_actions or {}
    clean_blocked: dict[str, str] = {
        str(k): redact_text(str(v)) for k, v in raw_blocked.items()
    }
    base_permitted = list(permitted_actions) if permitted_actions is not None else list(CANONICAL_ACTIONS)
    clean_permitted = [str(a) for a in base_permitted if str(a) not in clean_blocked]

    # Strictly keep ONLY pre-action context fields
    ctx_in = context or {}
    clean_context = {
        "stale_signal": bool(ctx_in.get("stale_signal", False)),
        "tight_deadline": bool(ctx_in.get("tight_deadline", False)),
        "surface": redact_text(str(ctx_in.get("surface") or "unknown")),
        "client_id": redact_text(str(ctx_in["client_id"])) if ctx_in.get("client_id") is not None else None,
        "slot_id": redact_text(str(ctx_in["slot_id"])) if ctx_in.get("slot_id") is not None else None,
    }

    t_in = timing or {}
    clean_timing = {
        "total_ms": _to_float_or_none(t_in.get("total_ms")),
        "transport_ms": _to_float_or_none(t_in.get("transport_ms")),
        "apply_ms": _to_float_or_none(t_in.get("apply_ms")),
        "paint_ms": _to_float_or_none(t_in.get("paint_ms")),
    }
    if clean_timing["total_ms"] is None:
        clean_timing["total_ms"] = round(float(max(0, comp_ms - dec_ms)), 2)

    o_in = outcome or {}
    err_val = o_in.get("error")
    vref_val = o_in.get("visual_frame_ref")
    clean_outcome = {
        "deadline_hit": bool(o_in.get("deadline_hit", False)),
        "ok": bool(o_in.get("ok", False)),
        "error": redact_text(str(err_val)) if err_val is not None else None,
        "recovered": bool(o_in.get("recovered", False)),
        "visual_frame_ref": redact_text(str(vref_val)) if vref_val is not None else None,
    }

    record: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "observed_at_ms": obs_ms,
        "decision_time_ms": dec_ms,
        "completed_at_ms": comp_ms,
        "actor_id": redact_text(str(actor_id or "alex-hands")),
        "tier": str(tier),
        "action": str(action),
        "op": redact_text(str(op)),
        "context": clean_context,
        "permitted_actions": clean_permitted,
        "blocked_actions": clean_blocked,
        "timing": clean_timing,
        "outcome": clean_outcome,
    }
    if tool:
        record["tool"] = redact_text(str(tool))
    return record


def validate_decision_record(record: dict[str, Any]) -> None:
    """Assert all JEPA DecisionRecord invariants."""
    assert record.get("schema") == SCHEMA_VERSION, f"unexpected schema: {record.get('schema')}"
    obs = int(record["observed_at_ms"])
    dec = int(record["decision_time_ms"])
    comp = int(record["completed_at_ms"])
    assert obs <= dec, f"future leakage: observed_at_ms={obs} > decision_time_ms={dec}"
    assert dec <= comp, f"invalid completion time: decision_time_ms={dec} > completed_at_ms={comp}"

    blocked = record.get("blocked_actions")
    permitted = record.get("permitted_actions")
    assert isinstance(blocked, dict), "blocked_actions must be a dict"
    assert isinstance(permitted, list), "permitted_actions must be a list"
    overlap = set(blocked.keys()) & set(permitted)
    assert not overlap, f"rule supremacy violation: blocked actions in permitted_actions: {overlap}"

    ctx = record.get("context") or {}
    for k in ("stale_signal", "tight_deadline", "surface", "client_id", "slot_id"):
        assert k in ctx, f"missing context.{k}"
    timing = record.get("timing") or {}
    for k in ("total_ms", "transport_ms", "apply_ms", "paint_ms"):
        assert k in timing, f"missing timing.{k}"
    out = record.get("outcome") or {}
    for k in ("deadline_hit", "ok", "error", "recovered", "visual_frame_ref"):
        assert k in out, f"missing outcome.{k}"

    serialized = json.dumps(record, ensure_ascii=False)
    assert "data:image/" not in serialized, "raw data:image base64 URI found in DecisionRecord"
    assert "iVBORw0KGgo" not in serialized, "raw PNG base64 blob found in DecisionRecord"


class TrajectoryRecorder:
    """Thread-safe JSONL writer for failure-inclusive JEPA DecisionRecords."""

    def __init__(self, trajectory_dir: Path | str | None = None) -> None:
        self._explicit_dir = Path(trajectory_dir).expanduser() if trajectory_dir else None
        self._lock = threading.Lock()
        self._last_failed: dict[tuple[str, str, str], bool] = {}

    @property
    def trajectory_dir(self) -> Path:
        if self._explicit_dir is not None:
            return self._explicit_dir
        return default_trajectory_dir()

    def _file_for_ms(self, ts_ms: int) -> Path:
        day = time.strftime("%Y-%m-%d", time.gmtime(ts_ms / 1000.0))
        return self.trajectory_dir / f"{day}.jsonl"

    def append(self, record: dict[str, Any]) -> Path:
        """Persist a DecisionRecord to YYYY-MM-DD.jsonl with strict 0600 permissions."""
        validate_decision_record(record)
        out_dir = self.trajectory_dir
        out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.chmod(out_dir, 0o700)
        except OSError:
            pass
        path = self._file_for_ms(int(record["decision_time_ms"]))
        line = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        with self._lock:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
                os.write(fd, line)
            finally:
                os.close(fd)
        return path

    def record_tool_execution(
        self,
        *,
        tool_name: str,
        args: dict[str, Any] | None,
        pre_context: dict[str, Any],
        observed_at_ms: int,
        decision_time_ms: int,
        completed_at_ms: int,
        elapsed_ms: float,
        result: Any = None,
        error: str | None = None,
    ) -> dict[str, Any] | None:
        """Record any MCP tool call (success, failure, timeout, or blocked). Fail-open."""
        try:
            a = args or {}
            tier = tier_for_tool(tool_name)
            op = op_for_tool(tool_name, a)
            action = classify_action(tool_name, a)
            actor_id = infer_actor_id(tool_name, a)
            timing = extract_timing(result, elapsed_ms)
            visual_ref = extract_visual_frame_ref(result)

            blocked_actions: dict[str, str] = {}
            ok = True
            err_msg: str | None = error

            if error is not None:
                ok = False
            elif isinstance(result, dict):
                if result.get("blocked") is True:
                    ok = False
                    reason = str(result.get("reason") or "blocked_by_policy")
                    err_msg = reason
                    blocked_actions[action] = reason
                elif result.get("ok") is False:
                    ok = False
                    err_msg = str(result.get("error") or f"status={result.get('status')}")
                elif tool_name == "desktop_exec" and int(result.get("returncode", 0)) != 0:
                    ok = False
                    err_msg = f"exit_code={result.get('returncode')}"
                    if result.get("stderr"):
                        err_msg += f": {str(result['stderr']).strip()[:160]}"

            budget_ms = _deadline_budget_ms(tool_name, a)
            total_ms = timing.get("total_ms")
            deadline_hit = bool(ok and (total_ms is None or total_ms <= budget_ms))

            target_key = (
                tier,
                str(pre_context.get("surface") or ""),
                str(pre_context.get("client_id") or pre_context.get("slot_id") or ""),
            )
            with self._lock:
                prev_failed = self._last_failed.get(target_key, False)
                recovered = bool(ok and prev_failed)
                self._last_failed[target_key] = not ok

            record = build_decision_record(
                observed_at_ms=observed_at_ms,
                decision_time_ms=decision_time_ms,
                completed_at_ms=completed_at_ms,
                actor_id=actor_id,
                tier=tier,
                tool=tool_name,
                action=action,
                op=op,
                context=pre_context,
                permitted_actions=list(CANONICAL_ACTIONS),
                blocked_actions=blocked_actions,
                timing=timing,
                outcome={
                    "deadline_hit": deadline_hit,
                    "ok": ok,
                    "error": err_msg,
                    "recovered": recovered,
                    "visual_frame_ref": visual_ref,
                },
                strict=False,
            )
            self.append(record)
            return record
        except Exception:
            # Fail-open: trajectory recording errors MUST NEVER break tool execution.
            return None


_DEFAULT_RECORDER = TrajectoryRecorder()


def get_default_recorder() -> TrajectoryRecorder:
    return _DEFAULT_RECORDER


def record_tool_execution(**kwargs: Any) -> dict[str, Any] | None:
    return _DEFAULT_RECORDER.record_tool_execution(**kwargs)
