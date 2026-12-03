import os
import streamlit as st
from triage_engine import run_triage_pipeline

# --- API key is read from the GEMINI_API_KEY environment variable (never commit keys) ---
EMBEDDED_GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

st.set_page_config(
    page_title="Case & Precedent Finder | TSR Triage Console",
    page_icon="🔍",
    layout="wide"
)

# --- Preset Scenarios for Quick Testing ---
PRESET_TICKETS = {
    "Scenario 1: v4.2 Gateway 80% Batch Stall (Active Peer + Bug + Playbook)": {
        "id": "CASE-9104",
        "severity": "Severity 2 (High)",
        "text": "Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning, even though CPU and memory look normal."
    },
    "Scenario 2: v4.0 Legacy Memory Issue vs. v4.2 Drift Check": {
        "id": "CASE-9109",
        "severity": "Severity 3 (Medium)",
        "text": "Our gateway nodes on v4.2 are experiencing slow batch exports. A colleague mentioned an old JVM G1GC flag fix from v4.0—should we apply that?"
    },
    "Scenario 3: Novel Edge Case (No Existing Bug / Guardrail Test)": {
        "id": "CASE-9115",
        "severity": "Severity 2 (High)",
        "text": "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
    }
}

# --- Sidebar: Configuration & TSR Feedback Log ---
with st.sidebar:
    st.header("⚙️ Triage Engine Config")
    
    # Automatically uses the embedded key above (or falls back to environment variables)
    default_key = EMBEDDED_GEMINI_API_KEY
    
    api_key_input = st.text_input(
        "Gemini API Key",
        value=default_key,
        type="password",
        help="Pre-populated from the GEMINI_API_KEY environment variable"
    )

    st.divider()
    st.subheader("🧪 Load Test Scenario")
    selected_preset = st.selectbox("Choose a sample ticket:", list(PRESET_TICKETS.keys()))

    st.divider()
    st.subheader("📋 TSR Feedback Audit Log")
    if "feedback_log" not in st.session_state:
        st.session_state.feedback_log = []

    if st.session_state.feedback_log:
        for entry in reversed(st.session_state.feedback_log[-5:]):
            st.caption(f"• {entry}")
    else:
        st.caption("No triage actions logged in this session yet.")

# --- Main Workspace Header ---
st.title("🔍 Case & Precedent Finder Assistant")
st.markdown(
    "Automated cross-repository triage across **Active Peer Cases**, **Known Bugs**, "
    "**Official Playbooks**, and **Past Resolved Cases**."
)

# --- Intake Panel ---
preset_data = PRESET_TICKETS[selected_preset]

with st.container(border=True):
    st.subheader("1. New-Case Intake & Signal Refinement")
    col1, col2, col3, col4 = st.columns([1.2, 1.3, 1.2, 1.2])
    with col1:
        ticket_id = st.text_input("Ticket ID", value=preset_data["id"])
    with col2:
        severity = st.selectbox(
            "Severity",
            ["Severity 1 (Critical)", "Severity 2 (High)", "Severity 3 (Medium)"],
            index=1 if "2" in preset_data["severity"] else 2
        )
    with col3:
        override_component = st.text_input("Component Override (Optional)", placeholder="e.g., Gateway")
    with col4:
        override_version = st.text_input("Version Override (Optional)", placeholder="e.g., v4.2")

    problem_statement = st.text_area(
        "Customer Problem Statement",
        value=preset_data["text"],
        height=100
    )

    analyze_btn = st.button("🚀 Run Multi-Source Precedent Triage", type="primary", use_container_width=True)

# --- Execution & Results Display ---
if analyze_btn:
    with st.spinner("Extracting diagnostic signals & searching across 4 support repositories..."):
        try:
            briefing = run_triage_pipeline(
                ticket_id=ticket_id,
                severity=severity,
                problem_statement=problem_statement,
                override_component=override_component.strip() or None,
                override_version=override_version.strip() or None,
                api_key=api_key_input.strip()
            )
            st.session_state.current_briefing = briefing
            st.session_state.current_ticket = ticket_id
        except Exception as e:
            st.error(f"Triage Pipeline Error: {e}")

