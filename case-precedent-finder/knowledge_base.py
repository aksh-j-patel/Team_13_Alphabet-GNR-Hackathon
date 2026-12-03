KNOWLEDGE_REPOSITORIES = {
    "active_cases": [
        {
            "id": "CASE-9088",
            "title": "Batch sync hanging at 80% post-upgrade to v4.2",
            "status": "Open - Investigating",
            "opened_ago": "2 hours ago",
            "assigned_tsr": "Priya Nair (@pnair)",
            "component": "Gateway",
            "version": "v4.2",
            "description": "Customer upgraded gateway nodes to v4.2. Nightly batch jobs freeze at exactly 80% completion and throw GatewayTimeoutException. Host CPU/RAM utilization remains under 35%.",
            "linked_bug": "BUG-3312"
        },
        {
            "id": "CASE-9101",
            "title": "Intermittent OAuth token refresh failure on v4.2",
            "status": "Open",
            "opened_ago": "45 minutes ago",
            "assigned_tsr": "Marcus Vance (@mvance)",
            "component": "Auth-Service",
            "version": "v4.2",
            "description": "SSO logins fail with HTTP 401 after upgrading identity provider connector to v4.2.",
            "linked_bug": None
        }
    ],
    "known_bugs": [
        {
            "id": "BUG-3312",
            "title": "Connection pool exhaustion in v4.2 async batch worker under high latency",
            "status": "Fix in Progress (Target: v4.2.1)",
            "component": "Gateway",
            "affected_versions": ["v4.2"],
            "root_cause": "In v4.2, the async batch worker defaulted max_pool_connections to 16 without idle-reclaim timeout, causing silent thread starvation at ~80% payload flush when downstream latency exceeds 120ms.",
            "workaround_playbook": "PB-109"
        },
        {
            "id": "BUG-2904",
            "title": "CSV export serialization hangs on large datasets",
            "status": "Resolved in v4.1",
            "component": "Reporting-Engine",
            "affected_versions": ["v4.0", "v4.0.2"],
            "root_cause": "Unbounded memory buffer in legacy CSV serializer.",
            "workaround_playbook": "PB-084"
        }
    ],
    "playbooks": [
        {
            "id": "PB-109",
            "title": "Mitigating v4.2 Batch Worker Pool Exhaustion",
            "approval_status": "Official / Verified",
            "component": "Gateway",
            "applicable_versions": ["v4.2"],
            "steps": [
                "1. Verify pool saturation via CLI: `gw-admin metrics --component=batch-worker | grep active_conns` (confirm active_conns == 16/16).",
                "2. Edit `/etc/gateway/worker.yaml` and set `async_pool.max_connections: 64` and `async_pool.idle_timeout_ms: 5000`.",
                "3. Perform a rolling restart of gateway worker daemons: `systemctl reload gw-batch-worker`.",
                "4. Re-trigger failed batch job and monitor progress past the 80% checkpoint."
            ]
        },
        {
            "id": "PB-084",
            "title": "Legacy v4.0 Gateway Memory & Export Flush Workaround",
            "approval_status": "Official (Legacy v4.0 Only)",
            "component": "Gateway",
            "applicable_versions": ["v4.0"],
            "steps": [
                "1. Set `-XX:+UseG1GC` in `/etc/gateway/jvm.options` (DO NOT apply to v4.2+ as runtime moved to Go)."
            ]
        },
        {
            "id": "PB-001",
            "title": "Baseline Diagnostic Bundle Collection for Novel Issues",
            "approval_status": "Official / General",
            "component": "All",
            "applicable_versions": ["All"],
            "steps": [
                "1. Run `gw-diag collect --full --since=24h` on affected nodes.",
                "2. Capture thread dumps during active stall: `kill -3 <pid>`.",
                "3. Attach diagnostic archive to an Engineering Escalation ticket."
            ]
        }
    ],
    "past_cases": [
        {
            "id": "CASE-8840",
            "title": "Gateway batch job stalls at 80% after v4.2 canary rollout",
            "resolution_status": "Confirmed Fix",
            "component": "Gateway",
            "version": "v4.2",
            "summary": "Customer hit 80% stall on v4.2 canary. Resolved immediately by applying PB-109 pool size increase.",
            "resolution": "Applied PB-109 (`max_connections: 64`). Batch completed in 4 minutes."
        },
        {
            "id": "CASE-7412",
            "title": "Nightly batch timeout on Gateway v4.0",
            "resolution_status": "Confirmed Fix (Outdated Version)",
            "component": "Gateway",
            "version": "v4.0",
            "summary": "Batch stalled on v4.0 due to JVM garbage collection pauses.",
            "resolution": "Applied PB-084 JVM flags. Note: Obsolete on v4.2."
        },
        {
            "id": "CASE-8102",
            "title": "Gateway sync slowness during maintenance",
            "resolution_status": "Unverified / Closed - No Customer Response",
            "component": "Gateway",
            "version": "v4.1",
            "summary": "TSR suggested disabling TLS inspection, customer never replied before auto-close.",
            "resolution": "Speculative workaround (unconfirmed)."
        }
    ]
}