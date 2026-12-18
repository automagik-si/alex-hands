#!/usr/bin/env python3
"""Validate automagik-si/alex-hands against RFC 0007 (alex.identity.v1) and alex.organ.manifest.v1."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def parse_hex_rgb(value: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"invalid hex color: {value!r}")
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def rel_luminance(rgb: tuple[int, int, int]) -> float:
    def channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(c1: str, c2: str) -> float:
    l1 = rel_luminance(parse_hex_rgb(c1))
    l2 = rel_luminance(parse_hex_rgb(c2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def check_identity() -> None:
    ident = json.loads((ROOT / "identity.json").read_text(encoding="utf-8"))
    expected_keys = {"schema", "name", "tagline", "creator", "night", "day", "orb", "tui"}
    assert set(ident.keys()) == expected_keys, f"unexpected keys: {set(ident.keys()) ^ expected_keys}"
    assert ident["schema"] == "alex.identity.v1"
    assert set(ident["creator"].keys()) == {"handle"}
    for mode in ("night", "day"):
        pal = ident[mode]
        assert set(pal.keys()) == {"bg", "fg", "accent"}
        fg_ratio = contrast_ratio(pal["bg"], pal["fg"])
        acc_ratio = contrast_ratio(pal["bg"], pal["accent"])
        assert fg_ratio >= 4.5, f"{mode} fg/bg contrast {fg_ratio:.2f} < 4.5"
        assert acc_ratio >= 3.0, f"{mode} accent/bg contrast {acc_ratio:.2f} < 3.0"
    assert len(ident["orb"]) == 2
    for color in (*ident["orb"], ident["tui"]):
        parse_hex_rgb(color)


def check_voice() -> None:
    voice = json.loads((ROOT / "voice/voice.json").read_text(encoding="utf-8"))
    expected_keys = {"provider", "base_model_sha", "adapter_sha256", "consent_ref", "sample_rate_hz"}
    assert set(voice.keys()) == expected_keys
    assert re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", voice["base_model_sha"])
    assert 8000 <= int(voice["sample_rate_hz"]) <= 96000


def check_toml_and_json() -> None:
    for path in sorted(ROOT.rglob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if path.name == "alex-organ.toml":
            assert data["schema"] == "alex.organ.manifest.v1"
            assert data["organ"]["id"] == "alex-hands"
    for path in sorted(ROOT.rglob("*.json")):
        json.loads(path.read_text(encoding="utf-8"))


def check_required_files() -> None:
    required = [
        ".gitignore",
        "README.md",
        "SOUL.md",
        "identity.json",
        "alex-organ.toml",
        "voice/voice.json",
        ".alex/alex.lock",
        ".alex/models.toml",
        ".alex/pipeline.toml",
        ".alex/dataguard.toml",
        ".alex/memory.toml",
        ".alex/tool-catalog.toml",
        ".alex/prompts/action-system.md",
        ".alex/prompts/surface-routing.md",
        ".alex/workflows/desktop_task.js",
        ".alex/workflows/osworld_mcp_batch.js",
        "docs/architecture/alex-hands-organism.contract.json",
    ]
    for rel in required:
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 0, f"missing or empty: {rel}"


def main() -> int:
    check_required_files()
    check_identity()
    check_voice()
    check_toml_and_json()
    print("PASS: automagik-si/alex-hands specialist validation (alex.identity.v1 + alex.organ.manifest.v1)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
