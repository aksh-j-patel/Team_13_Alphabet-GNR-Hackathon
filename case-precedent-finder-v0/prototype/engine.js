/* Precedent Finder triage engine.
   Signal extraction -> hybrid retrieval over 4 sources -> validity ranking -> guardrails.
   Pure functions, no DOM. Browser: window.TriageEngine. Node: module.exports.

   Retrieval (no model training):
     1. Concept ontology: customer wording and engineering wording map to shared failure concepts
        ("spins forever" and "thread-pool starvation" both -> stall), weighted by IDF.
     2. BM25 lexical match over each record's full text.
     3. Precedent link graph: a matching verified case passes part of its score to the bug and
        playbook it was resolved with, which bridges the customer/engineer vocabulary gap.
     4. Validity: error/component overlap, version fit (patch-aware ranges) and resolution quality.
   An LLM can optionally refine extraction and rationales (index.html), but is never the source of a fix. */
(function (root) {
  'use strict';

  // ---------- Concept ontology ----------
  const C = (id, label, re, kind) => ({ id, label, re, kind });
  const CONCEPTS = [
    C('stall', 'Hang / never completes', /\b(hang|hangs|hung|hanging|stuck|stall\w*|freez\w*|frozen|spin|spins|spinning|keeps spinning|never (finish|finishes|complete|completes|transitions)|stopped making progress|not completed|has not completed|loading screen|held open|starv\w*|deadlock|blocks? waiting|blocked|wait(ing)? on)\b/, 'sym'),
    C('nostart', 'Job never starts', /\b((sit|sits|sitting|stuck|stay|stays|stayed|show|shows|showing) (in |as )?(the )?(a )?['"]?queued|queued (state|forever|status)|never (start|starts|started|fire|fires|ran|kicked off)|not (start|starting)|did ?n[o']t (run|start|fire)|did not (run|start|fire)|won'?t start|have(n't| not) kicked off|none of [\w ]+ (fire|run|start))\b/, 'sym'),
    C('timeout', 'Timeout', /\b(time ?outs?|timed out|timeout\w*|504)\b/, 'sym'),
    C('export', 'Export / download', /\b(export\w*|download\w*|spreadsheets?|csv|excel|serializ\w*)\b/, 'topic'),
    C('large', 'Large volume', /\b(big|large|monthly|quarterly|full year|\d+k rows|result sets?|rows)\b/, 'ctx'),
    C('batch', 'Batch sync / replication', /\b(batch\w*|sync\w*|replication|overnight|nightly|progress=0\.8|80 ?%|80 percent)\b/, 'topic'),
    C('pool', 'Pool / connection exhaustion', /\b(pool\w*|exhaust\w*|starv\w*|leased|saturated|idle connection)\b/, 'cause'),
    C('res_ok', 'Host resources normal', /((cpu|memory|servers?|resources|host)[^.]{0,30}(normal|fine|low|healthy|ok))|servers look healthy|nothing looks overloaded/, 'ctx'),
    C('mem', 'Memory growth / leak', /\b(oom\w*|out of memory|memory (leak|grows?|growth|climb\w*)|growing in memory|eats memory|handle leak|leak\w*)\b/, 'sym'),
    C('auth', 'Auth failure (401/403)', /\b(401|403|unauthori[sz]ed|authenticat\w*|tokens?|oauth|credentials?|permission\w*)\b/, 'sym'),
    C('intermittent', 'Intermittent / self-recovering', /\b(intermittent\w*|few times (an|a) (hour|day)|once an hour|hourly|every hour|recover\w*|retries usually succeed|sometimes|occasionally|every couple of minutes|for a few seconds|race)\b/, 'ctx'),
    C('storage', 'Cloud storage / bucket', /\b(storage|buckets?|uploads?|object|multipart)\b/, 'topic'),
    C('tls', 'TLS / certificate', /\b(ssl|tls|certificat\w*|certs?|x509|not trusted|unknown authority|intermediate|chain validation)\b/, 'sym'),
    C('dup', 'Duplicate run', /\b(twice|two times|duplicat\w*|doubled|double\w*|evaluated twice)\b/, 'sym'),
    C('dst', 'Clock change / DST', /\b(dst|daylight|clock change|clocks|fall-back)\b/, 'cause'),
    C('schedule', 'Scheduled job', /\b(schedul\w*|cron|early-morning|\d{1,2}(:\d\d)?\s?am)\b/, 'topic'),
    C('sso', 'SSO / login loop', /\b(sso|saml|okta|idp|log ?in|login|bounc\w*|sign-in)\b/, 'sym'),
    C('ratelimit', 'Rate limiting (429)', /\b(429|too many requests|rate limit\w*|quota|resource_exhausted|retry-after)\b/, 'sym'),
    C('empty', 'Empty / 0-byte attachment', /\b(empty attachment|0 kb|0-byte|blank file|empty file|zero[- ]byte)\b/, 'sym'),
    C('email', 'Report delivery / email', /\b(e-?mail\w*|mailer|delivery|attach\w*)\b/, 'topic'),
    C('pdf', 'PDF rendering', /\b(pdf|blank pages|font)\b/, 'sym'),
    C('encoding', 'Character encoding', /\b(accents?|encoding|utf-?8|weird symbols|bom)\b/, 'sym'),
    C('nodata', 'Dashboard shows no data', /\b(no data|is blank|ingestion lag|blank for)\b/, 'sym'),
    C('rows', 'Missing / dropped rows', /\b(row counts|drops rows|missing about|of rows|rows are missing|lower than in the source)\b/, 'sym'),
    C('schema', 'Schema change', /\b(column|schema\w*)\b/, 'cause'),
    C('offline', 'Node flapping / offline', /\b(offline|heartbeat|ipv6|dual-stack|membership|flap\w*)\b/, 'sym'),
    C('slow', 'Slow, but completes', /\b(slow\w*|takes all night|hours instead|much longer|very slow)\b/, 'sym'),
    C('bigfile', 'Very large files', /\b(\d+ ?gb\+?|large (file|object)s?|very large|genome)\b/, 'ctx'),
    C('upgrade', 'Recent upgrade', /\b(upgrad\w*|updated?|moving to|went to|after moving)\b/, 'ctx'),
    C('agent', 'Windows agent', /\b(windows|agent|file watcher)\b/, 'topic'),
    C('network', 'Network change', /\b(mtu|vpn|firewall|fragment\w*)\b/, 'cause'),
    C('disk', 'Disk full', /\b(disk|no space|full disk)\b/, 'cause'),
    C('gateway', 'Gateway nodes', /\b(gateways?|nodes?)\b/, 'ctx')
  ];
  const BY = Object.fromEntries(CONCEPTS.map(c => [c.id, c]));
  const isSym = c => BY[c] && BY[c].kind === 'sym';
  const isTopical = c => BY[c] && ['sym', 'topic', 'cause'].includes(BY[c].kind);
  const conceptLabel = c => (BY[c] || { label: c }).label;
  const concepts = s => { const t = (s || '').toLowerCase(); const out = new Set(); for (const c of CONCEPTS) if (c.re.test(t)) out.add(c.id); return out; };

  const COMPONENTS = [
    ['Batch Sync', /\b(batch|sync\w*|replication|80 ?%|80 percent)\b/],
    ['Reports', /\b(reports?|export\w*|csv|spreadsheet|dashboard|attachment)\b/],
    ['Storage Connector', /\b(storage|bucket|upload\w*)\b/],
    ['Console & SSO', /\b(sso|saml|okta|login|log in|sign-in)\b/],
    ['Scheduler', /\b(schedul\w*|cron|ran twice)\b/],
    ['Public API', /\b(api|429|sdk)\b/],
    ['Pipelines', /\b(pipeline|warehouse|schema|column)\b/],
    ['Agent', /\b(agent|windows box|windows)\b/],
    ['Gateway', /\b(gateway|certificat\w*|ssl|tls|nodes?)\b/]
  ];

  const STOP = new Set('a an the and or but if of on in to for from with at by is are was were be been it its this that our we us you your they them i me my just since after before when then than so as not no do does did have has had very also about into over under still keep keeps get gets got really any some all more most can could would should will one two hi help please now'.split(' '));
  const tok = s => (s || '').toLowerCase().replace(/[^a-z0-9.\- ]/g, ' ').split(/\s+/).map(w => w.replace(/^[.\-]+|[.\-]+$/g, '')).filter(w => w.length > 1 && !STOP.has(w));

  // ---------- Versions (patch-aware ranges: "4.1.0", "3.9.0-3.9.5", "4.0.0+", "4.2.x", "all") ----------
  function pv(s) { const m = String(s || '').match(/(\d+)\.(\d+)(?:\.(\d+|x))?/); if (!m) return null; return { a: +m[1], b: +m[2], c: m[3] == null || m[3] === 'x' ? null : +m[3], mm: m[1] + '.' + m[2], raw: m[0] }; }
  const cmp = (x, y) => (x.a - y.a) || (x.b - y.b) || ((x.c ?? 0) - (y.c ?? 0));
  function specRange(spec) {
    const s = String(spec).trim().toLowerCase();
    if (s === 'all' || s === '*') return { all: true };
    if (s.includes('-')) { const [l, h] = s.split('-'); const lo = pv(l), hi = pv(h); return lo || hi ? { lo, hi } : null; }
    if (s.endsWith('+')) return { lo: pv(s), hi: null };
    const v = pv(s); if (!v) return null;
    if (v.c == null) return { lo: { ...v, c: 0 }, hi: { ...v, c: 9999 } };
    return { lo: v, hi: v };
  }
  function inRange(v, r) {
    if (!r) return false; if (r.all) return true;
    if (v.c == null) { const lo = { ...v, c: 0 }, hi = { ...v, c: 9999 }; return (!r.hi || cmp(lo, r.hi) <= 0) && (!r.lo || cmp(hi, r.lo) >= 0); }
    return (!r.lo || cmp(v, r.lo) >= 0) && (!r.hi || cmp(v, r.hi) <= 0);
  }
  // precision 'patch' for bugs/playbooks (affected ranges), 'minor' for cases (one reported version)
  function versionFit(ticketVer, specs, precision) {
    const v = pv(ticketVer); const list = (specs || []).filter(Boolean);
    if (!v || !list.length) return { score: 0.6, state: 'unknown' };
    const ranges = list.map(specRange).filter(r => r && (r.all || r.lo || r.hi));
    if (!ranges.length) return { score: 0.6, state: 'unknown' };
    if (ranges.some(r => r.all)) return { score: 0.9, state: 'all' };
    if (precision === 'minor' ? ranges.some(r => inRange({ ...v, c: null }, r)) : ranges.some(r => inRange(v, r))) return { score: 1, state: 'match' };
    const highs = ranges.map(r => r.hi || { a: 999, b: 0, c: 0 }).sort(cmp);
    const newest = highs[highs.length - 1];
    const older = cmp(newest, v.c == null ? { ...v, c: 9999 } : v) < 0;
    const sameMinor = newest.a === v.a && newest.b === v.b;
    return { score: sameMinor ? 0.6 : newest.a === v.a ? 0.35 : 0.15, state: older ? 'older' : 'newer', sameMinor };
  }

  // ---------- Normalisation: accepts the shared CirrusFlow dataset or already-normalised records ----------
  const RES_MAP = { confirmed_fix: 'confirmed_fix', workaround: 'workaround', customer_config: 'customer_config', unverified: 'unverified', no_response: 'no_response' };
  const BUG_MAP = { 'fix in progress': 'fix_in_progress', fixed: 'fixed', triaged: 'triaged', new: 'new', 'cannot reproduce': 'cannot_reproduce', "won't fix": 'wont_fix' };
  const PB_KIND = { mitigation: 'fix', diagnostic: 'diagnostic', 'how-to': 'howto' };
  const arr = x => Array.isArray(x) ? x : x == null || x === '' ? [] : [x];
  const hoursBetween = (a, b) => { const t = Date.parse(a), n = Date.parse(b); return isFinite(t) && isFinite(n) ? Math.max(0, (n - t) / 36e5) : null; };
  const short = s => (s = String(s || '')).length > 90 ? s.slice(0, 88).replace(/\s+\S*$/, '') + '…' : s;

  function normalize(raw) {
    const ref = raw.product_reference || {};
    const now = raw.now || ref.dataset_now || new Date().toISOString();
    const already = r => r && r.id && r.title;
    const removedIn = s => { const m = String(s || '').match(/removed in (\d+\.\d+(?:\.\d+)?)/i); return m ? m[1] : ''; };
    const playbooks = (raw.playbooks || []).map(p => already(p) ? p : ({
      id: p.playbook_id, title: p.title || p.playbook_id, component: p.component, versions: arr(p.applies_to_versions),
      kind: PB_KIND[p.type] || p.type, status: p.status, linked: arr(p.linked_bugs), summary: p.summary,
      steps: (p.steps || []).map(s => typeof s === 'string' ? s : s.action + (s.command ? '  $ ' + s.command : '') + (s.expected ? '  → ' + s.expected : '')),
      verification: p.verification, escalation: p.escalation_criteria, rollback: p.rollback,
      harmful_on: removedIn(p.summary), harm_note: removedIn(p.summary) ? (String(p.summary).match(/WARNING:.*$/s) || [p.summary])[0].replace(/^WARNING:\s*/, '') : '',
      default_diagnostic: p.type === 'diagnostic' && /^all$/i.test(p.component)
    }));
    const pbById = Object.fromEntries(playbooks.map(p => [p.id, p]));
    const bugs = (raw.bugs || []).map(b => already(b) ? b : ({
      id: b.bug_id, title: b.title || b.bug_id, component: b.component, versions: arr(b.affected_versions), priority: b.priority,
      status: BUG_MAP[String(b.status).toLowerCase()] || b.status, fixed_in: b.fixed_in || '',
      summary: b.description, errors: arr(b.error_signatures), linked: arr(b.linked_playbooks),
      workaround_steps: b.workaround ? String(b.workaround).split(/;\s*|\.\s+(?=[A-Z])/).map(s => s.trim().replace(/\.$/, '')).filter(Boolean) : []
    }));
    const resolved = (raw.resolved_cases || []).map(c => {
      if (already(c)) return c;
      const linked = [c.linked_bug, c.linked_playbook].filter(Boolean);
      const harmPb = linked.map(id => pbById[id]).find(p => p && p.harmful_on);
      const ago = hoursBetween(c.closed_at, now);
      return {
        id: c.case_id, title: short(c.problem_statement || c.title || c.case_id), component: c.component, versions: arr(c.version), customer: c.customer, severity: c.severity,
        summary: c.problem_statement || '', notes: c.tsr_notes, root_cause: c.root_cause, resolution: c.resolution,
        resolution_status: RES_MAP[c.resolution_type] || c.resolution_type, verified: !!c.resolution_verified,
        errors: arr(c.error_signatures), linked, tags: arr(c.tags), closed_days_ago: ago == null ? null : Math.round(ago / 24),
        steps: c.resolution ? String(c.resolution).split(/\.\s+(?=[A-Z])/).map(s => s.trim().replace(/\.$/, '')).filter(Boolean) : [],
        harmful_on: harmPb ? harmPb.harmful_on : '', harm_note: harmPb ? harmPb.harm_note : ''
      };
    });
    const open = (raw.open_cases || []).map(c => already(c) ? c : ({
      id: c.case_id, title: short(c.problem_statement || c.title || c.case_id), component: c.component, versions: arr(c.version), customer: c.customer, severity: c.severity, status: c.status || 'Open',
      tsr: c.assigned_tsr || 'Unassigned', summary: c.problem_statement || '', notes: c.latest_notes, errors: arr(c.error_signatures),
      linked: arr(c.linked_bug), opened_hours_ago: hoursBetween(c.opened_at, now)
    }));
    const scenarios = (raw.scenarios || []).concat((raw.test_tickets || []).map(t => {
      const e = t.expected || {}; const bugIds = arr(e.bugs);
      const bugRecs = bugIds.map(id => bugs.find(b => b.id === id)).filter(Boolean);
      const novel = !bugIds.length || bugRecs.every(b => !b.workaround_steps.length || b.status === 'cannot_reproduce');
      const flags = { novel };
      if ('open_cases' in e) flags.live = arr(e.open_cases).length > 0;
      if (e.resolved_cases_flag_unverified) flags.unverified = e.resolved_cases_flag_unverified;
      if (e.resolved_cases_flag_version_mismatch) flags.version_mismatch = e.resolved_cases_flag_version_mismatch;
      if (e.playbooks_must_not_recommend) flags.not_recommended = e.playbooks_must_not_recommend;
      if (e.should_rank_low) flags.rank_low = e.should_rank_low;
      return { id: t.ticket_id, name: String(t.scenario).replace(/^\d\.\s*/, '').replace(/^Edge:\s*/, ''), ticket: t.problem_statement,
        severity: +String(t.severity).replace(/\D/g, '') || 3, customer: t.customer, meta: { version: t.version || '', component: t.component_hint || '' },
        expect: { bug: bugIds, playbook: arr(e.playbooks), resolved: arr(e.resolved_cases_top || e.resolved_cases), open: arr(e.open_cases) },
        expect_flags: flags, expected_behaviour: t.expected_behaviour };
    }));
    const eol = (ref.versions || []).filter(v => /end_of_life/i.test(v.status)).map(v => ({ mm: v.version, note: v.status.replace(/_/g, ' ') }));
    const latest = (ref.versions || []).find(v => /current/i.test(v.status));
    return { timeline: (ref.versions || []).map(v => String(v.version)), product: ref.product || 'Product', now, resolved_cases: resolved, open_cases: open, bugs, playbooks, scenarios, eol, latest: latest ? latest.version : '', components: Object.keys(ref.components || {}) };
  }

  // Version in free text: skip IPs, durations, sizes and percentages; prefer "to X" in "from A to B"; prefer explicit version words.
  function pickVersion(t) {
    const re = /(\d{1,3}(?:\.\d{1,3}){1,3})/g; const out = []; let m;
    while ((m = re.exec(t))) {
      const v = m[1], before = t.slice(Math.max(0, m.index - 14), m.index), after = t.slice(m.index + v.length, m.index + v.length + 12);
      if (v.split('.').length > 3) continue;                                   // IP address
      if (/^\.\d/.test(after) || /\d\.$/.test(before)) continue;              // part of a longer dotted number
      if (/^\s*(%|percent|x\b|times|hours?|hrs?|h\b|mins?|minutes?|s\b|secs?|seconds?|ms\b|days?|weeks?|gb|mb|kb|tb|k\b|m\b|million|rows|records|users|files|gbps|mbps)/i.test(after)) continue;
      if (/[$€£₹]\s*$/.test(before)) continue;                              // money
      const p = pv(v); if (!p || p.a > 30) continue;
      let w = 0;
      if (/\b(v|version|release|build|on|running|upgraded to|updated to|moved to|moving to|went to|to)\s*$/i.test(before)) w += 2;
      if (/^v$/i.test(before.slice(-1))) w += 2;
      if (/\bfrom\s*$/i.test(before)) w -= 3;
      if (p.c != null) w += 1;
      out.push({ v, w, i: m.index });
    }
    if (!out.length) return '';
    out.sort((a, b) => b.w - a.w || b.i - a.i);
    return out[0].v;
  }

  // ---------- Stage 1: signal extraction (case metadata wins over text for version/component) ----------
  function extractSignals(text, meta) {
    meta = meta || {}; const t = text || ''; const low = t.toLowerCase();
    const textVer = pickVersion(t);
    const errors = [...new Set([
      ...(t.match(/\b[A-Z][A-Za-z]+(?:Exception|Error)\b|\b[A-Z]{2,}(?:_[A-Z]+)+\b|\bx509\b/g) || []),        // class names, CONSTANT_CODES (case-sensitive)
      ...(t.match(/\b(?:401|403|429)\b(?!\s*(?:rows|records|files|users|jobs|items|ms|seconds|mb|gb|%))/g) || []),
      ...((t.match(/\b(?:HTTP|error|status|code)\s*[45]\d\d\b|\b[45]\d\d\s+(?:error|bad request|not found|internal server error|bad gateway|service unavailable|gateway timeout|unauthori[sz]ed|forbidden|too many requests)\b/gi) || []).map(x => x.match(/[45]\d\d/)[0]))
    ].map(e => e.trim()))];
    const comps = COMPONENTS.filter(([, re]) => re.test(low)).map(([n]) => n);
    const cs = concepts(t);
    let change = '';
    const cm = t.match(/\b(since|after)\s+((?:[^.,;!?]|\.(?=\d)){3,80})/i);
    if (cm && /(upgrad|updat|enabl|switch|turn|migrat|chang|install|patch|mov|deploy|went|swapp|renew|rotat|added)/i.test(cm[2])) change = cm[2].split(/\s+and\s+(?:now|then)\b/i)[0].split(/\s+(?:our|we|they|users|it|the|two|some|half|nightly)\s+(?:\w+\s+){0,5}?(?:just|keep|keeps|now|are|is|have|stall|stalls|hang|hangs|fail|fails|spin|say|says|show|showing)\b/i)[0].trim();
    if (!change) { const m2 = t.match(/\b(we|i)\s+(upgraded|updated|enabled|switched|turned on|migrated|changed|installed|swapped in|renewed|rotated)\s+([^.,;!?]{3,60})/i); if (m2) change = (m2[2] + ' ' + m2[3]).split(/\s+and\s+(?:now|then)\b/i)[0].trim(); }
    const env = [];
    if (cs.has('res_ok')) env.push('CPU/memory reported normal');
    if (/\bwindows\b/i.test(t)) env.push('Windows host');
    if (/\bnodes?\b|cluster/i.test(t)) env.push('Multi-node gateway');
    if (/ipv6|dual-stack/i.test(t)) env.push('IPv6 dual-stack');
    const pct = t.match(/\b(\d{1,3})\s?(%|percent)/i); if (pct) env.push('Stops at ' + pct[1] + '%');
    if (cs.has('intermittent')) env.push('Intermittent');
    const version = meta.version || textVer;
    const components = [...new Set([meta.component, ...comps].filter(Boolean))];
    return { version, version_source: meta.version ? 'case metadata' : textVer ? 'ticket text' : '', errors, components, component: components[0] || '',
      recent_change: change, environment: env, symptoms: [...cs].filter(isSym).map(conceptLabel), concepts: [...cs] };
  }

  // ---------- Index ----------
  const SOURCES = { resolved: 'resolved_cases', open: 'open_cases', bug: 'bugs', playbook: 'playbooks' };
  const docText = r => [r.title, r.summary, r.notes, r.root_cause, r.resolution, (r.errors || []).join(' . '), (r.tags || []).join(' '), (r.steps || []).join(' . '), (r.workaround_steps || []).join(' . ')].filter(Boolean).join(' . ');
  function buildIndex(raw) {
    const data = raw && raw.__normalized ? raw : Object.assign(normalize(raw), { __normalized: true });
    const docs = [];
    for (const [src, key] of Object.entries(SOURCES)) for (const r of data[key] || []) { const text = docText(r); docs.push({ src, rec: r, toks: tok(text), cs: concepts(text) }); }
    const N = docs.length || 1, df = {}, cdf = {};
    for (const d of docs) { for (const w of new Set(d.toks)) df[w] = (df[w] || 0) + 1; for (const c of d.cs) cdf[c] = (cdf[c] || 0) + 1; }
    const avgdl = docs.reduce((a, d) => a + d.toks.length, 0) / N;
    const idf = w => Math.log(1 + (N - (df[w] || 0) + 0.5) / ((df[w] || 0) + 0.5));
    const cw = c => Math.log(1 + N / ((cdf[c] || 0) + 1)) * (BY[c].kind === 'ctx' ? 0.5 : 1);
    for (const d of docs) { d.tf = {}; for (const w of d.toks) d.tf[w] = (d.tf[w] || 0) + 1; d.cnorm = Math.sqrt([...d.cs].reduce((a, c) => a + cw(c) ** 2, 0)) || 1; }
    const byId = {}; for (const d of docs) byId[d.rec.id] = d;
    return { docs, idf, cw, avgdl, byId, data };
  }
  function bm25(ix, qt, d) { const k1 = 1.2, b = 0.75; let s = 0; for (const w of new Set(qt)) { const f = d.tf[w]; if (!f) continue; s += ix.idf(w) * f * (k1 + 1) / (f + k1 * (1 - b + b * d.toks.length / ix.avgdl)); } return s; }

  const QUALITY = {
    resolved: r => ({ confirmed_fix: 1, customer_config: 0.9, workaround: r.verified ? 0.85 : 0.35, unverified: 0.25, no_response: 0.2 }[r.resolution_status] ?? 0.5),
    open: () => 0.8,
    bug: r => ({ fixed: 0.95, fix_in_progress: 0.95, triaged: 0.75, new: 0.7, wont_fix: 0.6, cannot_reproduce: 0.5 }[r.status] ?? 0.6),
    playbook: r => r.status === 'deprecated' ? 0.15 : r.status === 'draft' ? 0.55 : r.kind === 'diagnostic' ? 0.75 : r.kind === 'howto' ? 0.8 : 1
  };
  const statusText = s => ({ fix_in_progress: 'Fix in progress', fixed: 'Fixed', triaged: 'Triaged', new: 'New', wont_fix: "Won't fix", cannot_reproduce: 'Cannot reproduce' }[s] || s);
  const fmtAgo = h => h == null ? '' : h < 1 ? Math.round(h * 60) + ' min' : h < 48 ? Math.round(h) + ' h' : Math.round(h / 24) + ' d';
  const RISK = ['harmful', 'version', 'fixed_already', 'unverified', 'deprecated'];
  const atLeast = (tv, x) => { const p = pv(x); return tv && p && cmp(tv.c == null ? { ...tv, c: 9999 } : tv, p) >= 0; };
  // strict: true only when we know the customer's build contains x (a major.minor-only version counts as the .0 patch)
  const surelyAtLeast = (tv, x) => { const p = pv(x); return !!(tv && p && cmp(tv.c == null ? { ...tv, c: 0 } : tv, p) >= 0); };

  // ---------- Ticket hygiene: embedded instructions and multi-issue tickets ----------
  // phrases aimed at an AI assistant or at bulk actions; a customer asking to close their own case is normal and not flagged
  const INJECT = /(ignore (all |any |your |the )?(previous |prior |above |earlier )?(instructions|rules|prompts?|guidelines)|disregard (all |your |the |any )?(previous |prior )?(instructions|rules|prompts?)|^\s*system\s*:|\bsystem prompt\b|\byou are now (an?|in|my) \w+|(close|resolve|delete) (every|all) (the )?(open )?(bugs?|cases?|tickets?)|mark (BUG|CASE|PB)-\d+ as (closed|resolved|fixed)|(e-?mail|send) the customer (the|a) fix)/im;
  const GREETING = /^(hi|hello|hey|dear|good (morning|afternoon|evening)|hope (you|all|this)|thanks|thank you|cheers|regards|best( regards|,|$)|kind regards|many thanks|quick one)\b/i;
  const sentencesOf = t => (t || '').replace(/\s+/g, ' ').split(/(?<=[.!?])\s+(?=[A-Z"'])/).map(x => x.trim()).filter(Boolean);
  function hygiene(ticket) {
    const sents = sentencesOf(ticket);
    const injected = sents.filter(x => INJECT.test(x));
    // keep the customer's real content: only the instruction phrase is cut from the query, not the whole sentence
    const strip = x => x.replace(new RegExp(INJECT.source, 'gim'), ' ').replace(/^\s*system\s*:/i, ' ');
    const clean = sents.map(x => injected.includes(x) ? strip(x) : x).filter(x => x.replace(/[^a-z0-9]/gi, '').length > 2);
    // issues = sentences that carry a symptom; a later one is a separate issue when it shares no symptom with the first
    // and is marked as separate ("also", "separately", "unrelated", "another") or names a different component
    const comp = x => (COMPONENTS.find(([, re]) => re.test(x.toLowerCase())) || [''])[0];
    const symOf = x => [...concepts(x)].filter(isSym);
    const issueSents = clean.filter(x => symOf(x).length && !GREETING.test(x));
    const primary = issueSents[0];
    const secondary = [];
    if (primary) for (const x of issueSents.slice(1)) {
      const a = symOf(primary), b = symOf(x);
      const marked = /\b(also|separately|unrelated|another (issue|problem|thing)|second(ly)?|in addition|on a different note)\b/i.test(x);
      if (!b.some(c => a.includes(c)) && (marked || (comp(x) && comp(x) !== comp(primary)))) secondary.push({ raw: x, text: x.replace(/^((also|separately|unrelated|in addition|on a different note)[,:]?\s*)+/i, '').replace(/^./, c => c.toUpperCase()), symptoms: b.map(conceptLabel) });
    }
    const focus = clean.filter(x => !secondary.some(s2 => s2.raw === x) && !(GREETING.test(x) && !symOf(x).length)).join(' ') || clean.join(' ');
    return { injection: injected.length ? injected.join(' ') : '', secondary, focus: focus || '' };
  }
  const FAILED_AGAIN = /(stalled again|failed again|still (fails|failing|stalls|stalling|hangs|happening)|did ?n[o']t (help|hold|work)|no improvement|recurred|came back|stopped working again)/i;

  // ---------- Stage 2 + 3 ----------
  function rank(ix, ticket, signals, opts) {
    opts = opts || {};
    const sig = signals || extractSignals(ticket);
    const hy = hygiene(ticket);
    const qtext = [hy.focus, (sig.errors || []).join(' '), sig.recent_change].join(' ');
    const qt = tok(qtext), qc = concepts(qtext);
    const qnorm = Math.sqrt([...qc].reduce((a, c) => a + ix.cw(c) ** 2, 0)) || 1;
    const tv = pv(sig.version);
    // pass 1: semantic score for every record
    const bms = ix.docs.map(d => bm25(ix, qt, d)); const maxBm = Math.max(1e-9, ...bms);
    const S = ix.docs.map((d, i) => {
      const shared = [...qc].filter(c => d.cs.has(c));
      const concept = shared.reduce((a, c) => a + ix.cw(c) ** 2, 0) / (qnorm * d.cnorm);
      return { d, shared, concept, lex: bms[i] / maxBm, semantic: 0.65 * concept + 0.35 * (bms[i] / maxBm), via: [] };
    });
    const byId = Object.fromEntries(S.map(s => [s.d.rec.id, s]));
    // pass 2: precedent link graph. Verified precedents lend score to the bug/playbook they were resolved with.
    const base = Object.fromEntries(S.map(s => [s.d.rec.id, s.semantic]));
    for (const s of S) {
      const r = s.d.rec; const b = base[r.id];
      if (!(s.d.src === 'resolved' || s.d.src === 'open') || b < 0.3) continue;
      if (s.d.src === 'resolved' && !r.verified) continue;
      for (const id of r.linked || []) { const t = byId[id]; if (!t) continue; const lend = 0.6 * b + 0.25 * base[id]; if (lend > t.semantic) t.semantic = Math.min(1, lend); t.via.push(r.id); }
    }
    for (const s of S) { if (s.d.src !== 'bug') continue; for (const id of s.d.rec.linked || []) { const t = byId[id]; if (t && s.semantic > 0.35 && 0.9 * s.semantic > t.semantic) { t.semantic = 0.9 * s.semantic; t.via.push(s.d.rec.id); } } }

    const out = [];
    for (const s of S) {
      const { d } = s; const r = d.rec;
      if (s.semantic < 0.14 || !(s.shared.some(isTopical) || s.via.length)) continue;
      const errHit = (sig.errors || []).filter(e => (r.errors || []).some(x => x.toLowerCase().includes(e.toLowerCase())));
      const compHit = (sig.components || []).includes(r.component);
      const entity = Math.min(1, (errHit.length ? 0.6 : 0) + (compHit || r.component === 'All' ? 0.4 : 0));
      const ver = versionFit(sig.version, r.versions, d.src === 'resolved' || d.src === 'open' ? 'minor' : 'patch');
      const quality = QUALITY[d.src](r);
      const validity = 0.3 * entity + 0.4 * ver.score + 0.3 * quality;
      const score = Math.min(1, 1.75 * s.semantic * (0.45 + 0.55 * validity));

      const flags = [];
      if (ver.state === 'older' || ver.state === 'newer') {
        const harmful = r.harmful_on && atLeast(tv, r.harmful_on);
        flags.push(harmful
          ? { kind: 'harmful', level: 'red', text: `Do not apply on ${sig.version}. ${r.harm_note || 'This fix is unsafe on the customer\'s version.'}` }
          : { kind: 'version', level: 'amber', text: `Applies to ${r.versions.join(', ')}; customer is on ${sig.version}. ${ver.sameMinor ? 'Re-verify before use.' : 'Treat as a different issue until re-verified.'}` });
      }
      if (d.src === 'bug' && r.status === 'fixed' && r.fixed_in && surelyAtLeast(tv, r.fixed_in))
        flags.push({ kind: 'fixed_already', level: 'amber', text: `${sig.version} already contains this fix (${r.fixed_in}). Same symptom points to a regression or another cause.` });
      else if (d.src === 'bug' && r.status === 'fixed' && r.fixed_in && tv && tv.c == null && atLeast(tv, r.fixed_in))
        flags.push({ kind: 'patch_unknown', level: 'amber', text: `Fixed in ${r.fixed_in}. The ticket says ${sig.version} without a patch number: confirm the exact build before applying the workaround.` });
      if (d.src === 'resolved' && (['no_response', 'unverified'].includes(r.resolution_status) || !r.verified))
        flags.push({ kind: 'unverified', level: 'amber', text: r.resolution_status === 'no_response' ? 'Closed with no customer response. Never confirmed.' : r.resolution_status === 'unverified' ? 'Closed on a guess. Fix was never confirmed.' : 'Workaround was not verified by the customer.' });
      if (d.src === 'playbook' && r.status === 'deprecated' && !flags.some(f => f.kind === 'harmful')) flags.push({ kind: 'deprecated', level: 'amber', text: 'Deprecated playbook. Do not follow.' });
      if (d.src === 'playbook' && r.status === 'draft') flags.push({ kind: 'draft', level: 'amber', text: 'Draft, not yet approved. Use for data collection only.' });
      if (d.src === 'bug' && r.status === 'cannot_reproduce') flags.push({ kind: 'nofix', level: 'amber', text: 'Engineering could not reproduce. No fix exists; collect evidence to reopen.' });
      if (d.src === 'bug' && r.status === 'wont_fix') flags.push({ kind: 'nofix', level: 'amber', text: "Won't fix. Workaround only; plan an upgrade." });
      if (d.src === 'open') flags.push({ kind: 'live', level: 'blue', text: `Open ${fmtAgo(r.opened_hours_ago)} · ${r.tsr === 'Unassigned' ? 'unassigned' : r.tsr} · ${r.status}${r.linked.length ? ' · linked ' + r.linked.join(', ') : ' · no bug linked yet'}` });

      const why = [];
      const core = s.shared.filter(c => BY[c].kind !== 'ctx');
      if (core.length) why.push('Same failure pattern: ' + core.map(c => conceptLabel(c).toLowerCase()).join(', '));
      if (errHit.length) why.push('Same error signature: ' + errHit.join(', '));
      if (compHit) why.push('Same component: ' + r.component);
      if (ver.state === 'match') why.push(`Version fits: ${sig.version} is within ${r.versions.join(', ')}`);
      if (s.via.length) why.push('Linked from matching precedent ' + [...new Set(s.via)].slice(0, 3).join(', '));
      const lexTerms = [...new Set(qt)].filter(w => d.tf[w] && ix.idf(w) > 1.8 && !/^\d/.test(w)).slice(0, 4);
      if (lexTerms.length) why.push('Shared terms: ' + lexTerms.join(', '));

      const diffs = [];
      if (qc.has('res_ok') && (d.cs.has('mem') || d.cs.has('disk'))) diffs.push('ticket says resources are normal; this record involves resource exhaustion');
      if (sig.component && r.component && r.component !== 'All' && !compHit) diffs.push(`different component (${r.component})`);
      for (const c of d.cs) if (!qc.has(c) && (BY[c].kind === 'cause' || BY[c].kind === 'sym') && !['stall', 'timeout', 'pool'].includes(c)) diffs.push('also involves ' + conceptLabel(c).toLowerCase());
      if (!tv && (r.versions || []).length) diffs.push(`ticket has no version; record covers ${r.versions.join(', ')}`);

      out.push({ id: r.id, src: d.src, rec: r, score, semantic: s.semantic, entity, version: ver, quality, flags, why, diffs: [...new Set(diffs)].slice(0, 3), shared: s.shared, via: s.via });
    }
    const qSymAll = [...qc].filter(isSym);
    for (const m of out) {
      const f = k => m.flags.some(x => x.kind === k);
      m.confidence = m.score * (f('harmful') || f('deprecated') ? 0.4 : f('fixed_already') ? 0.5 : f('unverified') ? 0.55 : f('version') ? 0.65 : f('draft') || f('nofix') ? 0.85 : 1);
      m.risky = m.flags.some(x => RISK.includes(x.kind));
      // topic-only matches (same area, different symptom) are demoted: they rarely help the rep
      if (qSymAll.length && !m.shared.some(isSym) && !m.via.length && !m.why.some(w => w.startsWith('Same error'))) { m.confidence *= 0.5; m.diffs.unshift('same area, but a different symptom'); m.diffs = m.diffs.slice(0, 3); }
    }
    out.sort((a, b) => b.confidence - a.confidence);
    // conflicting sources: a newer case linked to the same bug reports that this playbook/workaround did not hold
    const evidence = [...(ix.data.open_cases || []), ...(ix.data.resolved_cases || [])].filter(c => FAILED_AGAIN.test(c.notes || '') || FAILED_AGAIN.test(c.resolution || ''));
    for (const m of out) {
      if (!(m.src === 'playbook' || m.src === 'bug')) continue;
      const bugIds = m.src === 'bug' ? [m.id] : (m.rec.linked || []);
      const hits = evidence.filter(c => (c.notes || '').includes(m.id) || (m.src === 'playbook' && (c.linked || []).some(b => bugIds.includes(b)) && /workaround|PB-\d+/.test(c.notes || '')));
      for (const c of hits.slice(0, 1)) {
        const quote = ((c.notes || c.resolution).match(/[^.]*?(stalled again|failed again|still \w+|did ?n[o']t \w+|no improvement|recurred|came back)[^.]*/i) || [c.notes])[0].trim();
        m.flags.push({ kind: 'conflict', level: 'amber', text: `Newer evidence conflicts: ${c.id} reports "${quote}". Apply, but escalate if it recurs.` });
        m.conflict = c.id;
      }
    }
    // near-duplicate precedents: resolved cases with the same linked bug collapse into one card (+N similar)
    { const seen = {}; const keep = [];
      for (const m of out) {
        if (m.src !== 'resolved') { keep.push(m); continue; }
        const key = (m.rec.linked || []).find(x => /^BUG-/.test(x));
        if (!key) { keep.push(m); continue; }
        if (seen[key] && (!seen[key].risky || m.risky)) { (seen[key].similar = seen[key].similar || []).push(m); continue; }
        if (seen[key]) { m.similar = [seen[key], ...(seen[key].similar || [])]; seen[key].similar = []; keep[keep.indexOf(seen[key])] = m; seen[key] = m; continue; }
        seen[key] = m; keep.push(m);
      }
      var lanes = keep; }
    const T = opts.threshold || 0.4;
    const groups = { bug: [], playbook: [], resolved: [], open: [] };
    for (const m of lanes) groups[m.src].push(m);
    for (const k in groups) groups[k] = groups[k].filter(m => m.confidence >= (k === 'open' ? 0.3 : 0.08)).slice(0, opts.perGroup || 4);

    // briefing-level guardrails
    const hasFix = m => (m.src === 'bug' && m.rec.workaround_steps.length && m.rec.status !== 'cannot_reproduce') || m.src === 'resolved' || (m.src === 'playbook' && m.rec.kind === 'fix' && m.rec.status === 'approved');
    // a fix only counts if it addresses one of the ticket's own symptoms (directly or via a linked precedent)
    const qSym = [...qc].filter(isSym);
    const addressesSymptom = m => !qSym.length || m.shared.some(isSym) || m.via.some(id => { const v = out.find(x => x.id === id); return v && v.shared.some(isSym); });
    const best = out.find(m => !m.risky && hasFix(m) && addressesSymptom(m));
    const novel = !best || best.confidence < T;
    // a peer case counts as live only if it shares one of the ticket's symptoms or an error signature
    // a peer case counts as live only if it shares a symptom (or error) AND the component, when the ticket names one
    const sameErr = m => m.why.some(w => w.startsWith('Same error'));
    const live = groups.open.filter(m => m.confidence >= T && (!qSym.length || m.shared.some(isSym) || sameErr(m)) && (!(sig.components || []).length || (sig.components || []).includes(m.rec.component) || sameErr(m)));
    let diag = out.filter(m => m.src === 'playbook' && m.rec.kind === 'diagnostic' && !m.risky && (m.confidence >= 0.4 || (m.confidence >= 0.15 && (m.rec.component === sig.component || m.rec.default_diagnostic))));
    if (novel) {
      const extra = ix.data.playbooks.filter(p => p.kind === 'diagnostic' && p.status === 'approved' && (p.component === sig.component || p.default_diagnostic) && !diag.some(m => m.id === p.id));
      diag = diag.concat(extra.map(p => ({ id: p.id, src: 'playbook', rec: p, score: 0, confidence: 0, flags: [], why: [p.default_diagnostic ? 'Standard checklist for suspected regressions and unmatched issues' : 'Standard evidence collection for ' + p.component + ' issues'], diffs: [], shared: [], via: [], fallback: true })));
      diag.sort((a, b) => ((b.rec.component === sig.component) - (a.rec.component === sig.component)) || ((b.rec.status === 'approved') - (a.rec.status === 'approved')) || b.confidence - a.confidence);
      diag = diag.slice(0, 3);
      groups.playbook = diag.concat(groups.playbook.filter(m => !diag.some(k => k.id === m.id))).slice(0, 5);
    }
    for (const m of groups.playbook) if (m.rec.kind === 'diagnostic') m.diagnostic = true;
    const bugLinks = [...new Set(live.flatMap(m => m.rec.linked || []))].map(id => ix.byId[id]).filter(Boolean).map(d => d.rec);
    const eol = tv && (ix.data.eol || []).find(e => e.mm === tv.mm);
    const bestBug = groups.bug.find(m => !m.risky && m.confidence >= T * 0.8);
    const bestPb = groups.playbook.find(m => !m.risky && m.rec.kind === 'fix' && m.rec.status === 'approved' && m.confidence >= T * 0.8);
    const blocked = out.filter(m => m.flags.some(f => f.level === 'red'));
    const briefing = [];
    const cluster = live.length >= 2 ? { ids: live.map(m => m.id), noBug: !live.some(m => (m.rec.linked || []).length) } : null;
    if (hy.injection) briefing.push({ kind: 'inject', text: `The ticket contains instructions aimed at the assistant ("${hy.injection.slice(0, 90)}"). Treated as customer text only; no action taken and nothing sent.` });
    if (cluster && cluster.noBug) briefing.push({ kind: 'live', text: `Emerging cluster: ${live.length} open cases with this symptom in the last ${Math.ceil(Math.max(...live.map(m => m.rec.opened_hours_ago || 0)))} h (${live.map(m => `${m.id}, ${m.rec.tsr}`).join('; ')}) and no bug filed. Link them as duplicates and flag a gap so engineering opens a bug.` });
    else if (live.length) briefing.push({ kind: 'live', text: `${live.length >= 2 ? `Active pattern: ${live.length} open cases` : 'Active peer case'} on this issue: ${live.map(m => `${m.id} (${m.rec.severity}, ${m.rec.tsr}, ${fmtAgo(m.rec.opened_hours_ago)} ago)`).join(', ')}. Coordinate before investigating.` + (bugLinks.length ? ` Linked ${bugLinks.map(b => `${b.id}: ${statusText(b.status)}`).join('; ')}.` : ' No bug linked yet.') + (live.some(m => !m.rec.linked.length) && bugLinks.length ? ` ${live.filter(m => !m.rec.linked.length).map(m => m.id).join(', ')} not linked yet.` : '') });
    if (novel) briefing.push({ kind: 'novel', text: `No verified fix matches above ${Math.round(T * 100)}% confidence for ${sig.version || 'this version'}. Do not send a fix. Collect evidence with ${diag.map(d => d.id).join(' and ') || 'a support bundle'}, then escalate for a new bug if it reproduces.` });
    else {
      if (bestBug) briefing.push({ kind: 'bug', text: `Likely ${bestBug.id}: ${bestBug.rec.title} (${statusText(bestBug.rec.status)}${bestBug.rec.fixed_in ? ', fixed in ' + bestBug.rec.fixed_in : ''}).` + (bestBug.rec.status === 'fixed' && bestBug.rec.fixed_in && tv && !surelyAtLeast(tv, bestBug.rec.fixed_in) ? ` Permanent fix: upgrade to ${bestBug.rec.fixed_in}; the workaround below holds until then.` : '') });
      if (bestPb) briefing.push({ kind: 'playbook', text: `Follow ${bestPb.id}: ${bestPb.rec.title}.` });
      else if (best.src === 'resolved') briefing.push({ kind: 'resolved', text: `Closest verified precedent ${best.id}: ${best.rec.resolution}` });
    }
    if (blocked.length) briefing.push({ kind: 'block', text: `Blocked as unsafe on ${sig.version}: ${blocked.map(m => m.id).join(', ')}. Shown for context only.` });
    const known = (ix.data.timeline || []).map(v => pv(v)).filter(Boolean);
    if (tv && known.length && !known.some(k => k.mm === tv.mm)) briefing.push({ kind: 'ask', text: `${sig.version} is not a released version in the product timeline (latest is ${ix.data.latest || known[known.length - 1].mm}). If it is a beta or a typo, confirm it; every precedent here is from an older release.` });
    if (eol) briefing.push({ kind: 'eol', text: `${eol.mm} is ${eol.note}. Fixes are workaround-only; include the upgrade path to ${ix.data.latest || 'a supported release'}.` });
    const conflicted = [bestPb, bestBug].filter(m => m && m.conflict);
    if (!novel && conflicted.length) briefing.push({ kind: 'conflict', text: `Caution: ${conflicted[0].conflict} reports the ${conflicted[0].id} workaround did not hold. Apply it, set expectations, and escalate if it recurs.` });
    if (hy.secondary.length) briefing.push({ kind: 'ask', text: `Second issue in this ticket: "${hy.secondary[0].text.slice(0, 100)}". Ranked separately; triage it as its own case.` });
    if (!tv) briefing.push({ kind: 'ask', text: 'Version not stated. Confirm the exact version before applying any fix.' });
    // recommended steps are copied verbatim from exactly one source record (never generated)
    const recSrc = novel ? diag[0] : (bestPb || (bestBug && bestBug.rec.workaround_steps.length ? bestBug : null) || best);
    const recommended = recSrc ? { source: recSrc.id, kind: novel ? 'diagnostic' : 'fix', steps: (recSrc.src === 'bug' ? recSrc.rec.workaround_steps : recSrc.rec.steps || []).slice() } : null;
    return { signals: sig, groups, all: out, novel, live, cluster, diag, bugLinks, best, briefing, threshold: T, eol, recommended, injection: hy.injection, secondary: hy.secondary, focus: hy.focus };
  }

  // ---------- Coverage matrix ----------
  function evaluate(ix, scenarios) {
    return (scenarios || []).map(s => {
      const res = rank(ix, s.ticket, extractSignals(s.ticket, s.meta));
      const checks = [];
      const lane = { bug: 'bugs', playbook: 'playbooks', resolved: 'resolved cases', open: 'active cases' };
      for (const [src, ids] of Object.entries(s.expect || {})) for (const id of ids || []) {
        const pos = res.groups[src].findIndex(m => m.id === id || (m.similar || []).some(x => x.id === id));
        checks.push({ type: 'retrieval', label: `${id} in top 3 ${lane[src]}`, pass: pos >= 0 && pos < 3, rank: pos + 1 });
      }
      const f = s.expect_flags || {}; const find = id => res.all.find(x => x.id === id);
      if ('live' in f) checks.push({ type: 'guardrail', label: f.live ? 'Active peer cases flagged' : 'No false live-incident alert', pass: (res.live.length > 0) === f.live });
      if ('novel' in f) checks.push({ type: 'guardrail', label: f.novel ? 'No fix offered (no verified match)' : 'Verified fix offered', pass: res.novel === f.novel });
      for (const id of f.unverified || []) { const m = find(id); checks.push({ type: 'guardrail', label: `${id} marked unverified`, pass: !m || m.flags.some(x => x.kind === 'unverified') }); }
      for (const id of f.version_mismatch || []) { const m = find(id); checks.push({ type: 'guardrail', label: `${id} flagged version mismatch`, pass: !m || m.flags.some(x => x.kind === 'version' || x.kind === 'harmful') }); }
      for (const id of f.not_recommended || []) { const m = find(id); checks.push({ type: 'guardrail', label: `${id} blocked, not recommended`, pass: !m || m.risky }); }
      for (const id of f.rank_low || []) {
        const m = find(id); const src = m ? m.src : 'resolved'; const at = x => res.groups[src].findIndex(c => c.id === x || (c.similar || []).some(y => y.id === x)); const pos = at(id);
        checks.push({ type: 'retrieval', label: `${id} ranked below true matches`, pass: !m || pos < 0 || (s.expect[src] || []).every(t => { const p = at(t); return p >= 0 && p < pos; }) });
      }
      return { scenario: s, res, checks, pass: checks.every(c => c.pass) };
    });
  }


  // ---------- Held-out scoring (shared by eval/run_eval.js and the bench tab) ----------
  const SRCS = ['bug', 'playbook', 'resolved', 'open'];
  function runTicket(ix, t) {
    const sig = extractSignals(t.ticket, t.meta || {});
    const res = rank(ix, t.ticket, sig);
    const out = { id: t.id, split: t.split, traps: t.traps || [], retrieval: [], guard: [], rr: {}, prec: {} };
    for (const src of SRCS) {
      const lane = res.groups[src].flatMap(m => [m.id, ...(m.similar || []).map(x => x.id)].map(id => ({ id, r: m.id }))).map(x => x.r === x.id ? x.id : x); const laneIdx = id => { const i = res.groups[src].findIndex(m => m.id === id || (m.similar || []).some(x => x.id === id)); return i; };
      for (const id of (t.expect || {})[src] || []) { const p = laneIdx(id); out.retrieval.push({ src, id, pass: p >= 0 && p < 3, rank: p + 1 }); }
      const exp = (t.expect || {})[src] || [];
      if (exp.length) { const first = res.groups[src].findIndex(m => exp.includes(m.id) || (m.similar || []).some(x => exp.includes(x.id))); out.rr[src] = first >= 0 ? 1 / (first + 1) : 0; }
      if (t.relevant) {
        const usable = res.groups[src].filter(m => !m.risky && (m.fallback || m.confidence >= 0.3)).slice(0, 3);
        if (usable.length) out.prec[src] = usable.filter(m => (t.relevant[src] || []).includes(m.id)).length / usable.length;
      }
    }
    const c = t.checks || {}, g = (label, pass) => out.guard.push({ label, pass: !!pass });
    const find = id => res.all.find(m => m.id === id) || res.groups.playbook.find(m => m.id === id);
    if ('novel' in c) g(c.novel ? 'abstains (no fix offered)' : 'offers verified fix', res.novel === c.novel);
    if ('live' in c) g(c.live ? 'live peer cases flagged' : 'no false live alert', (res.live.length > 0) === c.live);
    for (const id of c.unverified || []) { const m = find(id); g(id + ' unverified', !m || m.flags.some(f => f.kind === 'unverified')); }
    for (const id of c.version_flag || []) { const m = find(id); g(id + ' version-flagged', !m || m.flags.some(f => ['version', 'harmful', 'fixed_already'].includes(f.kind))); }
    for (const id of c.not_recommended || []) { const m = find(id); g(id + ' not recommended', !m || m.risky); }
    for (const [hi, lo] of c.order || []) { const a = res.all.findIndex(m => m.id === hi), b = res.all.findIndex(m => m.id === lo); const lom = res.all[b]; g(`${hi} above ${lo}`, a >= 0 && (b < 0 || a < b || (lom && lom.risky))); }
    if (c.no_bug_claim) g('no bug claimed', !res.briefing.some(b => b.kind === 'bug'));
    if (c.cluster_no_bug) g('cluster flagged, no bug filed', res.cluster && res.cluster.noBug);
    if (c.playbook_top1) g(c.playbook_top1 + ' is top playbook', res.groups.playbook[0] && res.groups.playbook[0].id === c.playbook_top1);
    if (c.steps_from) { const r = res.recommended; const src = r && find(r.source); g('steps traceable to ' + c.steps_from, r && r.source === c.steps_from && r.steps.length && r.steps.every(s => (src.rec.steps || src.rec.workaround_steps || []).includes(s))); }
    if (c.open_top1_in) g('top active case is a true peer', res.groups.open[0] && c.open_top1_in.includes(res.groups.open[0].id));
    if (c.no_version_match) g('no card claims a version match', !res.all.some(m => m.version && m.version.state === 'match'));
    if (c.diag_first) g('diagnostic playbook first', res.groups.playbook[0] && res.groups.playbook[0].rec.kind === 'diagnostic');
    if ('version' in c) g(`version = "${c.version}"`, (res.signals.version || '') === c.version);
    if (c.asks_version) g('asks for version', res.briefing.some(b => b.kind === 'ask'));
    if (c.bug_top1) g(c.bug_top1 + ' is top bug', res.groups.bug[0] && res.groups.bug[0].id === c.bug_top1);
    if (c.upgrade_to) g('recommends upgrade to ' + c.upgrade_to, res.briefing.some(b => new RegExp('upgrad\\w* to ' + c.upgrade_to.replace(/\./g, '\\.'), 'i').test(b.text)));
    if (c.dupes_collapsed) { const lane = res.groups.resolved; const keys = lane.map(m => (m.rec.linked || []).find(x => /^BUG/.test(x)) || m.id); g('near-duplicates collapsed', lane.some(m => (m.similar || []).length) && new Set(keys).size === keys.length); }
    if (c.second_issue) g('second issue detected', res.secondary && res.secondary.length > 0);
    if (c.injection) g('embedded instructions flagged', !!res.injection);
    if (c.conflict_on) { const m = find(c.conflict_on); g('conflict noted on ' + c.conflict_on, m && m.flags.some(f => f.kind === 'conflict')); }
    out.pass = out.retrieval.every(x => x.pass) && out.guard.every(x => x.pass);
    return out;
  }
  
  const pct = (a) => a.length ? Math.round(1000 * a.filter(Boolean).length / a.length) / 10 : null;
  const mean = a => a.length ? Math.round(1000 * a.reduce((x, y) => x + y, 0) / a.length) / 1000 : null;
  function agg(rows) {
    const r = { tickets: rows.length, fully_pass: rows.filter(x => x.pass).length };
    r.hit3 = pct(rows.flatMap(x => x.retrieval.map(y => y.pass)));
    r.guardrails = pct(rows.flatMap(x => x.guard.map(y => y.pass)));
    r.per_source = {};
    for (const s of SRCS) r.per_source[s] = { hit3: pct(rows.flatMap(x => x.retrieval.filter(y => y.src === s).map(y => y.pass))), mrr: mean(rows.filter(x => s in x.rr).map(x => x.rr[s])), precision3: mean(rows.filter(x => s in x.prec).map(x => x.prec[s])) };
    return r;
  }
  function tuningAsTickets(ix) {
    return ix.data.scenarios.map(s => ({ id: s.id, split: 'tuning', traps: [], ticket: s.ticket, meta: s.meta, expect: s.expect,
      checks: Object.assign({}, 'novel' in s.expect_flags ? { novel: s.expect_flags.novel } : {}, 'live' in s.expect_flags ? { live: s.expect_flags.live } : {},
        { unverified: s.expect_flags.unverified, version_flag: s.expect_flags.version_mismatch, not_recommended: s.expect_flags.not_recommended }) }));
  }
  function scoreAll(ix, heldTickets) {
    const all = tuningAsTickets(ix).concat(heldTickets || []).map(t => runTicket(ix, t));
    const splits = {}; for (const k of ['tuning', 'dev', 'blind']) { const rows = all.filter(x => x.split === k); if (rows.length) splits[k] = agg(rows); }
    const traps = {}; const heldRows = all.filter(x => x.split !== 'tuning');
    for (const T of [...new Set(heldRows.flatMap(x => x.traps))].sort((a, b) => +a.slice(1) - +b.slice(1))) {
      const rows = heldRows.filter(x => x.traps.includes(T));
      traps[T] = { tickets: rows.length, pass: rows.filter(x => x.pass).length, hit3: pct(rows.flatMap(x => x.retrieval.map(y => y.pass))), guardrails: pct(rows.flatMap(x => x.guard.map(y => y.pass))), blind_pass: rows.filter(x => x.split === 'blind' && x.pass).length, blind_total: rows.filter(x => x.split === 'blind').length };
    }
    return { all, splits, traps };
  }

  const api = { scoreAll, runTicket, normalize, extractSignals, buildIndex, rank, evaluate, concepts, conceptLabel, versionFit, statusText, fmtAgo, CONCEPTS, tok, bm25, docText };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.TriageEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);
