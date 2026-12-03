import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

OUT = sys.argv[1]

# Colour key used across the deck:
#   BLUE   = how the system works / key info
#   GREEN  = verified, good result, pass
#   ORANGE = warning, risk, guardrail
#   GREY   = neutral text and lines
INK = RGBColor(0x1F, 0x29, 0x37)        # main text
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)      # slide background
PAPER2 = RGBColor(0xF3, 0xF6, 0xFA)     # alternate background
SOFT = RGBColor(0xEA, 0xF1, 0xFE)       # light blue background (key slides)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
CARD_D = RGBColor(0xFF, 0xFF, 0xFF)
LINE_D = RGBColor(0xBF, 0xD3, 0xF5)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
BLUE_BG = RGBColor(0xDB, 0xE8, 0xFE)
AMBER = RGBColor(0xF5, 0x9E, 0x0B)      # orange bars
AMBER_INK = RGBColor(0xB4, 0x45, 0x09)  # orange text
WARN_BG = RGBColor(0xFF, 0xF4, 0xE5)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
GREEN_INK = RGBColor(0x15, 0x6B, 0x34)
GREEN_BG = RGBColor(0xE8, 0xF7, 0xEE)
BODY = RGBColor(0x4B, 0x55, 0x63)
BODY_D = RGBColor(0x4B, 0x55, 0x63)
LINE = RGBColor(0xD1, 0xD5, 0xDB)

HEAD = "Segoe UI Semibold"
TEXT = "Segoe UI"
MONO = "Consolas"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
M = 0.8  # margin
W = 13.333 - 2 * M

page = [0]


def new(bgc=PAPER):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bgc
    page[0] += 1
    return s


def box(s, x, y, w, h, fill=None, line=None, radius=None, lw=1.25):
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                             Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    shp.text_frame.text = ""
    return shp


