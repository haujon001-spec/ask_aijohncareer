"""JD-driven selection for jd_scorecard_resume_v2.py (added 4 Dec 2026).

One LLM call reads the JD and picks, by ID, which real profile achievements,
soft skills and AI-highlight emphasis to use. Everything it returns is checked
here against john_profile.json, so the resume and cover letter are built from
verified picks, and a plain-text report shows why each one was chosen.

No file or network access: the caller passes the data in and an LLM function.
"""

import json
import re

AI_TITLE = "AI & AUTOMATION HIGHLIGHTS"
SOFT_TITLE = "SOFT SKILLS"
AI_MAX_WORDS = 40

_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_AI_LINE_RE = re.compile(r"^\*\s+\*\*(?P<label>[^*]+?):\*\*\s*(?P<body>.+)$")
_BULLET_RE = re.compile(r"^\s*[*•\-]\s+")


def numbers_in(text):
    return {n.replace(",", "").rstrip(".") for n in _NUM_RE.findall(text)}


_SPELLED = {"one": "1", "first": "1", "full": "1", "two": "2", "three": "3", "four": "4", "five": "5",
            "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}


def _source_numbers(text):
    """Figures in an achievement, counting spelled-out ones ("first day", "three days")."""
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", text)}
    return numbers_in(text) | {v for k, v in _SPELLED.items() if k in words}


def _plain(item):
    return item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)


def highlight_catalog(profile, caps):
    """{role number: {id: highlight text}} for the roles that appear in the resume."""
    catalog = {}
    for r, role in enumerate(profile.get("professional_experience", [])[:len(caps)], start=1):
        catalog[r] = {f"{r}.{i}": _plain(h) for i, h in enumerate(role.get("highlights", []), start=1)}
    return catalog


def ai_base_bullets(template_text):
    """[(key, label, full line)] — the approved AI facts, owned by the template."""
    lines = template_text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == AI_TITLE)
    found = []
    for line in lines[start + 1:]:
        m = _AI_LINE_RE.match(line.strip())
        if m:
            found.append((f"A{len(found) + 1}", m.group("label"), line.strip()))
        elif found and line.strip():
            break
    return found


def build_plan_prompt(profile, catalog, caps, ai_bullets):
    roles = profile.get("professional_experience", [])
    blocks = []
    for r, items in catalog.items():
        head = f"ROLE {r}: {roles[r - 1].get('company')} — pick exactly {min(caps[r - 1], len(items))}"
        blocks.append(head + "\n" + "\n".join(f"  [{i}] {t}" for i, t in items.items()))
    ai = "\n".join(f"  [{key}] {line}" for key, _, line in ai_bullets)
    return f"""=== TASK: RELEVANCE PLAN (do this before any document is written) ===
Analyse the job description above and plan which of the candidate's real evidence best answers it.

=== ACHIEVEMENT CATALOGUE (pick by ID; ordered as in the profile) ===
{chr(10).join(blocks)}

=== AI HIGHLIGHTS (all four are used; you set the order and may re-word for this JD) ===
{ai}

=== SOFT SKILLS AVAILABLE (copy strings exactly) ===
{json.dumps(profile.get("soft_skills", []), ensure_ascii=False)}

Return ONLY a JSON object:
{{
 "requirements": [{{"id": "R1", "need": "<requirement from THIS JD, max 20 words>", "priority": "must" or "nice"}}],
 "positioning": "<one sentence: the strongest positive angle; never mention gaps, limits or what to concede>",
 "competency_themes": ["<six headings taken from this JD's themes that the profile can support>"],
 "roles": [{{"role": 1, "selections": [{{"id": "1.4", "covers": ["R1"]}}]}}],
 "soft_skill_groups": [{{"group": "<heading fitting this JD>", "skills": ["<3-4 exact strings>"]}}],
 "ai": [{{"key": "A2", "bullet": "* **<same label>:** <re-worded sentence>"}}],
 "uncovered": ["<ids of requirements the profile has no real evidence for>"]
}}

Rules:
- 6 to 10 requirements, most important first.
- For every role pick exactly the stated number, MOST RELEVANT TO THIS JD FIRST. Relevance decides; size of figures only breaks ties.
- Never pick two catalogue entries that describe the same achievement (the catalogue has near-duplicates), even across wording.
- "covers" lists only requirements that the entry genuinely evidences; use [] if it is chosen for continuity.
- Exactly 3 soft_skill_groups.
- "ai": each of the four keys once, most relevant first. Re-wording may only change emphasis: keep the label, add no fact, figure, tool or claim that is not in that line, keep figures bolded, max {AI_MAX_WORDS} words. Never say or imply that any tool writes, tailors, scores or matches resumes, cover letters or job descriptions.
- Be honest in "uncovered": do not claim adjacent evidence as a direct match.
"""