if "current_briefing" in st.session_state:
    briefing = st.session_state.current_briefing
    active_ticket = st.session_state.current_ticket

    st.divider()

    # Alert Banner for Novel Issues vs. Active Emerging Patterns
    if briefing.is_novel_or_low_confidence:
        st.warning(
            "⚠️ **Novel / Low-Confidence Issue Detected:** No exact bug or verified resolution exists "
            "for this configuration. Follow diagnostic data-collection steps below before escalating."
        )
    else:
        st.info(f"**Executive Triage Briefing ({active_ticket}):** {briefing.executive_triage_summary}")

    # Extracted Diagnostic Signals Strip
    st.subheader("2. Extracted Diagnostic Signals")
    s_col1, s_col2, s_col3, s_col4 = st.columns(4)
    s_col1.metric("Component", briefing.signals.component)
    s_col2.metric("Detected Version", briefing.signals.version)
    s_col3.info(f"**Symptoms:** {', '.join(briefing.signals.symptoms)}")
    s_col4.info(f"**Environment:** {briefing.signals.environment_context}")

    # Two-Column Layout: Left = Categorized Precedents, Right = Grounded Action Plan
    left_col, right_col = st.columns([1.45, 1])

    with left_col:
        st.subheader("3. Ranked Cross-Repository Precedents")
        categories = [
            ("Active Current Case", "🔴 Active Peer Cases (Live Patterns)"),
            ("Known Bug", "🐞 Known Engineering Bugs"),
            ("Recommended Playbook", "📘 Official Troubleshooting Playbooks"),
            ("Past Resolved Case", "🗂️ Past Resolved Cases")
        ]

        for cat_key, cat_label in categories:
            cat_matches = [m for m in briefing.matches if m.category == cat_key]
            st.markdown(f"#### {cat_label} ({len(cat_matches)})")
            if not cat_matches:
                st.caption("No relevant matches found in this repository.")
                continue

            for match in cat_matches:
                header = (
                    f"**[{match.record_id}]** {match.title} — "
                    f"Confidence: **{match.confidence_score}%** | `{match.version_compatibility}`"
                )
                with st.expander(header, expanded=(match.confidence_score >= 75)):
                    st.markdown(f"**Status / Trust Badge:** `{match.verification_badge}`")
                    st.markdown(f"**Why This Matched:** {match.why_it_matched}")

                    if match.watch_outs:
                        st.warning(f"**Watch Out:** {match.watch_outs}")

                    if match.extracted_steps:
                        st.markdown("**Grounded Steps / Details:**")
                        for step in match.extracted_steps:
                            st.code(step, language="text")

                    # TSR Feedback & Escalation Loop
                    fb1, fb2 = st.columns(2)
                    if fb1.button(f"👍 Confirmed Helpful ({match.record_id})", key=f"help_{match.record_id}"):
                        st.session_state.feedback_log.append(
                            f"[{active_ticket}] Marked {match.record_id} as Helpful"
                        )
                        st.toast(f"Logged {match.record_id} as Confirmed Helpful!")
                    if fb2.button(f"🔗 Link Duplicate / Escalate ({match.record_id})", key=f"link_{match.record_id}"):
                        st.session_state.feedback_log.append(
                            f"[{active_ticket}] Linked to {match.record_id}"
                        )
                        st.toast(f"Linked {active_ticket} to {match.record_id}!")

    with right_col:
        st.subheader("4. Recommended TSR Action Plan")
        with st.container(border=True):
            for idx, step in enumerate(briefing.recommended_action_plan, start=1):
                st.markdown(f"**Step {idx}:** {step}")

            st.divider()
            if st.button("🚩 Flag Knowledge Gap (Request New Bug/Playbook)", use_container_width=True):
                st.session_state.feedback_log.append(
                    f"[{active_ticket}] Flagged documentation/bug gap for Engineering"
                )
                st.toast("Knowledge gap flagged for Support Ops & Engineering!")