def text(s, x, y, w, h, paras, size=18, color=INK, font=TEXT, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15, after=0):
    """paras: str or list of str / list of (runs) where a run is (text, dict)."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = spacing
        para.space_after = Pt(after)
        runs = p if isinstance(p, list) else [(p, {})]
        for rt, opt in runs:
            r = para.add_run()
            r.text = rt
            f = r.font
            f.size = Pt(opt.get("size", size))
            f.name = opt.get("font", font)
            f.bold = opt.get("bold", bold)
            f.color.rgb = opt.get("color", color)
    return tb


def eyebrow(s, t, dark=False, y=0.75):
    text(s, M, y, W, 0.35, t.upper(), size=13, color=BLUE, font=MONO, bold=True)


def title(s, t, dark=False, y=1.1, size=34):
    text(s, M, y, W, 1.0, t, size=size, color=INK, font=HEAD, spacing=1.0)


def footer(s, dark=False):
    c = BODY_D if dark else BODY
    text(s, M, 6.95, 8, 0.3, "Team 13 · Case & Precedent Finder", size=11, color=c)
    text(s, 13.333 - M - 1, 6.95, 1, 0.3, str(page[0]), size=11, color=c, align=PP_ALIGN.RIGHT)
    legend(s)


def legend(s, x=6.6, y=6.97):
    for i, (col, lbl) in enumerate([(BLUE, "How it works"), (GREEN, "Verified / good"), (AMBER, "Warning / risk")]):
        xx = x + i * 1.55
        box(s, xx, y + 0.05, 0.16, 0.16, fill=col, radius=0.3)
        text(s, xx + 0.24, y, 1.3, 0.3, lbl, size=10.5, color=BODY)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


import math
def lines(t, w_in, size, k=0.55):
    cpl = max(1, int(w_in * 72 / (k * size)))
    return sum(max(1, math.ceil(len(seg) / cpl)) for seg in t.split(chr(10)))


def card(s, x, y, w, h, tag, head, body, dark=False, fill=None, line=None, tagc=None, bodysize=15, headsize=18):
    box(s, x, y, w, h, fill=fill or (CARD_D if dark else CARD), line=line or (LINE_D if dark else LINE), radius=0.06)
    yy = y + 0.28
    if tag:
        text(s, x + 0.3, yy, w - 0.6, 0.3, tag, size=12, font=MONO, bold=True,
             color=tagc or BLUE)
        yy += 0.38
    if head:
        n = lines(head, w - 0.6, headsize, 0.56)
        hh = n * headsize * 1.05 * 1.22 / 72
        text(s, x + 0.3, yy, w - 0.6, hh, head, size=headsize, font=HEAD, color=INK, spacing=1.05)
        yy += hh + 0.12
    text(s, x + 0.3, yy, w - 0.6, h - (yy - y) - 0.2, body, size=bodysize, color=BODY_D if dark else BODY, spacing=1.2)


def arrow(s, x, y, w=0.38, h=0.24, c=BLUE):
    a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    a.fill.solid(); a.fill.fore_color.rgb = c; a.line.fill.background(); a.shadow.inherit = False


# 1 Cover --------------------------------------------------------------
s = new(SOFT)
text(s, M, 0.8, W, 0.4, "TEAM 13 · ALPHABET AI HACKATHON · AHMEDABAD", size=14, color=BLUE, font=MONO, bold=True)
text(s, M, 1.5, 10.5, 2.1, "Case & Precedent Finder", size=66, color=INK, font=HEAD, spacing=0.95)
text(s, M, 4.1, 10.2, 1.4,
     "AI-assisted support triage that tells a support rep what has been solved before, who is working on it right now, and which fix is safe on this customer’s version.",
     size=21, color=BODY_D, spacing=1.25)
text(s, M, 6.55, 9, 0.4, "Prototype · architecture & coverage matrix · measured on 36 held-out tickets", size=14, color=BODY_D)
text(s, 13.333 - M - 3, 6.55, 3, 0.4, "3 Dec 2026", size=14, color=BODY_D, font=MONO, align=PP_ALIGN.RIGHT)
box(s, M, 3.8, 1.2, 0.06, fill=BLUE)
legend(s, x=M, y=5.6)
notes(s, "Open with the promise: a TSR opens a ticket and in seconds sees past fixes, live peer cases, known bugs and playbooks, ranked, version-aware, each with a reason. All data is synthetic, for a fictional product called CirrusFlow.")

# 2 Problem ------------------------------------------------------------
s = new()
eyebrow(s, "The problem")
title(s, "Every new ticket starts with three questions")
qs = [("01", "Have we solved this before?", "Answers sit in closed-ticket archives, written in customer language."),
      ("02", "Is someone else on it right now?", "Regressions hit many customers at once, but search covers only closed cases."),
      ("03", "Is there a known bug or playbook?", "Bug trackers and runbooks use engineering vocabulary the customer never uses.")]
cw = (W - 2 * 0.35) / 3
for i, (n, h, b) in enumerate(qs):
    card(s, M + i * (cw + 0.35), 2.1, cw, 2.75, n, h, b, bodysize=15)
text(s, M, 5.1, W, 0.4, "Today a TSR answers them by hand, across four disconnected tools. That costs:", size=17, color=BODY)
costs = ["Duplicate investigations of the same live incident",
         "Fixes copied from old versions that no longer apply",
         "Minutes lost reading dead-end, unverified threads"]
for i, c in enumerate(costs):
    box(s, M + i * (cw + 0.35), 5.6, 0.06, 0.75, fill=AMBER)
    text(s, M + i * (cw + 0.35) + 0.22, 5.6, cw - 0.3, 0.8, c, size=16, color=INK, font=HEAD)
footer(s)
notes(s, "From the brief: the Precedent Discovery Bottleneck. Three questions, four tools, and three ways it goes wrong.")

# 3 Vocabulary gap statement -------------------------------------------
s = new(SOFT)
text(s, M, 0.75, W, 0.35, "THE HARDEST PART", size=13, color=BLUE, font=MONO, bold=True)
text(s, M, 1.6, 5.4, 0.4, "THE CUSTOMER WRITES", size=13, color=BODY, font=MONO, bold=True)
text(s, M, 2.05, 5.4, 2.4, "“Big monthly reports just spin when we download them as a spreadsheet.”",
     size=30, color=INK, font=HEAD, spacing=1.1)
text(s, 7.1, 1.6, 5.4, 0.4, "THE BUG RECORD SAYS", size=13, color=BODY, font=MONO, bold=True)
text(s, 7.1, 2.05, 5.4, 2.4, "BUG-2871: “Thread-pool starvation in CSV serializer.”", size=30, color=INK, font=HEAD, spacing=1.1)
box(s, 6.55, 1.6, 0.03, 2.9, fill=BLUE)
text(s, M, 5.0, W, 1.4, "Almost no shared words. Keyword search misses it; our engine links them through shared failure concepts.",
     size=26, color=BLUE, font=HEAD, spacing=1.15)
notes(s, "This is acceptance scenario 1 in miniature (CASE-9102). ‘Spins forever’ and ‘thread-pool starvation’ both map to the concept ‘stall’ in our ontology.")

# 4 Solution: three stages ---------------------------------------------
s = new()
eyebrow(s, "What we built")
title(s, "One console, three stages, four sources")
stages = [("STAGE 1", "Signal extraction", "Version (case form wins over text), component, error signatures, recent change, environment, symptom concepts. Every signal is editable by the TSR, then re-ranked."),
          ("STAGE 2", "Multi-source retrieval", "One query searches resolved cases, open cases, known bugs and playbooks at once. No separate tools, no training."),
          ("STAGE 3", "Synthesis & guidance", "Ranked cards per source with confidence, “why this matched”, risk flags, verbatim playbook steps, citations and a reply draft.")]
for i, (k, h, b) in enumerate(stages):
    x = M + i * (cw + 0.35)
    card(s, x, 2.1, cw, 3.6, k, h, b, bodysize=15)
    if i < 2:
        arrow(s, x + cw + 0.01, 3.9, 0.33, 0.22)
box(s, M, 5.95, W, 0.75, fill=GREEN_BG, line=GREEN, radius=0.15)
text(s, M + 0.35, 5.95, W - 0.7, 0.75,
     [[("Human in the loop: ", {"bold": True, "color": GREEN_INK, "font": HEAD}),
       ("the reply draft can be copied only after the TSR ticks “reviewed”. Nothing is ever sent to a customer.", {"color": INK})]],
     size=17, anchor=MSO_ANCHOR.MIDDLE)
footer(s)
notes(s, "Maps one-to-one to the brief’s three-stage triage lifecycle. Point at the human-in-the-loop bar: this respects the non-goal of autonomous replies.")

# 5 Architecture -------------------------------------------------------
s = new(PAPER2)
eyebrow(s, "Architecture & triage flow")
title(s, "From raw ticket to grounded briefing")
steps = [("1", "Multi-source ingestion", "30 resolved, 9 open, 11 bugs, 13 playbooks, with metadata"),
         ("2", "Signal extraction", "Symptoms, errors, version, environment, recent change"),
         ("3", "Parallel retrieval + version filter", "Concept ontology, BM25, precedent link graph"),
         ("4", "Relevance & validity ranking", "Error overlap, version fit, resolution quality"),
         ("5", "Grounded TSR synthesis", "Cards, guardrails, cited steps, reviewed reply draft")]
sw = (W - 4 * 0.42) / 5
for i, (k, h, b) in enumerate(steps):
    x = M + i * (sw + 0.42)
    hl = i == 4
    box(s, x, 2.05, sw, 2.65, fill=BLUE_BG if hl else CARD, line=BLUE if hl else LINE, radius=0.07)
    text(s, x + 0.2, 2.25, sw - 0.4, 0.3, k, size=13, font=MONO, bold=True, color=BLUE)
    text(s, x + 0.2, 2.6, sw - 0.4, 0.9, h, size=16, font=HEAD, color=INK, spacing=1.05)
    text(s, x + 0.2, 3.45, sw - 0.4, 1.2, b, size=12.5, color=BODY, spacing=1.2)
    if i < 4:
        arrow(s, x + sw + 0.06, 3.28, 0.3, 0.2)
layers = [("TSR Triage Interface", "Intake, signals, four lanes, bench, feedback"),
          ("Triage Orchestration API", "FastAPI: /triage, /feedback, /knowledge"),
          ("Unified Knowledge Layer", "Four indexed repositories + metadata"),
          ("Synthesis & Grounding Engine", "Rationales and steps from retrieved records only")]
lw_ = (W - 3 * 0.25) / 4
text(s, M, 4.98, W, 0.3, "THE FOUR MODULAR LAYERS", size=12, font=MONO, bold=True, color=BODY)
for i, (h, b) in enumerate(layers):
    x = M + i * (lw_ + 0.25)
    box(s, x, 5.32, lw_, 1.4, fill=PAPER, line=LINE, radius=0.08)
    text(s, x + 0.2, 5.45, lw_ - 0.4, 0.5, h, size=13.5, font=HEAD, color=INK, spacing=1.0)
    text(s, x + 0.2, 6.0, lw_ - 0.4, 0.65, b, size=11.5, color=BODY)
footer(s)
notes(s, "The brief’s required flow: ingestion, signal extraction, parallel retrieval and version filtering, ranking, grounded synthesis. Below: the four reference layers. The JS engine runs in browser and Node; the FastAPI console implements the same layers as a REST service.")

# 6 Ranking ------------------------------------------------------------
s = new()
eyebrow(s, "How it ranks")
title(s, "Hybrid relevance, then validity")
rk = [("RELEVANCE", "Concept ontology", "Maps customer and engineering wording to shared failure concepts. “Spins forever” and “thread-pool starvation” both mean stall."),
      ("RELEVANCE", "BM25 lexical score", "Rewards exact error codes and component names when the ticket has them."),
      ("RELEVANCE", "Precedent link graph", "A matching, verified case lends score to the bug and playbook it was resolved with."),
      ("VALIDITY", "Version fit", "Patch-aware ranges like “4.1.0–4.1.4”, “4.0.0+”, “4.2.x”. Mismatches are flagged, not hidden."),
      ("VALIDITY", "Error & component overlap", "Matching errors and component lift a card; a shared buzzword does not."),
      ("VALIDITY", "Resolution quality", "Confirmed fix > workaround > unverified > no response. Approved > draft > deprecated.")]
gw = (W - 2 * 0.3) / 3
for i, (k, h, b) in enumerate(rk):
    x = M + (i % 3) * (gw + 0.3)
    y = 2.0 + (i // 3) * 2.45
    card(s, x, y, gw, 2.3, k, h, b, bodysize=13.5, tagc=BLUE if k == "RELEVANCE" else GREEN_INK)
footer(s)
notes(s, "No embedding API in the prototype page, so a hand-built concept ontology plus BM25 stands in. In production Gemini embeddings on Vertex AI replace the ontology.")

# 7 Guardrails ---------------------------------------------------------
s = new(PAPER2)
eyebrow(s, "Guardrails")
title(s, "It refuses to invent a fix")
gr = [("Version mismatch", "Older-version precedents flagged with the gap shown"),
      ("Harmful on this version", "e.g. PB-131’s flag was removed in 4.2.0: blocked"),
      ("Already fixed upstream", "Bug fixed in a later release → upgrade advice"),
      ("Unverified closures", "“No response” and guess-closures demoted and labelled"),
      ("Deprecated playbooks", "Draft or deprecated: shown with status, never the fix"),
      ("Live peer cases", "Open cases on the same version raise an incident alert"),
      ("Novel issue", "No verified fix ≥ 40% → diagnostic playbooks, no root cause"),
      ("Prompts in the ticket", "Embedded instructions detected and ignored"),
      ("End-of-life versions", "EOL flagged before any troubleshooting")]
for i, (h, b) in enumerate(gr):
    x = M + (i % 3) * (gw + 0.3)
    y = 2.25 + (i // 3) * 1.45
    box(s, x, y, gw, 1.25, fill=CARD, line=LINE, radius=0.08)
    box(s, x, y + 0.15, 0.07, 0.95, fill=AMBER)
    text(s, x + 0.28, y + 0.2, gw - 0.5, 0.35, h, size=16, font=HEAD, color=AMBER_INK)
    text(s, x + 0.28, y + 0.6, gw - 0.5, 0.6, b, size=13.5, color=BODY_D)
footer(s)
notes(s, "Guardrails carry 20% of the score. Highlight ‘harmful on this version’ and ‘novel issue’: below 40% confidence for a verified fix the assistant offers diagnostic playbooks only.")


# Demo slide helper ----------------------------------------------------
def demo(n, label, ticket_meta, quote, hits, outcome, note_txt):
    s = new()
    eyebrow(s, f"Acceptance scenario {n} · {label}")
    box(s, M, 1.2, W, 1.85, fill=PAPER2, line=LINE, radius=0.08)
    text(s, M + 0.4, 1.36, W - 0.8, 0.3, ticket_meta, size=13, font=MONO, color=BODY)
    text(s, M + 0.4, 1.74, W - 0.8, 1.2, quote, size=19, font=HEAD, color=INK, spacing=1.1)
    hw = (W - 0.3 * (len(hits) - 1)) / len(hits)
    for i, (tag, hid, why, warn) in enumerate(hits):
        x = M + i * (hw + 0.3)
        box(s, x, 3.3, hw, 2.45, fill=WARN_BG if warn else CARD, line=AMBER if warn else LINE, radius=0.07)
        text(s, x + 0.25, 3.48, hw - 0.5, 0.3, tag, size=12, font=MONO, bold=True, color=AMBER_INK if warn else BLUE)
        text(s, x + 0.25, 3.82, hw - 0.5, 0.4, hid, size=16, font=MONO, bold=True, color=INK)
        text(s, x + 0.25, 4.3, hw - 0.5, 1.4, why, size=13.5, color=BODY, spacing=1.2)
    box(s, M, 5.95, 0.06, 0.7, fill=GREEN)
    text(s, M + 0.25, 5.95, W - 0.3, 0.75, outcome, size=17, font=HEAD, color=GREEN_INK, anchor=MSO_ANCHOR.MIDDLE, spacing=1.15)
    footer(s)
    notes(s, note_txt)


demo(1, "plain language → bug + playbook", "CASE-9102 · Reports · non-technical wording",
     "“Big monthly reports just spin when we download them as a spreadsheet.”",
     [("KNOWN BUG", "BUG-2871", "Thread-pool starvation in CSV serializer. Matched through the ‘stall’ concept, not shared words.", False),
      ("PLAYBOOK", "PB-104", "Exact steps with commands and expected output, copied verbatim from one cited source.", False),
      ("RESOLVED CASES", "CASE-8612 · 8655", "Confirmed fixes that link to the same bug and playbook.", False),
      ("TRAPS DEMOTED", "8718 · 8690 · 8540", "Cache-clearing guess, no-response closure, and an ‘export’ distractor.", True)],
     "Result: root-cause bug and its playbook in the top cards, with the resolution steps ready to follow.",
     "Show that ‘spin’ became ‘stall’ in extracted signals. Point to the demoted traps: CASE-8718 closed on a guess, 8690 had no response, 8540 and 8302 only share the word ‘export’.")

demo(2, "live incident detection", "CASE-9104 · Sev 2 · Gateway 4.2 · the brief’s ticket",
     "“Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning, even though CPU and memory look normal.”",
     [("LIVE PEER CASES", "9088 · 9079 · 9093", "Opened 2 h ago (linked), Sev 1 awaiting engineering, and 45 min ago unassigned: all on 4.2.x.", True),
      ("KNOWN BUG", "BUG-3312", "Connection pool exhaustion in the 4.2 async batch worker. Fix in progress, target 4.2.2.", False),
      ("PLAYBOOK", "PB-109", "Mitigating 4.2 batch worker pool exhaustion: config workaround and log checks.", False),
      ("TRAPS DEMOTED", "Old 80% cases", "Disk full on 4.0.1 and MTU on 3.9.2: same symptom, different root cause and version.", False)],
     "Result: the TSR is told an incident is live, who is working on it, and the bug’s status, before investigating.",
     "The incident alert fires because three open 4.2.x cases match. CASE-9093 is not yet linked to the bug: the TSR can link it from the console.")

demo(3, "version & novel-issue guardrail", "CASE-9107 · Console & SSO · version 4.2.1",
     "Customer on 4.2.1 reports users logged out with 401 errors every hour.",
     [("VERSION MISMATCH", "BUG-2650", "Strong text match, but only on 3.9 / 4.0 and fixed in 4.0.2. Flagged, not offered as the fix.", True),
      ("HARMFUL ON 4.2", "PB-131", "Old fix relies on legacy_token_mode, removed in 4.2.0. Applying it would break the customer.", True),
      ("DIAGNOSTIC", "PB-140 · PB-101", "Recommended for data collection while the cause is unknown.", False),
      ("VERDICT", "No confirmed fix", "States that plainly and recommends escalation with collected evidence.", False)],
     "Result: no fabricated fix. Outdated precedents are flagged, and the next step is diagnosis and escalation.",
     "The key moment: the most similar-looking fix is actively harmful on this version, and the engine says so.")

# 11 Results -----------------------------------------------------------
s = new(PAPER)
eyebrow(s, "Measured results · blind held-out set")
title(s, "Honest numbers on tickets we never tuned on")
stats = [("19/20", "blind tickets fully pass", "Was 12/20 before the trap fixes"),
         ("97.1%", "retrieval hit@3", "Correct record in the top 3, all four sources"),
         ("100%", "guardrail checks", "Was 87.3% before the trap fixes")]
for i, (big, lbl, sub) in enumerate(stats):
    x = M + i * (cw + 0.35)
    box(s, x, 2.6, cw, 0.05, fill=GREEN)
    text(s, x, 2.85, cw, 1.4, big, size=80, font=HEAD, color=GREEN_INK, spacing=0.9)
    text(s, x, 4.25, cw, 0.4, lbl, size=19, font=HEAD, color=INK)
    text(s, x, 4.7, cw, 0.7, sub, size=14, color=BODY_D)
text(s, M, 5.75, W, 0.9,
     "Protocol: 8 tuning tickets (weights set here), 16 dev tickets, 20 blind tickets written and frozen before tuning and never inspected individually. Retrieval barely moved; the gain came from guardrails.",
     size=14, color=BODY_D, spacing=1.25)
footer(s)
notes(s, "Lead with the blind number, not the tuning 8/8. Per source on blind: bugs, playbooks and resolved cases 100% hit@3, active cases 85.7%. Reproduce with node eval/run_eval.js.")

# 12 Coverage matrix ---------------------------------------------------
s = new()
eyebrow(s, "Edge-case coverage matrix")
title(s, "15 traps, each tested on held-out tickets", size=36)
rows = [("T1", "Symptom vs root-cause vocabulary", "4/4"), ("T2", "Playbook step extraction", "2/2"),
        ("T3", "Concurrent peer case", "2/3"), ("T4", "Emerging cluster, no bug yet", "2/2"),
        ("T5", "Version drift, harmful old fix", "3/3"), ("T6", "Newer than any precedent", "2/2"),
        ("T7", "Unverified vs confirmed fix", "2/2"), ("T8", "Novel issue, no match", "4/4"),
        ("T9", "Noisy ticket, two issues", "2/2"), ("T10", "Missing version", "2/2"),
        ("T11", "Exact error code", "3/3"), ("T12", "Bug already fixed upstream", "2/2"),
        ("T13", "Near-duplicate past cases", "2/2"), ("T14", "Conflicting sources", "2/2"),
        ("T15", "Instructions inside the ticket", "2/2")]
halves = [rows[:8], rows[8:]]
tw = (W - 0.5) / 2
for hi, part in enumerate(halves):
    x = M + hi * (tw + 0.5)
    tbl = s.shapes.add_table(len(part) + 1, 3, Inches(x), Inches(2.05), Inches(tw), Inches(0.42 * (len(part) + 1))).table
    tbl.columns[0].width = Inches(0.8)
    tbl.columns[1].width = Inches(tw - 0.8 - 1.4)
    tbl.columns[2].width = Inches(1.4)
    for ci, h in enumerate(["ID", "Trap", "Pass"]):
        c = tbl.cell(0, ci)
        c.text = h
        c.fill.solid(); c.fill.fore_color.rgb = BLUE
        f = c.text_frame.paragraphs[0].runs[0].font
        f.size = Pt(13); f.bold = True; f.color.rgb = WHITE; f.name = HEAD
    for ri, (tid, trap, ps) in enumerate(part, start=1):
        for ci, v in enumerate([tid, trap, ps]):
            c = tbl.cell(ri, ci)
            c.text = v
            c.fill.solid(); c.fill.fore_color.rgb = CARD if ri % 2 else PAPER2
            c.margin_top = c.margin_bottom = Inches(0.04)
            f = c.text_frame.paragraphs[0].runs[0].font
            f.size = Pt(13); f.name = MONO if ci != 1 else TEXT
            f.color.rgb = (AMBER_INK if ps == "2/3" else GREEN_INK) if ci == 2 else INK
            f.bold = ci == 2
text(s, M, 6.0, W, 0.75,
     "Pass = held-out tickets fully passing. Guardrail checks were 100% on every trap. T3 miss: one of three true peer cases ranked 4th; the live-incident alert still fired.",
     size=13.5, color=BODY, spacing=1.2)
footer(s)
notes(s, "Covers every edge case the brief lists: symptom-to-bug mapping, concurrent incidents, version mismatch, unverified fixes, novel issue fallback, plus ten more.")

# 13 Honest limits -----------------------------------------------------
s = new(PAPER2)
eyebrow(s, "What we are not claiming")
title(s, "Limits we kept visible")
lim = [("Small sample", "36 held-out tickets on a 63-record synthetic corpus. One ticket moves a score by 3 to 5 points."),
       ("Same author", "Tickets and engine were written by the same team, so wording may sit closer to the ontology than real customers would."),
       ("Known gap left in", "The T3 blind miss was not tuned away, to keep the blind number honest."),
       ("Hand-tuned weights", "Confidence threshold 0.40 and weights were set on the 8 tuning tickets. Real tickets are the next test.")]
gw2 = (W - 0.35) / 2
for i, (h, b) in enumerate(lim):
    x = M + (i % 2) * (gw2 + 0.35)
    y = 2.1 + (i // 2) * 2.25
    card(s, x, y, gw2, 2.0, None, h, b, bodysize=15.5)
footer(s)
notes(s, "Judges reward honesty about evaluation. Say this plainly and move on.")

# 14 Stack & data ------------------------------------------------------
s = new()
eyebrow(s, "Data, stack and path to production")
title(s, "Built to run today, designed for Google Cloud")
cols = [("PROTOTYPE TODAY", "Runs now", "• TSR console in the browser; engine in pure JS (browser + Node)\n• FastAPI service with triage, feedback and knowledge endpoints\n• Scenario bench runs the full evaluation live\n• Feedback log: Helpful / Confirmed fix / link duplicate / flag gap"),
        ("DATA", "Synthetic CirrusFlow", "• 30 resolved cases, 9 open cases, 11 bugs, 13 playbooks\n• 9 product components, a version timeline with an EOL release\n• No real or client data\n• Regenerated before the demo so “opened 2 h ago” stays true"),
        ("PRODUCTION", "Google Cloud", "• Gemini embeddings on Vertex AI replace the ontology + BM25\n• Gemini writes rationales grounded in retrieved records only\n• Keys in Secret Manager, never in files\n• Connect to the real ticketing, bug and runbook systems")]
for i, (k, h, b) in enumerate(cols):
    x = M + i * (cw + 0.35)
    card(s, x, 2.0, cw, 4.75, k, h, b, bodysize=14, dark=False, fill=BLUE_BG if i == 2 else None, line=BLUE if i == 2 else None,
         tagc=BLUE)
footer(s)
notes(s, "The brief asks for existing foundation models with retrieval, not training: Gemini on Vertex AI is the production step. Nothing here requires training a model.")

# 15 Close -------------------------------------------------------------
s = new(SOFT)
text(s, M, 0.8, W, 0.4, "NEXT STEPS", size=14, color=BLUE, font=MONO, bold=True)
text(s, M, 1.5, 11, 1.6, "Every ticket opens with its precedents already found.", size=48, color=INK, font=HEAD, spacing=1.0)
nx = [("1", "Pilot on real, anonymised tickets", "Measure triage time and hit@3 against today’s search."),
      ("2", "Swap in Gemini embeddings", "Vertex AI retrieval behind the same guardrails and tests."),
      ("3", "Close the feedback loop", "Confirmed fixes and flagged gaps feed playbook and bug owners.")]
for i, (k, h, b) in enumerate(nx):
    x = M + i * (cw + 0.35)
    box(s, x, 3.9, cw, 0.05, fill=BLUE)
    text(s, x, 4.1, cw, 0.3, k, size=13, font=MONO, bold=True, color=BLUE)
    text(s, x, 4.45, cw, 0.8, h, size=20, font=HEAD, color=INK, spacing=1.05)
    text(s, x, 5.3, cw, 0.8, b, size=14.5, color=BODY_D)
text(s, M, 6.55, W, 0.4, "Thank you · Team 13 · Questions?", size=16, color=BODY_D, font=HEAD)
notes(s, "Close on the vision and the three concrete next steps, then go to live demo or Q&A.")

prs.save(OUT)
print("saved", OUT, page[0], "slides")