def validate_plan(raw, profile, catalog, caps, ai_bullets, autogen_re):
    """Return (plan, warnings). Anything not traceable to the profile is replaced."""
    warnings = []
    reqs = [r for r in raw.get("requirements", []) if isinstance(r, dict) and r.get("id") and r.get("need")]
    if not reqs:
        raise ValueError("relevance plan has no requirements")
    req_ids = {r["id"] for r in reqs}

    picked = {}
    by_role = {}
    for entry in raw.get("roles", []):
        try:
            by_role[int(entry["role"])] = entry.get("selections", [])
        except (KeyError, TypeError, ValueError):
            continue
    seen_text = set()
    for r, items in catalog.items():
        want = min(caps[r - 1], len(items))
        chosen = []
        for sel in by_role.get(r, []):
            hid = str(sel.get("id", "")) if isinstance(sel, dict) else str(sel)
            if hid in items and items[hid] not in seen_text and len(chosen) < want:
                covers = [c for c in (sel.get("covers", []) if isinstance(sel, dict) else []) if c in req_ids]
                chosen.append({"id": hid, "text": items[hid], "covers": covers})
                seen_text.add(items[hid])
        if len(chosen) < want:
            warnings.append(f"role {r}: only {len(chosen)} valid picks, filled to {want} in profile order")
            for hid, text in items.items():
                if len(chosen) >= want:
                    break
                if text not in seen_text:
                    chosen.append({"id": hid, "text": text, "covers": []})
                    seen_text.add(text)
        picked[r] = chosen

    allowed = {s.lower(): s for s in profile.get("soft_skills", [])}
    soft, used = [], set()
    for g in raw.get("soft_skill_groups", []):
        skills = []
        for s in g.get("skills", []):
            key = str(s).strip().lower()
            if key in allowed and key not in used:
                skills.append(allowed[key])
                used.add(key)
        if skills and g.get("group") and len(soft) < 3:
            soft.append({"group": str(g["group"]).strip().rstrip(":"), "skills": skills[:4]})
    if len(soft) < 3:
        warnings.append(f"only {len(soft)} soft-skill groups matched the profile list")
        spare = [s for k, s in allowed.items() if k not in used]
        while len(soft) < 3 and spare:
            soft.append({"group": "Professional Strengths", "skills": spare[:4]})
            spare = spare[4:]

    base = {key: (label, line) for key, label, line in ai_bullets}
    ai, done = [], set()
    for item in raw.get("ai", []):
        key = item.get("key") if isinstance(item, dict) else None
        if key not in base or key in done:
            continue
        label, original = base[key]
        line = str(item.get("bullet", "")).strip()
        m = _AI_LINE_RE.match(line)
        reason = None
        if not m or m.group("label") != label:
            reason = "format or label changed"
        elif numbers_in(line) - numbers_in(original):
            reason = "new figures"
        elif len(m.group("body").split()) > AI_MAX_WORDS + 5:
            reason = "too long"
        elif autogen_re.search(line):
            reason = "mentions document automation"
        elif "crypto" in original.lower() and "crypto" not in line.lower():
            reason = "dropped 'crypto'"
        if reason:
            warnings.append(f"AI highlight {key}: re-wording rejected ({reason}), approved wording used")
            line = original
        ai.append(line)
        done.add(key)
    ai += [line for key, _, line in ai_bullets if key not in done]

    covered = {c for chosen in picked.values() for s in chosen for c in s["covers"]}
    declared = {u for u in raw.get("uncovered", []) if u in req_ids}
    return {
        "requirements": reqs,
        "positioning": str(raw.get("positioning", "")).strip(),
        "themes": [str(t).strip() for t in raw.get("competency_themes", []) if str(t).strip()][:6],
        "roles": picked,
        "soft": soft,
        "ai": ai,
        "uncovered": sorted(declared | (req_ids - covered), key=lambda i: [r["id"] for r in reqs].index(i)),
    }, warnings


