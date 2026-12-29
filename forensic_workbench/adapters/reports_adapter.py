"""Read-only report reader and protected-baseline SHA-256 preservation verifier."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from forensic_workbench.backend.config import M4_REPORTS_DIR, PROJECT_ROOT, REPORTS_DIR, WORKBENCH_ROOT


_BASELINE_FILE = WORKBENCH_ROOT / "docs" / "PROTECTED_BASELINE_SHA256.json"
_CURRENT_OVERRIDES = WORKBENCH_ROOT / "docs" / "PROTECTED_BASELINE_CURRENT_OVERRIDES.json"
_CONCURRENT_M4_PREFIXES = (
    "m4_standalone/",
    "reports/m4_standalone/",
    "tests/m4_standalone/",
    "docs/m4/",
)


def list_verification_reports() -> List[Dict[str, Any]]:
    candidates: List[tuple[str, Path]] = [
        ("M1-M3 Security Acceptance", REPORTS_DIR / "M1_M2_M3_COMPREHENSIVE_SECURITY_ACCEPTANCE.md"),
        ("M1-M3 Remaining Gates", REPORTS_DIR / "M1_M2_M3_REMAINING_GATES.md"),
        ("B-06 Implementation Report", REPORTS_DIR / "B06_IMPLEMENTATION_REPORT.md"),
        ("B-06 Remaining Gaps", REPORTS_DIR / "B06_REMAINING_GAPS.md"),
        ("B-04 Audit Report", REPORTS_DIR / "B04_INDEPENDENT_AUDIT_REPORT.md"),
        ("M4 P0 Verification", M4_REPORTS_DIR / "M4_P0_VERIFICATION.md"),
        ("M4 P1 Verification", M4_REPORTS_DIR / "M4_P1_VERIFICATION.md"),
        ("M4 P2.5 Final Audit", M4_REPORTS_DIR / "P2_5_FINAL_AUDIT_v1_1.md"),
        ("M4 P3 Final Verification", M4_REPORTS_DIR / "M4_P3_VERIFICATION.md"),
        ("M4 P4 Verification", M4_REPORTS_DIR / "M4_P4_VERIFICATION.md"),
        ("M4 P5-P9 Windows Acceptance", M4_REPORTS_DIR / "M4_P5_P9_WINDOWS_ACCEPTANCE.md"),
        ("M4 P6 Recovery v2 Audit JSON", M4_REPORTS_DIR / "P6_RECOVERY_AUDIT_v2.json"),
        ("M4 P9 Proxy Segments v2 JSON", M4_REPORTS_DIR / "P9_WINDOWS_SEGMENTS_v2.json"),
        ("EXIT_GATES Baseline", PROJECT_ROOT / "EXIT_GATES.md"),
        ("Authoritative Verdict Precedence", PROJECT_ROOT / "docs" / "VERDICTS.md"),
    ]
    out = []
    for title, p in candidates:
        out.append({
            "title": title,
            "relative_path": str(p.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "exists": p.is_file(),
            "size_bytes": p.stat().st_size if p.is_file() else 0,
        })
    return out


def read_report_content(relative_path: str) -> Dict[str, Any]:
    target = (PROJECT_ROOT / relative_path).resolve()
    allowed_roots = [REPORTS_DIR.resolve(), (PROJECT_ROOT / "docs").resolve(), PROJECT_ROOT.resolve()]
    if target.parent != PROJECT_ROOT.resolve() and not any(r in target.parents for r in allowed_roots):
        raise ValueError("Path outside authorized report/doc locations")
    if not target.is_file():
        raise FileNotFoundError(f"Report not found: {relative_path}")
    text = target.read_text(encoding="utf-8", errors="replace")
    return {
        "relative_path": relative_path,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "size_bytes": target.stat().st_size,
        "content": text,
    }


def verify_protected_preservation() -> Dict[str, Any]:
    """Check today's pinned hashes while retaining the older baseline history."""
    if not _BASELINE_FILE.is_file():
        return {"baseline_exists": False, "intact": False, "error": "Baseline snapshot missing"}
    data = json.loads(_BASELINE_FILE.read_text(encoding="utf-8"))
    files = data.get("files", {})
    overrides = {}
    if _CURRENT_OVERRIDES.is_file():
        overrides = json.loads(_CURRENT_OVERRIDES.read_text(encoding="utf-8")).get("files", {})
    invalid_overrides = sorted(set(overrides) - {rel.replace("\\", "/") for rel in files})
    core_m0_m3_modified: List[str] = []
    historical_modified: List[str] = []
    concurrent_m4_modified: List[str] = []
    missing: List[str] = []

    for rel, meta in files.items():
        norm_rel = rel.replace("\\", "/")
        p = PROJECT_ROOT / norm_rel
        if not p.is_file():
            missing.append(norm_rel)
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest != meta["sha256"] and not norm_rel.startswith(_CONCURRENT_M4_PREFIXES):
            historical_modified.append(norm_rel)
        expected = overrides.get(norm_rel, meta)
        if digest != expected["sha256"] or ("size" in expected and p.stat().st_size != expected["size"]):
            if norm_rel.startswith(_CONCURRENT_M4_PREFIXES):
                concurrent_m4_modified.append(norm_rel)
            else:
                core_m0_m3_modified.append(norm_rel)

    return {
        "baseline_exists": True,
        "captured_utc": data.get("captured_utc"),
        "checked_count": len(files),
        "current_snapshot_override_count": len(overrides),
        "invalid_override_paths": invalid_overrides,
        "historical_modified_count": len(historical_modified),
        "historical_modified_files": historical_modified[:50],
        "modified_count": len(core_m0_m3_modified),
        "modified_files": core_m0_m3_modified[:50],
        "concurrent_external_m4_count": len(concurrent_m4_modified),
        "concurrent_external_m4_files": concurrent_m4_modified[:50],
        "missing_count": len(missing),
        "missing_files": missing[:50],
        "intact": len(core_m0_m3_modified) == 0 and len(missing) == 0 and not invalid_overrides,
    }
