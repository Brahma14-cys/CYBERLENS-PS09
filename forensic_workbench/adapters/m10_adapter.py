"""Bridge adapter connecting PS-09 Forensic Workbench sessions, evidence, M7/M8 results, and M10."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from forensic_workbench.backend.config import WORKSPACE_DIR
from forensic_workbench.backend.results_store import list_results
from forensic_workbench.backend.state import load_state
from m10_standalone.pipeline.runner import M10PipelineRunner
from m10_standalone.registry.case_store import M10CaseStore


M10_WB_WORKSPACE = WORKSPACE_DIR / "m10_workbench"
_STORE: Optional[M10CaseStore] = None
_RUNNER: Optional[M10PipelineRunner] = None


def get_workbench_m10_store() -> M10CaseStore:
    global _STORE
    if _STORE is None:
        _STORE = M10CaseStore(M10_WB_WORKSPACE / "m10_cases.db")
    return _STORE


def get_workbench_m10_runner() -> M10PipelineRunner:
    global _RUNNER
    if _RUNNER is None:
        _RUNNER = M10PipelineRunner(store=get_workbench_m10_store(), workspace_dir=M10_WB_WORKSPACE)
    return _RUNNER


def sync_workbench_session_to_m10(session_id: str) -> Dict[str, Any]:
    """Ensure every session has a corresponding M10 case & auto-discovered camera links for imported videos."""
    sess = load_state().get("sessions", {}).get(session_id)
    if not sess:
        raise KeyError(f"Workbench session '{session_id}' not found.")

    store = get_workbench_m10_store()
    case = store.get_or_create_case(case_id=session_id, name=sess.get("session_name") or session_id)
    existing_recs = store.list_recordings(session_id)
    by_wb_eid = {r.workbench_evidence_id: r for r in existing_recs if r.workbench_evidence_id}
    by_path = {str(Path(r.file_path).resolve()): r for r in existing_recs}

    added_cameras: List[str] = []
    added_recordings: List[str] = []

    for idx, ev in enumerate(sess.get("evidence_items") or []):
        eid = ev.get("evidence_id")
        src = ev.get("source_path")
        if not src or not Path(src).is_file():
            continue
        resolved = str(Path(src).resolve())
        if (eid and eid in by_wb_eid) or resolved in by_path:
            continue

        cam_id = f"cam_wb_{eid or idx}"
        cam_name = f"Camera {idx + 1}: {ev.get('filename') or eid}"
        store.add_camera(
            case_id=session_id,
            camera_id=cam_id,
            name=cam_name,
            location_label="Imported Evidence",
            notes=f"Auto-linked from Workbench evidence {eid}",
        )
        rec = store.add_recording(
            case_id=session_id,
            camera_id=cam_id,
            file_path=resolved,
            recording_id=f"rec_wb_{eid}",
            source_artifact_tier="lead" if "lead" in str(ev.get("provenance_classification", "")).lower() else "evidentiary",
            workbench_evidence_id=eid,
            known_sha256=ev.get("sha256"),
        )
        added_cameras.append(cam_id)
        added_recordings.append(rec.recording_id)

    return {
        "case": case.model_dump(),
        "added_cameras": added_cameras,
        "added_recordings": added_recordings,
        "cameras": [c.model_dump() for c in store.list_cameras(session_id)],
        "recordings": [r.model_dump(exclude={"pts_timestamps_s"}) for r in store.list_recordings(session_id)],
    }


def collect_precomputed_m7_m8_for_case(session_id: str) -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Reuse already-computed M7/M8 results persisted in workbench_results.db whenever present."""
    store = get_workbench_m10_store()
    recordings = store.list_recordings(session_id)
    pre_m7: Dict[str, Dict[str, Any]] = {}
    pre_m8: Dict[str, Dict[str, Any]] = {}

    for rec in recordings:
        eid = rec.workbench_evidence_id
        if not eid:
            continue
        m7_rows = [r for r in list_results(session_id=session_id, evidence_id=eid, operation="m7_analyze") if r.get("status") in ("COMPLETED", "SUCCEEDED")]
        if m7_rows:
            payload = m7_rows[0].get("payload") or {}
            # M7 payloads inside results_store keep full `tracks` or `m7_result`
            m7_inner = payload.get("m7_result") or payload
            if m7_inner.get("tracks"):
                pre_m7[rec.recording_id] = m7_inner

        m8_rows = [r for r in list_results(session_id=session_id, evidence_id=eid, operation="m8_alpr") if r.get("status") in ("COMPLETED", "SUCCEEDED")]
        if m8_rows:
            payload8 = m8_rows[0].get("payload") or {}
            m8_inner = payload8.get("m8_result") or payload8
            if m8_inner.get("observations"):
                pre_m8[rec.recording_id] = m8_inner

    return pre_m7, pre_m8