def soft_lines(plan):
    return [f"* **{g['group']}:** {', '.join(g['skills'])}" for g in plan["soft"]]


def plan_block(plan, profile, include_resume_sections=True):
    """The verified plan, as text for the writing prompts."""
    roles = profile.get("professional_experience", [])
    out = ["=== VERIFIED RELEVANCE PLAN FOR THIS JD (follow it) ===",
           "Positioning: " + plan["positioning"], "", "JD requirements, most important first:"]
    out += [f"  {r['id']} ({r.get('priority', '')}) {r['need']}" for r in plan["requirements"]]
    out += ["", "Requirements without real evidence: " + (", ".join(plan["uncovered"]) or "none")
            + ". Never claim these AND never mention them: write nothing about gaps."]
    if include_resume_sections:
        out += ["", "Core competency headings to use: " + " | ".join(plan["themes"])]
    out += ["", "Selected achievements per company, most relevant first:"]
    for r, chosen in plan["roles"].items():
        out.append(f"  {roles[r - 1].get('company')}:")
        out += [f"    {n}. [{', '.join(s['covers']) or '-'}] {s['text']}" for n, s in enumerate(chosen, start=1)]
    return "\n".join(out) + "\n"


def check_experience_figures(resume_text, plan):
    """Warn where a bullet carries a figure that its selected achievement does not."""
    problems, role, n, inside = [], 0, 0, False
    for line in resume_text.splitlines():
        title = line.strip().strip("*# ")
        if title == "PROFESSIONAL EXPERIENCE":
            inside = True
        elif inside and (title == SOFT_TITLE or title.startswith("EDUCATION")):
            inside = False
        elif inside and " — " in line and "|" in line and not _BULLET_RE.match(line):
            role, n = role + 1, 0
        elif inside and role in plan["roles"] and _BULLET_RE.match(line):
            if n < len(plan["roles"][role]):
                source = plan["roles"][role][n]
                extra = numbers_in(re.sub(r"\bL[123]\b", "", line)) - _source_numbers(source["text"])
                if extra:
                    problems.append(f"role {role} bullet {n + 1}: figure(s) {sorted(extra)} not in achievement {source['id']}")
            n += 1
    return problems


def report_text(plan, profile, title, warnings):
    roles = profile.get("professional_experience", [])
    out = [f"JD RELEVANCE REPORT — {title}", "=" * 72,
           "For your eyes only: do not send this to an employer.", "", "Positioning: " + plan["positioning"], "",
           "REQUIREMENT COVERAGE (model's mapping of your real achievements; check it)"]
    for r in plan["requirements"]:
        hits = [f"{roles[k - 1].get('company')} [{s['id']}]" for k, ch in plan["roles"].items() for s in ch if r["id"] in s["covers"]]
        mark = "NO EVIDENCE" if r["id"] in plan["uncovered"] else ", ".join(hits)
        out.append(f"{r['id']} ({r.get('priority', '')}) {r['need']}\n    -> {mark}")
    out += ["", "ACHIEVEMENTS SELECTED (in resume order)"]
    for k, chosen in plan["roles"].items():
        out.append("\n" + str(roles[k - 1].get("company")))
        out += [f"  [{s['id']}] covers {', '.join(s['covers']) or '-'}: {s['text']}" for s in chosen]
    out += ["", "CHECKS"] + ([f"- {w}" for w in warnings] or ["- no warnings"])
    return "\n".join(out) + "\n"
