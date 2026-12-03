"""Automated acceptance tests for Case Intelligence & Precedent Finder."""

from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_health_and_repositories():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert len(data["repositories"]) == 4
    assert data["total_records"] >= 12


def test_scenario_1_historical_bug_playbook_and_active_peer():
    """Acceptance Scenarios 1 & 2: 80% batch stall on v4.2 -> CASE-9088, BUG-3312, PB-109, CASE-8840."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9104",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs "
                "stall at 80% with a timeout warning, even though CPU and memory look normal."
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.2"
    assert b["is_novel_or_low_confidence"] is False
    assert b["has_active_peer_incident"] is True

    ids = [m["record_id"] for m in b["matches"]]
    assert "CASE-9088" in ids
    assert "BUG-3312" in ids
    assert "PB-109" in ids
    assert "CASE-8840" in ids

    # Verify top matches have high confidence and PB-109 steps are grounded
    pb109 = next(m for m in b["matches"] if m["record_id"] == "PB-109")
    assert pb109["confidence_score"] >= 80
    assert any("gw-admin metrics" in step for step in pb109["extracted_steps"])

    # Verify unverified CASE-8102 if returned is down-ranked below confirmed fixes
    case8840 = next(m for m in b["matches"] if m["record_id"] == "CASE-8840")
    if "CASE-8102" in ids:
        case8102 = next(m for m in b["matches"] if m["record_id"] == "CASE-8102")
        assert case8102["confidence_score"] < case8840["confidence_score"]


def test_scenario_2_version_drift_guardrail():
    """Acceptance Scenario 3a: v4.2 customer asking about v4.0 JVM G1GC flag."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9109",
            "severity": "Severity 3 (Medium)",
            "problem_statement": (
                "Our gateway nodes on v4.2 are experiencing slow batch exports. A colleague "
                "mentioned an old JVM G1GC flag fix from v4.0—should we apply that?"
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.2"
    assert b["has_version_drift_warning"] is True

    outdated = [m for m in b["matches"] if m["version_compatibility"] == "Version Mismatch / Outdated"]
    assert len(outdated) >= 1
    assert any(m["record_id"] in ("PB-084", "CASE-7412", "BUG-2811") for m in outdated)
    assert any("DO NOT" in step or "REJECT" in step for step in b["recommended_action_plan"])


def test_scenario_3_novel_issue_guardrail():
    """Acceptance Scenario 3b: v4.3-beta FIPS-140 ERR_KEM_HYBRID_UNSUPPORTED -> Novel fallback PB-001."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9115",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, "
                "webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
            ),
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Gateway"
    assert b["signals"]["version"] == "v4.3-beta"
    assert "ERR_KEM_HYBRID_UNSUPPORTED" in b["signals"]["error_signatures"]
    assert b["is_novel_or_low_confidence"] is True

    ids = [m["record_id"] for m in b["matches"]]
    assert "PB-001" in ids
    assert "BUG-3312" not in ids  # Must NOT falsely match v4.2 batch stall bug


def test_scenario_4_vocabulary_gap_reporting_export():
    """Vocabulary gap: plain-language 'Reports hang on export' maps to Reporting-Engine."""
    res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9118",
            "severity": "Severity 3 (Medium)",
            "problem_statement": "Reports hang on export after yesterday's update on Reporting-Engine v4.1.",
        },
    )
    assert res.status_code == 200
    b = res.json()
    assert b["signals"]["component"] == "Reporting-Engine"
    ids = [m["record_id"] for m in b["matches"]]
    assert "PB-092" in ids
    assert "CASE-8615" in ids


def test_feedback_loop_and_ui_serving():
    fb_res = client.post(
        "/api/feedback",
        json={
            "ticket_id": "CASE-9104",
            "record_id": "PB-109",
            "action": "helpful",
        },
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["record_id"] == "PB-109"

    logs = client.get("/api/feedback").json()
    assert len(logs) >= 1

    ui_res = client.get("/")
    assert ui_res.status_code == 200
    assert "Case Intelligence" in ui_res.text

    for asset in ("/styles.css", "/app.js", "/local_engine.js"):
        assert client.get(asset).status_code == 200


def test_live_knowledge_addition_and_retrieval():
    add_res = client.post(
        "/api/knowledge",
        json={
            "repo": "known_bugs",
            "id": "BUG-9901",
            "title": "Hybrid KEM TLS handshake drop under FIPS-140 on v4.3-beta",
            "component": "Gateway",
            "version": "v4.3-beta",
            "status": "Confirmed Engineering Bug",
            "summary": "ERR_KEM_HYBRID_UNSUPPORTED triggered when Ubuntu 24.04 FIPS-140 kernel rejects hybrid X25519MLKEM768.",
            "steps": ["Set tls.kem_mode: classic in /etc/gateway/tls.yaml"],
        },
    )
    assert add_res.status_code == 200
    triage_res = client.post(
        "/api/triage",
        json={
            "ticket_id": "CASE-9115",
            "severity": "Severity 2 (High)",
            "problem_statement": (
                "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, "
                "webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
            ),
        },
    )
    assert triage_res.status_code == 200
    ids = [m["record_id"] for m in triage_res.json()["matches"]]
    assert "BUG-9901" in ids


if __name__ == "__main__":
    test_health_and_repositories()
    test_scenario_1_historical_bug_playbook_and_active_peer()
    test_scenario_2_version_drift_guardrail()
    test_scenario_3_novel_issue_guardrail()
    test_scenario_4_vocabulary_gap_reporting_export()
    test_feedback_loop_and_ui_serving()
    test_live_knowledge_addition_and_retrieval()
    print("ALL 7 ACCEPTANCE TESTS PASSED!")
