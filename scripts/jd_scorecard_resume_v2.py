#!/usr/bin/env python3
"""
All-in-One JD Application Generator — v2
=========================================
v2 of scripts/jd_scorecard_resume.py (kept alongside, not replacing it, per
soul.md's golden-rule: branch a new dated/versioned script rather than
editing a proven one in place).

Generates the same three documents from a Job Description + john_profile.json:
  1. JD Match Scorecard  — unchanged from v1
  2. Tailored Resume     — v2 formatting changes (see below)
  3. Cover Letter        — v2 formatting changes (see below)

v2 changes vs. v1 (requested 21 Jul 2026, based on a diff of the user's
manual edits to the McDonalds resume/cover-letter docx outputs):
  Resume:
    - Title no longer prefixed with "TAILORED RESUME —" (just "EMPLOYER | ROLE")
    - "Generated :" / "Profile :" boilerplate lines removed from the output
    - Achievement bullets are written in SMART form with the key metric or
      standout achievement phrase wrapped in **double asterisks**, rendered
      as bold text in the .docx
    - Never states an exact "27 years" / "27+ years" figure — reworded to
      "extensive years" / "extensive experience"
    - Blank-line spacing tightened (no double-blank runs, no blank line
      directly under a section header)
  Cover Letter:
    - Same Generated/Profile line removal, same bold-achievement markup,
      same "extensive years" wording, same blank-line tightening
    - Title keeps its "COVER LETTER —" prefix (unlike the resume) — the
      user's own manual edit did not remove it
  Scorecard: unchanged — out of scope for this pass.

Usage: identical to v1, just invoke this file instead.
  python scripts/jd_scorecard_resume_v2.py
  python scripts/jd_scorecard_resume_v2.py "path/to/AnotherJD.txt"
  python scripts/jd_scorecard_resume_v2.py --scorecard-only
  python scripts/jd_scorecard_resume_v2.py --resume-only
  python scripts/jd_scorecard_resume_v2.py --coverletter-only
  python scripts/jd_scorecard_resume_v2.py --refresh-blueprint
  python scripts/jd_scorecard_resume_v2.py --batch
  python scripts/jd_scorecard_resume_v2.py --batch --force
  python scripts/jd_scorecard_resume_v2.py --llm=sonnet|haiku|deepseek|deepseekpro|gemini
  python scripts/jd_scorecard_resume_v2.py --ResumeAdjustment
  python scripts/jd_scorecard_resume_v2.py --llm=custom --model=anthropic/claude-opus-4-8 --provider=openrouter
  python scripts/jd_scorecard_resume_v2.py --llm=sonnet --api-key=sk-or-v1-...

--llm=custom / --model= / --provider= (added 23 Jul 2026):
  Run any OpenRouter or DeepSeek model id without editing LLM_CONFIGS —
  --model=<model id> plus --provider=openrouter|deepseek together select the
  model and endpoint/key-env, same as the portal's "Custom" LLM option.

--api-key=<key> (added 23 Jul 2026):
  Overrides the resolved API key for this run only (works with any --llm
  choice, preset or custom) — bring your own key without touching
  .env.local/.env.vps. Same override mechanism as the portal's "API Keys"
  settings panel, which stores a personal key server-side and injects it into
  just the spawned process's environment.

--ResumeAdjustment (added 22 Jul 2026):
  Pulls the "6a) Resume Adjustments" recommendations out of this JD's own Match
  Scorecard (auto-detects the latest scorecard already on disk for this
  employer/JD; generates one first if none exists yet) and feeds them to the
  Resume and Cover Letter prompts as extra tailoring guidance. It only shapes
  wording/emphasis/section framing in the existing output — it never adds a
  visible "Resume Adjustments" heading, and it can never introduce a fact,
  figure, or claim that isn't already in src/data/john_profile.json (same
  single-source-of-truth / no-hallucination rule as everything else in this
  script).

Outputs go to the same data_processed/<Employer>/ tree as v1 — filenames are
date-stamped, so re-running v2 against a JD already processed by v1 on a
different day will not collide or overwrite the v1 output.

Source: src/data/john_profile.json  (single source of truth — no hallucination)
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import requests
from pathlib import Path
from datetime import datetime

# docx rendering (markdown-aware scorecards, marker-safe resumes/cover letters)
# lives in scripts/docx_render.py since 27 Oct 2026 — scripts/ is on sys.path[0].
from docx_render import DOCX_AVAILABLE, add_runs_with_markup, convert_text_file_to_docx
from resume_relevance import (SOFT_TITLE, ai_base_bullets, build_plan_prompt, check_experience_figures,
                              highlight_catalog, plan_block, report_text, soft_lines, validate_plan)

# ── Project root (one level up from scripts/) ─────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# ── Fixed paths ────────────────────────────────────────────────────────────────
PROFILE_PATH       = ROOT / "src/data/john_profile.json"
DEFAULT_JD_DIR     = ROOT / "data_raw/jd/txt"
JD_BLUEPRINT_DIR   = ROOT / "src/data/jd"
TEMPLATE_PATH      = ROOT / "data_raw/resume/txt/JohnHauResumeTemplate_V3_20261204.md"

DATE_STAMP    = datetime.now().strftime("%d%b%Y").upper()   # e.g. 31MAR2026
RESUME_YEAR   = datetime.now().strftime("%Y")               # e.g. 2026

# ── v2-only: bold-markup + text-normalization helpers ─────────────────────────

def tighten_contact_header(text):
    """Remove ALL blank lines from the resume's top contact block (name,
    address, LinkedIn, website) — up to but excluding the first section
    separator line — leaving the rest of the document's spacing untouched."""
    lines = text.splitlines()
    sep_idx = next(
        (i for i, l in enumerate(lines) if set(l.strip()) <= {"=", "_", "-"} and len(l.strip()) >= 8),
        None,
    )
    if sep_idx is None:
        return text
    head = [l for l in lines[:sep_idx] if l.strip() != ""]
    return "\n".join(head + lines[sep_idx:])


DATE_LINE_RE = re.compile(r"^\d{1,2}\s+\w+\s+\d{4}$")


def clean_coverletter_header(text, employer_display):
    """Safety net: strip any date / 'Hiring Manager' / company-name lines and
    blank lines from the letter header block, in case the LLM didn't fully
    follow the prompt instructions. Stops at the salutation line."""
    lines = text.splitlines()
    sal_idx = next(
        (i for i, l in enumerate(lines) if l.strip().lower().startswith("dear ")),
        None,
    )
    if sal_idx is None:
        return text

    head = []
    for l in lines[:sal_idx]:
        stripped = l.strip()
        if not stripped:
            continue
        if stripped.lower() == "hiring manager":
            continue
        if stripped == employer_display:
            continue
        if DATE_LINE_RE.match(stripped):
            continue
        head.append(l)

    return "\n".join(head + lines[sal_idx:])


def normalize_blank_lines(text):
    """Collapse runs of 2+ blank lines to exactly 1, and drop a blank line that
    immediately follows an ALL-CAPS section header (tighter spacing per the
    user's manual V2 edits)."""
    lines = text.splitlines()
    out = []
    prev_blank = False
    prev_was_header = False
    for line in lines:
        stripped = line.strip()
        is_blank = not stripped
        is_header = bool(stripped) and stripped.isupper() and len(stripped) <= 80

        if is_blank:
            if prev_blank or prev_was_header:
                continue  # collapse double-blanks and header-then-blank
            out.append(line)
            prev_blank = True
            prev_was_header = False
            continue

        out.append(line)
        prev_blank = False
        prev_was_header = is_header

    return "\n".join(out)


# Total-experience figures invite age bias: replace "25+ years" / "two decades".
_TOTAL_YEARS = (r"\b(?:(?:over|more than|nearly|almost)\s+)?(?:(?:2\d|3\d)(?:\.\d+)?\s*\+?[\s-]*years?['’]?"
                r"|(?:two|three|2|3)\+?\s+decades)")
_TOTAL_YEARS_BEFORE_EXP_RE = re.compile(_TOTAL_YEARS + r"(?:\s+of)?(?=(?:\s+[\w&/-]+){0,4}?\s+experience)", re.IGNORECASE)
_TOTAL_YEARS_RE = re.compile(_TOTAL_YEARS + r"(?:\s+of)?", re.IGNORECASE)


def soften_experience_years(text):
    """Replace total-experience figures with 'extensive (experience)' wording."""
    text = _TOTAL_YEARS_BEFORE_EXP_RE.sub("extensive", text)
    text = _TOTAL_YEARS_RE.sub("extensive experience", text)
    return re.sub(r"\bextensive(\s+experience)?\s+experience\b", "extensive experience", text)


# Wording that would reveal automated application documents (must not reach a hiring manager).
_AUTOGEN_RE = re.compile(
    r"(?:JD|match)[- ]?scorecards?|JD[- ]match\w*|(?:generat|tailor|draft|auto-?writ)\w*[^.\n]{0,60}(?:resumes?|cover letters?|CVs?)\b"
    r"|match\w*\s+job descriptions?", re.IGNORECASE)


def warn_if_autogen_mentioned(text, label):
    for m in _AUTOGEN_RE.finditer(text):
        print(f"  ⚠️  {label} may reveal document automation — review: '{m.group(0)}'")


# A resume or cover letter must never volunteer a weakness.
_GAP_TALK_RE = re.compile(
    r"\bgaps?\b|\bI have not\b|\bI have never\b|\bI lack\b|\bnot earlier\b|\bis recent\b|\badjacent\b"
    r"|\bnot (?:yet|direct|project ownership)\b|\blearn\b[^.\n]{0,40}\bquickly\b", re.IGNORECASE)
COVER_BODY_MAX_WORDS = 370


def document_problems(text):
    return sorted({m.group(0) for m in _GAP_TALK_RE.finditer(text)})


def cover_body_words(text):
    at = text.find("Dear ")
    return len(text[at if at >= 0 else 0:].split())


# LLMs sometimes emit Markdown escapes ("\&", "\~") that would print literally.
MD_ESCAPE_RE = re.compile(r"\\+([&~_#%$])")


def strip_markdown_escapes(text):
    return MD_ESCAPE_RE.sub(r"\1", text)


# ── Resume length guard-rails (4 Dec 2026: 4 pages maximum) ───────────────────
ROLE_BULLET_CAPS = [10, 10, 8, 8, 4, 2, 2]   # most recent company first; last two = Siemens, Alco
RESUME_WORD_WARN = 1800
AI_SECTION_TITLE = "AI & AUTOMATION HIGHLIGHTS"
_ROLE_LINE_RE = re.compile(r"^[^*•\-\s].*\s—\s.*\|.*\b(?:19|20)\d{2}\b.*$")
_BULLET_LINE_RE = re.compile(r"^\s*[*•\-]\s+")
_SEPARATOR_RE = re.compile(r"^\s*[-_=]{8,}\s*$")


def _section_bounds(lines, title):
    """(start, end) line indexes of a section's body, or None if absent."""
    start = next((i for i, l in enumerate(lines) if l.strip().strip("*# ") == title), None)
    if start is None:
        return None
    end = start + 1
    while end < len(lines):
        t = lines[end].strip().strip("*# ")
        if _SEPARATOR_RE.match(lines[end]) or (t.isupper() and len(t) <= 60 and "|" not in t
                                                and not _BULLET_LINE_RE.match(lines[end])):
            break
        end += 1
    return start + 1, end


def enforce_section(text, title, block, before_title):
    """Overwrite a section's body with `block` (verified lines), inserting the
    section before `before_title` if the model left it out."""
    lines = text.splitlines()
    bounds = _section_bounds(lines, title)
    if bounds is None:
        at = next((i for i, l in enumerate(lines) if l.strip().strip("*# ") == before_title), None)
        if at is None:
            print(f"  ⚠️  Could not place the '{title}' section — check the resume")
            return text
        lines[at:at] = [title, *block, ""]
    else:
        lines[bounds[0]:bounds[1]] = [*block, ""]
    return "\n".join(lines)


def cap_role_bullets(text):
    """Trim each role to its bullet budget. Bullets are impact-ordered, so the
    tail is dropped."""
    out, role, used, in_exp, dropped, counts = [], -1, 0, False, 0, []
    for line in text.splitlines():
        title = line.strip().strip("*# ")
        if title == "PROFESSIONAL EXPERIENCE":
            in_exp = True
        elif in_exp and (title.startswith("EDUCATION") or title == "SOFT SKILLS"):
            in_exp = False
        if in_exp and _ROLE_LINE_RE.match(line.strip()):
            role, used = role + 1, 0
            counts.append(0)
        elif in_exp and role >= 0 and _BULLET_LINE_RE.match(line):
            used += 1
            if role >= len(ROLE_BULLET_CAPS) or used > ROLE_BULLET_CAPS[role]:
                dropped += 1
                continue
            counts[role] += 1
        out.append(line)
    if role < 0:
        print("  ⚠️  No 'Company — Title | dates' role lines found — bullet caps not applied, check length")
    if dropped:
        print(f"  ✂️  Dropped {dropped} bullet(s) over the per-role budget")
    if role >= 0 and counts != ROLE_BULLET_CAPS:
        print(f"  ⚠️  Bullets per role {counts} differ from the budget {ROLE_BULLET_CAPS} — check the resume")
    return "\n".join(out)


def resolve_resume_template():
    """Use the Markdown master resume template as the single authoritative source."""
    if TEMPLATE_PATH.exists():
        return TEMPLATE_PATH
    sys.exit(f"ERROR: Resume template not found: {TEMPLATE_PATH}")

TEMPLATE_PATH = resolve_resume_template()

def resolve_default_jd():
    """Pick the JD file explicitly provided via env, otherwise the most recently updated JD in data_raw/jd/txt/."""
    env_jd = os.environ.get("JD_DEFAULT_PATH", "").strip()
    if env_jd:
        env_path = Path(env_jd)
        if not env_path.is_absolute():
            env_path = ROOT / env_path
        if env_path.exists():
            return env_path

    jd_files = sorted(DEFAULT_JD_DIR.glob("JD_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if jd_files:
        return jd_files[0]

    fallback_files = sorted(DEFAULT_JD_DIR.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if fallback_files:
        return fallback_files[0]

    sys.exit(f"ERROR: No JD text files found under {DEFAULT_JD_DIR}")

def load_jd_blueprint(jd_stem):
    """Optionally load a structured JD blueprint from src/data/jd/<JD_STEM>.json."""
    blueprint_path = JD_BLUEPRINT_DIR / f"{jd_stem}.json"
    if not blueprint_path.exists():
        return None, None

    try:
        blueprint = json.loads(blueprint_path.read_text(encoding="utf-8"))
        return blueprint_path, blueprint
    except Exception as exc:
        print(f"⚠️  Warning: Could not parse JD blueprint {blueprint_path.name}: {exc}")
        return blueprint_path, None


def derive_jd_metadata(path):
    jd_stem_local = path.stem
    jd_parts_local = jd_stem_local.replace("JD_", "").split("_")
    employer_local = jd_parts_local[0] if jd_parts_local else "Employer"
    role_slug_local = "_".join(jd_parts_local[1:]) if len(jd_parts_local) > 1 else "Role"
    role_tag_local = f"_{role_slug_local}" if role_slug_local and role_slug_local != "Role" else ""
    return jd_stem_local, employer_local, role_slug_local, role_tag_local


def build_output_targets(path):
    jd_stem_local, employer_local, role_slug_local, role_tag_local = derive_jd_metadata(path)
    out_base = ROOT / "data_processed" / employer_local
    return {
        "blueprint": JD_BLUEPRINT_DIR / f"{jd_stem_local}.json",
        "scorecard_dir": out_base / "ScoreCard" / "txt",
        "resume_dir": out_base / "resume" / "txt",
        "cover_dir": out_base / "CoverLetter" / "txt",
        "scorecard_pattern": f"JD_SCORECARD_{employer_local}{role_tag_local}_*.txt",
        "resume_pattern": f"JohnHauResume*_{employer_local}{role_tag_local}_*.txt",
        "cover_pattern": f"JohnHauCoverLetter_{employer_local}{role_tag_local}_*.txt",
    }


def requested_outputs_exist(path, include_scorecard=True, include_resume=True, include_coverletter=True):
    targets = build_output_targets(path)
    checks = []
    if include_scorecard:
        checks.append(any(targets["scorecard_dir"].glob(targets["scorecard_pattern"])))
    if include_resume:
        checks.append(any(targets["resume_dir"].glob(targets["resume_pattern"])))
    if include_coverletter:
        checks.append(any(targets["cover_dir"].glob(targets["cover_pattern"])))
    return bool(checks) and all(checks)


# ── v2-only: --ResumeAdjustment support ────────────────────────────────────
# Extracts "6a) Resume Adjustments" out of a scorecard's own TAILORING
# RECOMMENDATIONS section, stopping at "b)"/"c)" or end of text.
RESUME_ADJUSTMENTS_RE = re.compile(
    r"\**\s*(?:a\)\s*)?Resume Adjustments\b[^\n]*\n(.*?)"
    r"(?=\n\s*\**\s*(?:[bc]\)\s*)?(?:Interview Preparation|Certifications)|\n\s*#{1,4}\s*\d|\Z)",
    re.IGNORECASE | re.DOTALL,
)


def find_latest_scorecard_txt(path):
    """Most recently modified existing scorecard .txt for this JD, if any."""
    targets = build_output_targets(path)
    candidates = sorted(
        targets["scorecard_dir"].glob(targets["scorecard_pattern"]),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def extract_resume_adjustments(scorecard_text):
    """Pull the '6a) Resume Adjustments' block out of a JD Match Scorecard body."""
    match = RESUME_ADJUSTMENTS_RE.search(scorecard_text)
    return match.group(1).strip() if match else None

# ── Parse CLI arguments ────────────────────────────────────────────────────────
args = [a for a in sys.argv[1:] if not a.startswith("-")]
flags = [a for a in sys.argv[1:] if a.startswith("-")]


# ── --docx-to-pdf=<docx file or folder> : standalone conversion mode ──────────
# Converts EXISTING .docx files to PDF (no LLM call, no JD needed). Each PDF is
# written to the sibling pdf/ folder of the docx's own folder, e.g.
#   data_processed/<Employer>/resume/docx/X.docx -> .../resume/pdf/X.pdf
# Uses Microsoft Word (COM, via PowerShell) so the PDF matches the docx exactly;
# falls back to LibreOffice (soffice) if Word is unavailable.
def convert_docx_files_to_pdf(docx_files):
    jobs = []
    for f in docx_files:
        pdf_dir = f.parent.parent / "pdf" if f.parent.name.lower() == "docx" else f.parent
        pdf_dir.mkdir(parents=True, exist_ok=True)
        jobs.append((f, pdf_dir / f"{f.stem}.pdf"))
    if not jobs:
        return []

    # Jobs travel as JSON in an env var (avoids PowerShell array-flattening and
    # quoting pitfalls with a single job or odd characters in paths).
    ps = (
        "$ErrorActionPreference='Stop';"
        "$jobs=ConvertFrom-Json -InputObject $env:D2P_JOBS;"
        "$w=New-Object -ComObject Word.Application;$w.Visible=$false;$w.DisplayAlerts=0;"
        "try{foreach($j in $jobs){"
        "try{$d=$w.Documents.Open([string]$j.src);"
        "$d.SaveAs2([string]$j.dst,17);$d.Close($false);Write-Output ('OK|'+$j.dst)}"
        "catch{Write-Output ('FAIL|'+$j.src+'|'+$_.Exception.Message)}}}"
        "finally{$w.Quit()}"
    )
    results = []
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, timeout=300,
            env={**os.environ, "D2P_JOBS": json.dumps([{"src": str(s), "dst": str(d)} for s, d in jobs])},
        )
        if proc.returncode != 0 and not proc.stdout.strip():
            raise RuntimeError(proc.stderr.strip() or "Word automation failed")
        for line in proc.stdout.splitlines():
            parts = line.strip().split("|")
            if parts[0] == "OK":
                results.append((Path(parts[1]), None))
            elif parts[0] == "FAIL":
                results.append((Path(parts[1]), parts[2] if len(parts) > 2 else "unknown error"))
        return results
    except Exception as exc:
        print(f"  ⚠️  Word conversion unavailable ({exc}); trying LibreOffice...")

    results = []
    for src, dst in jobs:
        try:
            subprocess.run(
                ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(dst.parent), str(src)],
                check=True, capture_output=True, timeout=120,
            )
            results.append((dst, None))
        except Exception as exc:
            results.append((src, str(exc)))
    return results


_d2p = next((f for f in flags if f.lower().startswith("--docx-to-pdf=")), None)
if _d2p:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _target =Path(_d2p.split("=", 1)[1].strip('"'))
    if not _target.is_absolute():
        _target = ROOT / _target
    if _target.is_dir():
        _docs = sorted(p for p in _target.rglob("*.docx") if not p.name.startswith("~$"))
    elif _target.suffix.lower() == ".docx" and _target.exists():
        _docs = [_target]
    else:
        sys.exit(f"ERROR: --docx-to-pdf needs an existing .docx file or folder: {_target}")
    if not _docs:
        sys.exit(f"ERROR: no .docx files found under {_target}")
    print(f"\n📄  Converting {len(_docs)} docx file(s) to PDF...")
    _failed = 0
    for _out, _err in convert_docx_files_to_pdf(_docs):
        if _err:
            _failed += 1
            print(f"  ❌  {_out.name}: {_err}")
        else:
            try:
                print(f"  ✅  PDF → {_out.relative_to(ROOT)}")
            except ValueError:
                print(f"  ✅  PDF → {_out}")
    sys.exit(1 if _failed else 0)

jd_path = Path(args[0]) if args else resolve_default_jd()
if not jd_path.is_absolute():
    jd_path = ROOT / jd_path
if not jd_path.exists():
    sys.exit(f"ERROR: JD file not found: {jd_path}")

run_scorecard     = "--resume-only" not in flags and "--coverletter-only" not in flags
run_resume        = "--scorecard-only" not in flags and "--coverletter-only" not in flags
run_coverletter   = "--scorecard-only" not in flags and "--resume-only" not in flags
refresh_blueprint = "--refresh-blueprint" in flags
batch_mode        = "--batch" in flags
force_run         = "--force" in flags
generate_docx     = "--no-docx" not in flags
generate_pdf      = "--pdf" in flags and generate_docx   # also write PDFs from the new docx files
resume_adjustment = any(f.lower() == "--resumeadjustment" for f in flags)

# ── LLM selection via --llm=<name> flag ───────────────────────────────────────
llm_flag = next((f for f in flags if f.startswith("--llm=")), "--llm=sonnet")
llm_choice = llm_flag.split("=", 1)[1].lower()   # sonnet | haiku | deepseek | deepseekpro | gemini | custom

# ── Bring-your-own-key / dynamic model overrides (added 23 Jul 2026) ──────────
# --model= and --provider= together select an arbitrary OpenRouter/DeepSeek
# model id when --llm=custom, instead of one of the three fixed presets below.
# --api-key= overrides the resolved API key for ANY --llm choice (preset or
# custom) — lets this script be run with a personal key without touching
# .env.local, same override the portal's "API Keys" settings panel uses.
model_flag    = next((f for f in flags if f.startswith("--model=")), None)
provider_flag = next((f for f in flags if f.startswith("--provider=")), None)
api_key_flag  = next((f for f in flags if f.startswith("--api-key=")), None)
custom_model_id   = model_flag.split("=", 1)[1] if model_flag else None
custom_provider    = provider_flag.split("=", 1)[1].lower() if provider_flag else None
cli_api_key_override = api_key_flag.split("=", 1)[1] if api_key_flag else None

# ── Derive employer slug from JD filename for output naming ───────────────────
jd_stem    = jd_path.stem                               # e.g. JD_MandarinOriental_ClusterDirectorOfIT
jd_parts   = jd_stem.replace("JD_", "").split("_")
employer   = jd_parts[0] if jd_parts else "Employer"   # e.g. MandarinOriental
role_slug  = "_".join(jd_parts[1:]) if len(jd_parts) > 1 else "Role"
jd_blueprint_path, jd_blueprint = load_jd_blueprint(jd_stem)

# ── Output directories: data_processed/<Employer>/<Type>/txt/ ─────────────────
OUT_BASE          = ROOT / "data_processed" / employer
OUT_DIR_SCORECARD = OUT_BASE / "ScoreCard" / "txt"
OUT_DIR_RESUME    = OUT_BASE / "resume"    / "txt"
OUT_DIR_COVER     = OUT_BASE / "CoverLetter" / "txt"
_role_tag         = f"_{role_slug}" if role_slug and role_slug != "Role" else ""
OUT_SCORECARD     = OUT_DIR_SCORECARD / f"JD_SCORECARD_{employer}{_role_tag}_{DATE_STAMP}.txt"
OUT_RESUME        = OUT_DIR_RESUME    / f"JohnHauResume{RESUME_YEAR}_{employer}{_role_tag}_{DATE_STAMP}.txt"
OUT_COVERLETTER   = OUT_DIR_COVER     / f"JohnHauCoverLetter_{employer}{_role_tag}_{DATE_STAMP}.txt"

# ── Load env (.env.local → .env.vps → .env) — file always wins over stale shell ──
def load_env(path):
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ[k.strip()] = v.strip()
    return True

for env_file in [ROOT / ".env.local", ROOT / ".env.vps", ROOT / ".env"]:
    if load_env(env_file):
        break

# ── Resolve API key and model based on LLM selection ─────────────────────────
# "deepseek-reasoner" was a legacy alias DeepSeek retired 24 Jul 2026 (it kept
# routing transparently to deepseek-v4-flash's thinking mode, but reliance on a
# retired alias risked breaking without notice) — migrated to the current
# official model id 3 Aug 2026. See LLM_DEEPSEEK_REASONING_EFFORT below for why
# runs were also timing out/truncating under this model's default high-effort
# thinking mode.
LLM_CONFIGS = {
    # name          model_id                                     api_key_env            base_url
    "sonnet":  ("anthropic/claude-sonnet-5.5",                "OPENROUTER_API_KEY",  "https://openrouter.ai/api/v1/chat/completions"),
    "haiku":   ("anthropic/claude-haiku-5.5",                "OPENROUTER_API_KEY",  "https://openrouter.ai/api/v1/chat/completions"),
    "deepseek":("deepseek-flash",                        "DEEPSEEK_API_KEY",    "https://api.deepseek.com/chat/completions"),
    "deepseekpro":("deepseek-v4-pro",                        "DEEPSEEK_API_KEY",    "https://api.deepseek.com/chat/completions"),
    "gemini":  ("google/gemini-3.1-flash-lite-preview",     "OPENROUTER_API_KEY",  "https://openrouter.ai/api/v1/chat/completions"),
}

# provider name -> (api_key_env, base_url), used only when --llm=custom
PROVIDER_ENDPOINTS = {
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions"),
    "deepseek":   ("DEEPSEEK_API_KEY",   "https://api.deepseek.com/chat/completions"),
}

if llm_choice == "custom":
    if not custom_model_id or not custom_provider:
        sys.exit("ERROR: --llm=custom requires both --model=<model id> and --provider=openrouter|deepseek")
    if custom_provider not in PROVIDER_ENDPOINTS:
        sys.exit(f"ERROR: Unknown --provider value '{custom_provider}'. Valid: openrouter, deepseek")
    MODEL = custom_model_id
    api_key_env, LLM_ENDPOINT = PROVIDER_ENDPOINTS[custom_provider]
elif llm_choice in LLM_CONFIGS:
    MODEL, api_key_env, LLM_ENDPOINT = LLM_CONFIGS[llm_choice]
else:
    sys.exit(f"ERROR: Unknown --llm value '{llm_choice}'. Valid: sonnet, haiku, deepseek, deepseekpro, gemini, custom")

API_KEY = cli_api_key_override or os.environ.get(api_key_env, "")
if not API_KEY:
    sys.exit(f"ERROR: {api_key_env} not found in .env.local / .env.vps / .env (or pass --api-key=<key>)")

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
    "HTTP-Referer": "https://www.askcareer-ai.com",
    "X-Title": "JD Application Generator - John Hau",
}

# Retried on: connection/timeout errors, and status codes observed in practice
# to be transient on OpenRouter's multi-provider routing (a request can 403
# against one upstream route and succeed seconds later against another for
# the identical key/model — confirmed 25 Jul 2026, not a real auth failure).
LLM_MAX_ATTEMPTS = 3
LLM_RETRY_BACKOFF_SEC = 3
LLM_RETRYABLE_STATUS_CODES = {403, 408, 425, 429, 500, 502, 503, 504}

# Reasoning models (e.g. DeepSeek's "deepseek-reasoner") spend part of the
# max_tokens budget on hidden chain-of-thought before writing the visible
# answer, so a call can hit finish_reason="length" with empty content even
# at a generous-looking max_tokens — the whole budget went to reasoning.
# Observed live 3 Aug 2026 on a Resume call (max_tokens=20000, deepseek-reasoner,
# portal ran out of tokens and surfaced the raw RuntimeError to the user).
# Instead of failing immediately, retry with a larger budget first.
LLM_LENGTH_RETRY_ATTEMPTS = 2
LLM_LENGTH_RETRY_MULTIPLIER = 2
LLM_MAX_TOKENS_CEILING = 64000

# DeepSeek's v4-flash/v4-pro default to thinking mode enabled with
# reasoning_effort="high" when the request doesn't specify otherwise — this is
# what made a --refresh-blueprint run (4 sequential DeepSeek calls) exceed the
# portal's 900s timeout on 3 Aug 2026, and was a contributing factor in the
# same day's max_tokens truncation bug. "low" keeps thinking mode on (still a
# reasoning model, unlike Sonnet/Gemini) while cutting reasoning-token spend
# enough to bring per-call latency back in line with the other providers.
LLM_DEEPSEEK_REASONING_EFFORT = "low"
# --llm=deepseekpro (deepseek-v4-pro, "deep thinking") opts into DeepSeek's default high effort;
# --llm=deepseek (deepseek-flash, "cheap") and custom DeepSeek ids keep "low". Added 26 Oct 2026.
if llm_choice == "deepseekpro":
    LLM_DEEPSEEK_REASONING_EFFORT = "high"

if batch_mode:
    jd_files = sorted(DEFAULT_JD_DIR.glob("JD_*.txt"))
    if not jd_files:
        sys.exit(f"ERROR: No JD text files found under {DEFAULT_JD_DIR}")

    print(f"\n{'='*60}")
    print("  JD APPLICATION GENERATOR v2 — BATCH MODE")
    print(f"{'='*60}")
    print(f"  JD Folder   : {DEFAULT_JD_DIR.relative_to(ROOT)}")
    print(f"  File Count  : {len(jd_files)}")
    print(f"  LLM         : {llm_choice} ({MODEL})")
    print(f"  Skip Existing: {'Yes' if not force_run else 'No (force enabled)'}")
    print(f"{'='*60}\n")

    processed = 0
    skipped = 0
    failed = 0
    batch_results = []
    forwarded_flags = [f for f in flags if f not in {"--batch", "--force"}]

    for batch_jd in jd_files:
        print(f"\n▶ Processing {batch_jd.name}")
        targets = build_output_targets(batch_jd)
        blueprint_exists = targets["blueprint"].exists()

        if not force_run and requested_outputs_exist(batch_jd, run_scorecard, run_resume, run_coverletter):
            print("  ↷ Skipped — requested outputs already exist")
            skipped += 1
            batch_results.append({
                "jd": batch_jd.name,
                "status": "SKIPPED",
                "blueprint": "EXISTS" if blueprint_exists else "MISSING",
                "note": "Outputs already existed",
            })
            continue

        cmd = [sys.executable, str(Path(__file__).resolve()), str(batch_jd)] + forwarded_flags
        result = subprocess.run(cmd, cwd=str(ROOT))
        if result.returncode == 0:
            processed += 1
            batch_results.append({
                "jd": batch_jd.name,
                "status": "DONE",
                "blueprint": "READY",
                "note": f"Output -> data_processed/{derive_jd_metadata(batch_jd)[1]}/",
            })
        else:
            failed += 1
            print(f"  ✗ Failed — exit code {result.returncode}")
            batch_results.append({
                "jd": batch_jd.name,
                "status": "FAILED",
                "blueprint": "CHECK",
                "note": f"Exit code {result.returncode}",
            })

    print(f"\n{'='*60}")
    print("  BATCH SUMMARY")
    print(f"{'='*60}")
    print(f"  Processed : {processed}")
    print(f"  Skipped   : {skipped}")
    print(f"  Failed    : {failed}")

    print(f"\n{'-'*112}")
    print(f"  {'JD FILE':48} {'STATUS':10} {'BLUEPRINT':10} NOTE")
    print(f"{'-'*112}")
    for item in batch_results:
        jd_name = (item['jd'][:45] + '...') if len(item['jd']) > 48 else item['jd']
        print(f"  {jd_name:48} {item['status']:10} {item['blueprint']:10} {item['note']}")
    print(f"{'-'*112}")

    sys.exit(0 if failed == 0 else 1)

# ── v2-only: resolve --ResumeAdjustment source before anything prints ─────────
# Auto-detects the latest existing scorecard for this JD; if none exists yet,
# forces the scorecard to be generated this run so the guidance is available.
resume_adjustments_text = None
if resume_adjustment and (run_resume or run_coverletter):
    existing_scorecard_path = find_latest_scorecard_txt(jd_path)
    if existing_scorecard_path:
        resume_adjustments_text = extract_resume_adjustments(
            existing_scorecard_path.read_text(encoding="utf-8")
        )
        _scorecard_source_note = f"existing → {existing_scorecard_path.relative_to(ROOT)}"
    elif not run_scorecard:
        run_scorecard = True
        _scorecard_source_note = "none found — generating one first"
    else:
        _scorecard_source_note = "will extract from this run's freshly generated scorecard"
elif resume_adjustment:
    _scorecard_source_note = "ignored — no resume/cover-letter requested this run"

# ── Read source files ──────────────────────────────────────────────────────────
print(f"\n{'='*60}")
print("  JD APPLICATION GENERATOR v2 — John Hau")
print(f"{'='*60}")
print(f"  JD File     : {jd_path.name}")
print(f"  JD Blueprint: {jd_blueprint_path.relative_to(ROOT) if jd_blueprint_path and jd_blueprint else 'dynamic from JD text'}")
print(f"  Template    : {TEMPLATE_PATH.relative_to(ROOT)}")
print(f"  Profile     : src/data/john_profile.json")
print(f"  Model       : {MODEL}")
print(f"  API Key     : {API_KEY[:25]}...")
print(f"  Date        : {DATE_STAMP}")
print(f"  LLM         : {llm_choice} ({MODEL})")
print(f"  Generating  : {'Scorecard ' if run_scorecard else ''}{'Resume ' if run_resume else ''}{'CoverLetter' if run_coverletter else ''}")
if resume_adjustment:
    print(f"  ResumeAdj   : {_scorecard_source_note}")
print(f"{'='*60}\n")

print("📂  Reading source files...")
jd_text      = jd_path.read_text(encoding="utf-8")
profile_raw  = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
template_txt = TEMPLATE_PATH.read_text(encoding="utf-8")

# Unwrap nested "profile" key if present
profile = profile_raw.get("profile", profile_raw)

# Build the full profile context — all 13 profile.* sections.
# The cap only guards against a runaway/corrupt file; hitting it is an error,
# never a silent trim (a 100,000 cap used to cut off soft skills and languages).
PROFILE_CONTEXT_LIMIT = 600000
BLUEPRINT_CONTEXT_LIMIT = 60000
def build_profile_context(profile):
    sections = {}
    for key in ["metadata", "summary", "professional_experience", "major_achievements",
                "ai_projects", "core_competencies", "technical_skills",
                "education_certifications", "languages_spoken",
                "linkedin_recommendations", "soft_skills", "languages",
                "key_topics_for_qa", "global_scope"]:
        if key in profile:
            sections[key] = profile[key]
    text = json.dumps(sections, indent=2, ensure_ascii=False)
    if len(text) > PROFILE_CONTEXT_LIMIT:
        sys.exit(f"ERROR: profile context is {len(text)} characters, over the {PROFILE_CONTEXT_LIMIT} limit")
    return text

profile_context = build_profile_context(profile)

def build_blueprint_context(blueprint):
    return (
        json.dumps(blueprint, indent=2, ensure_ascii=False)[:BLUEPRINT_CONTEXT_LIMIT]
        if blueprint
        else "No JD JSON blueprint found. Infer the priority criteria, must-have skills, soft skills, and weighting dynamically from the raw JD text."
    )

jd_blueprint_context = build_blueprint_context(jd_blueprint)

# ── LLM call helper ────────────────────────────────────────────────────────────
# Anthropic models support explicit prompt caching (via OpenRouter's pass-through of
# Anthropic's `cache_control` field). DeepSeek and Gemini already cache repeated
# prefixes automatically/implicitly on the provider side, so no explicit marker is
# needed (or supported the same way) for those.
CACHEABLE_MODEL_PREFIXES = ("anthropic/",)


def call_llm(system_prompt, user_prompt, max_tokens=6000, label="", response_format=None, cacheable_prefix=None):
    if label:
        print(f"  ↳ Calling OpenRouter ({MODEL}) — {label}")

    if cacheable_prefix and MODEL.startswith(CACHEABLE_MODEL_PREFIXES):
        # Mark the large, byte-identical context block (JD + blueprint + profile) as an
        # ephemeral cache breakpoint. Scorecard/Resume/Cover Letter all send this exact
        # same block in one run — after the first call it's served from cache instead
        # of being reprocessed from scratch, cutting repeated cost/latency.
        user_content = [
            {"type": "text", "text": cacheable_prefix, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": user_prompt},
        ]
    else:
        user_content = (cacheable_prefix or "") + user_prompt

    payload = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_content},
        ],
    }
    if response_format:
        payload["response_format"] = response_format
    if "deepseek.com" in LLM_ENDPOINT:
        # Safe for both v4-flash and v4-pro: v4-pro currently only supports
        # high/max and treats "low" as "high" rather than rejecting it.
        payload["reasoning_effort"] = LLM_DEEPSEEK_REASONING_EFFORT

    resp = None
    message = {}
    content = None
    finish_reason = None
    usage = {}
    length_retries = 0
    for attempt in range(1, LLM_MAX_ATTEMPTS + 1):
        try:
            resp = requests.post(
                LLM_ENDPOINT,
                headers=HEADERS,
                json=payload,
                timeout=180,
            )
        except requests.exceptions.RequestException as exc:
            # Connection/timeout failures — always worth a retry until the last attempt.
            if attempt < LLM_MAX_ATTEMPTS:
                wait = LLM_RETRY_BACKOFF_SEC * attempt
                print(
                    f"  ⚠️  {label or 'unlabeled'} call failed ({exc}) "
                    f"(attempt {attempt}/{LLM_MAX_ATTEMPTS}) — retrying in {wait}s..."
                )
                time.sleep(wait)
                continue
            raise
        if resp.status_code in LLM_RETRYABLE_STATUS_CODES and attempt < LLM_MAX_ATTEMPTS:
            wait = LLM_RETRY_BACKOFF_SEC * attempt
            print(
                f"  ⚠️  {resp.status_code} from {label or 'unlabeled'} call "
                f"(attempt {attempt}/{LLM_MAX_ATTEMPTS}) — retrying in {wait}s..."
            )
            time.sleep(wait)
            continue
        resp.raise_for_status()  # raises immediately for non-retryable or attempts-exhausted errors

        data = resp.json()
        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content")
        finish_reason = choice.get("finish_reason")
        usage = data.get("usage", {})
        # OpenRouter reports Anthropic prompt-cache stats under prompt_tokens_details
        # (cached_tokens = served from cache, cache_write_tokens = newly cached this call).
        prompt_token_details = usage.get("prompt_tokens_details", {}) or {}
        cache_read = prompt_token_details.get("cached_tokens")
        cache_write = prompt_token_details.get("cache_write_tokens")
        if cache_read or cache_write:
            print(f"  ↳ Cache — read: {cache_read or 0} tokens, written: {cache_write or 0} tokens (cost: ${usage.get('cost', 0):.4f})")

        # Truncated on reasoning-token overrun: bump the budget and retry
        # rather than failing the whole pipeline run on the first hit.
        if finish_reason == "length" and length_retries < LLM_LENGTH_RETRY_ATTEMPTS:
            old_max = payload["max_tokens"]
            new_max = min(old_max * LLM_LENGTH_RETRY_MULTIPLIER, LLM_MAX_TOKENS_CEILING)
            if new_max > old_max and attempt < LLM_MAX_ATTEMPTS:
                length_retries += 1
                payload["max_tokens"] = new_max
                reasoning_tokens = usage.get("completion_tokens_details", {}).get("reasoning_tokens")
                print(
                    f"  ⚠️  {label or 'unlabeled'} call truncated (finish_reason='length', "
                    f"max_tokens={old_max}, reasoning_tokens={reasoning_tokens}) — retrying with "
                    f"max_tokens={new_max} (length retry {length_retries}/{LLM_LENGTH_RETRY_ATTEMPTS})..."
                )
                continue
        break

    if not content:
        refusal = message.get("refusal")
        raise RuntimeError(
            f"{MODEL} returned empty content for '{label or 'unlabeled'}' call "
            f"(finish_reason={finish_reason!r}, refusal={refusal!r}, "
            f"max_tokens={payload['max_tokens']}). This usually means the model ran out of "
            "max_tokens before producing an answer (reasoning models can spend the whole "
            "budget on hidden reasoning before writing a visible answer), or refused the "
            "request — check the values above."
        )
    if finish_reason == "length":
        raise RuntimeError(
            f"{MODEL} truncated the '{label or 'unlabeled'}' response — it ran out of "
            f"max_tokens ({payload['max_tokens']}) before finishing even after "
            f"{length_retries} automatic retry/retries at a higher budget "
            f"(completion_tokens={usage.get('completion_tokens')}, "
            f"reasoning_tokens={usage.get('completion_tokens_details', {}).get('reasoning_tokens')}). "
            "The partial output was discarded rather than silently shipped incomplete; raise "
            "the base max_tokens for this call and retry."
        )
    return content

def extract_json_object(raw_text):
    """Extract a JSON object from an LLM response, allowing for code fences and minor cleanup."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM response did not contain a valid JSON object")

    candidate = cleaned[start:end + 1]
    candidate = (
        candidate
        .replace("“", '"')
        .replace("”", '"')
        .replace("‘", "'")
        .replace("’", "'")
    )

    attempts = [
        candidate,
        re.sub(r",\s*([}\]])", r"\1", candidate),
    ]

    last_error = None
    for attempt in attempts:
        try:
            return json.loads(attempt)
        except json.JSONDecodeError as exc:
            last_error = exc

    raise last_error


def repair_json_with_llm(raw_text, label="JSON Repair"):
    """Ask the model to repair malformed JSON and return valid JSON only."""
    REPAIR_SYS = (
        "You repair malformed JSON for production automation. "
        "Return VALID JSON ONLY. Do not add commentary, markdown, or explanations."
    )
    REPAIR_USER = f"""
Repair the following malformed JSON so it parses successfully.
Preserve the original meaning and keys as closely as possible.
Return only valid JSON.

=== MALFORMED JSON ===
{raw_text}
"""
    repaired = call_llm(
        REPAIR_SYS,
        REPAIR_USER,
        max_tokens=6000,
        label=label,
        response_format={"type": "json_object"},
    )
    return extract_json_object(repaired)


def maybe_convert_to_docx(txt_path, label):
    if not generate_docx:
        return None
    if not DOCX_AVAILABLE:
        print(f"  ⚠️  {label} DOCX skipped — python-docx not installed")
        return None
    try:
        out_path, used_fallback = convert_text_file_to_docx(txt_path)
        if used_fallback:
            print(f"  ⚠️  {label} DOCX original file was locked; wrote fallback → {out_path.relative_to(ROOT)}")
        else:
            print(f"  ✅  {label} DOCX → {out_path.relative_to(ROOT)}")
        if generate_pdf:
            for pdf_out, err in convert_docx_files_to_pdf([out_path]):
                if err:
                    print(f"  ⚠️  {label} PDF failed: {err}")
                else:
                    print(f"  ✅  {label} PDF  → {pdf_out.relative_to(ROOT)}")
        return out_path
    except Exception as exc:
        print(f"  ⚠️  {label} DOCX conversion failed: {exc}")
        return None


def generate_jd_blueprint(jd_text, jd_path, employer, role_slug):
    """Auto-create a structured JD blueprint for any new JD text file."""
    blueprint_path = JD_BLUEPRINT_DIR / f"{jd_stem}.json"
    JD_BLUEPRINT_DIR.mkdir(parents=True, exist_ok=True)

    BLUEPRINT_SYS = (
        "You are an expert job architecture analyst and recruiter. "
        "Read the JD and return VALID JSON ONLY for downstream automation. "
        "Do not use markdown code fences. Do not include commentary. "
        "Make the criteria practical, recruiter-style, and specific to this JD."
    )

    BLUEPRINT_USER = f"""
=== JOB DESCRIPTION ===
{jd_text}

=== INSTRUCTIONS ===
Create a JSON blueprint for this JD using the exact top-level keys below:
{{
  "jd_file": "...",
  "company": "...",
  "company_slug": "...",
  "job_title": "...",
  "role_slug": "...",
  "industry": "...",
  "role_summary": "...",
  "must_have_requirements": ["..."],
  "nice_to_have_requirements": ["..."],
  "soft_skills_priority": ["..."],
  "semantic_match_guidance": {{
    "category_name": ["related resume/profile evidence terms"]
  }},
  "scoring_criteria": [
    {{
      "name": "...",
      "weight": 0,
      "why_it_matters": "...",
      "evidence_type_to_look_for": ["..."],
      "gap_expected": "optional"
    }}
  ],
  "resume_tailoring_guidance": {{
    "mandatory_sections": ["PROFESSIONAL SUMMARY", "CORE COMPETENCIES", "AI & AUTOMATION HIGHLIGHTS", "PROFESSIONAL EXPERIENCE"],
    "summary_focus": ["..."],
    "do_not_overclaim": ["..."]
  }},
  "cover_letter_guidance": {{
    "tone": "...",
    "positioning": "...",
    "bridge_gaps_honestly": ["..."]
  }}
}}

Rules:
- Base the blueprint on the JD text only
- Include 8-10 scoring criteria
- Make all scoring weights numeric and total exactly 100
- Keep wording concise and usable for resume / scorecard / cover letter generation
- Include semantic matching hints so adjacent evidence can be matched truthfully without hallucination
"""

    raw = call_llm(
        BLUEPRINT_SYS,
        BLUEPRINT_USER,
        max_tokens=6000,
        label="JD Blueprint",
        response_format={"type": "json_object"},
    )
    try:
        blueprint = extract_json_object(raw)
    except Exception as exc:
        print(f"  ↳ Repairing malformed JD blueprint JSON ({exc})")
        blueprint = repair_json_with_llm(raw, label="JD Blueprint Repair")

    blueprint.setdefault("jd_file", str(jd_path.relative_to(ROOT)).replace("\\", "/"))
    blueprint.setdefault("company", employer)
    blueprint.setdefault("company_slug", employer)
    blueprint.setdefault("job_title", role_slug.replace("_", " "))
    blueprint.setdefault("role_slug", role_slug)
    blueprint.setdefault("resume_tailoring_guidance", {})
    blueprint["resume_tailoring_guidance"].setdefault(
        "mandatory_sections",
        ["PROFESSIONAL SUMMARY", "CORE COMPETENCIES", "AI & AUTOMATION HIGHLIGHTS", "PROFESSIONAL EXPERIENCE"],
    )

    blueprint_path.write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    return blueprint_path, blueprint

if refresh_blueprint or not jd_blueprint:
    action = "Refreshing" if refresh_blueprint and jd_blueprint_path else "Generating"
    print(f"🧭  [0/3] {action} JD blueprint...")
    try:
        jd_blueprint_path, jd_blueprint = generate_jd_blueprint(jd_text, jd_path, employer, role_slug)
        jd_blueprint_context = build_blueprint_context(jd_blueprint)
        print(f"  ✓  JD Blueprint ready -> {jd_blueprint_path.relative_to(ROOT)}")
    except Exception as exc:
        print(f"  ⚠️  JD blueprint generation skipped: {exc}")
        jd_blueprint_context = build_blueprint_context(jd_blueprint)

# Byte-identical across the Scorecard/Resume/Cover Letter calls below in this run — built
# once (after any blueprint refresh above) so it can be passed as `cacheable_prefix` to
# call_llm() and cache-hit on the 2nd/3rd/4th call instead of being reprocessed from scratch.
# Seniority, progression and scope rules (4 Dec 2026). Part of the shared block so the
# scorecard, relevance plan, resume and cover letter all assess the career the same way.
CAREER_GUIDANCE = """=== CAREER SENIORITY AND SCOPE (applies to every task) ===
- Identify the candidate by `metadata.title`, not by any past job title.
- The first `professional_experience` entry (AIA, Associate Director) is the most senior and largest leadership role: see its `team_structure`, headcount and budget. Never present Morgan Stanley or any earlier role as the most senior, largest or peak role. Judge seniority by teams, people, budget and ownership, not by title words such as VP or Associate Director. Present the career as a progression.
- Global, regional and local experience is documented in `global_scope` and the role highlights. Treat JD requirements for leading or working with global, regional or multi-country teams and stakeholders as evidenced by it, naming the role concerned, and do not list this as a gap or missing experience. Do not describe every role as global, and do not claim wider line management than the data states.
- Recommendations are all dated 2019 and relate to the Morgan Stanley period. Their number and spread of locations may be cited for that period only, never as evidence about AIA, Bank of America or Edge.
- State strong points as facts and evidence. Never print `global_scope.owner_context` or self-praise adjectives taken from it.
- For roles with leadership requirements, the AIA team-leadership achievement is core evidence.
"""


def build_shared_context_block(jd_text, jd_blueprint_context, profile_context):
    return f"""=== JOB DESCRIPTION ===
{jd_text}

=== OPTIONAL JD BLUEPRINT (use this if present, otherwise infer from JD text) ===
{jd_blueprint_context}

=== CANDIDATE PROFILE (single source of truth — all facts from here only, never invent) ===
{profile_context}

{CAREER_GUIDANCE}"""

SHARED_CONTEXT_BLOCK = build_shared_context_block(jd_text, jd_blueprint_context, profile_context)

# Anthropic prompt caching hashes the FULL prefix up to a cache_control breakpoint —
# system prompt included — so a byte-identical SHARED_CONTEXT_BLOCK only cache-hits
# across calls if the system message is ALSO byte-identical. Scorecard/Resume/Cover
# Letter each need different task rules, so those rules move into each call's own
# user-turn content (after the cache breakpoint) instead of living in the system
# message, which is now this one shared, generic string for all three calls.
SHARED_SYSTEM_PROMPT = (
    "You are an expert executive career-document assistant for candidate John Hau — "
    "acting as recruiter/analyst, resume writer, or cover-letter writer depending on the "
    "task rules given in the user message. Follow those task-specific rules exactly. "
    "ALL facts, figures, dates, and claims must come ONLY from the candidate profile data "
    "provided in the user message — never invent or embellish."
)

# ── v2-only: pre-computed recommendations summary (added 5 Aug 2026, moved out of the
# Cover Letter section 5 Aug 2026 so the Resume can use it too) ────────────────────
# Ground the "social proof" line in real, computed data instead of letting the LLM
# eyeball/re-derive it from 16 raw paragraphs each run — count and theme frequency are
# computed here in Python, not by the model.
RECOMMENDATION_THEME_KEYWORDS = {
    "client-focused":     ["client-focus", "client focus", "client first", "client-first", "put client", "clients first"],
    "detail-oriented":    ["detail-mind", "detailed-mind", "detail oriented", "attention to detail", "detailed,"],
    "dedicated / driven": ["dedicat"],
    "collaborative / strong communicator": ["communicat", "collaborat", "coordinat", "facilitat"],
    "innovative / creative": ["innovat", "creativ"],
    "result-oriented":    ["result-oriented", "result oriented"],
    "trusted / knowledgeable expert": ["knowledgeable", "invaluable", "expertise", " expert"],
}


def build_recommendations_summary(profile):
    recs = profile.get("linkedin_recommendations", [])
    if not recs:
        return None
    count = len(recs)

    def _bucket(relationship):
        rel_l = (relationship or "").lower()
        if "vendor" in rel_l:
            return "vendor"
        if "client" in rel_l:
            return "client"
        return "colleague"

    buckets = {"colleague": 0, "client": 0, "vendor": 0}
    for r in recs:
        buckets[_bucket(r.get("relationship", ""))] += 1

    theme_counts = {}
    for r in recs:
        text_l = (r.get("recommendation") or "").lower()
        for theme, keywords in RECOMMENDATION_THEME_KEYWORDS.items():
            if any(kw in text_l for kw in keywords):
                theme_counts[theme] = theme_counts.get(theme, 0) + 1
    ranked_themes = sorted(theme_counts.items(), key=lambda kv: kv[1], reverse=True)

    relationship_parts = []
    if buckets["colleague"]:
        relationship_parts.append(f"{buckets['colleague']} colleagues/team members")
    if buckets["client"]:
        relationship_parts.append(f"{buckets['client']} clients")
    if buckets["vendor"]:
        relationship_parts.append(f"{buckets['vendor']} vendors")

    theme_lines = "\n".join(f"- {name}: mentioned in {n} of {count}" for name, n in ranked_themes)
    return (
        f"Total recommendations: {count}\n"
        f"Relationship mix: {', '.join(relationship_parts)}\n"
        f"Recurring themes, ranked by how many of the {count} recommendations mention them "
        f"(computed from the actual recommendation text — pick whichever 2-3 are most relevant "
        f"to THIS JD, not always the same fixed set):\n"
        f"{theme_lines}\n"
    )

recommendations_summary = build_recommendations_summary(profile)

# ══════════════════════════════════════════════════════════════════════════════
# TASK 1 — JD SCORECARD (unchanged from v1)
# ══════════════════════════════════════════════════════════════════════════════
scorecard_text = ""
if run_scorecard:
    print("🔍  [1/3] Generating JD Scorecard...")

    SCORECARD_USER = f"""
=== ROLE & TASK RULES (moved out of the system message so it stays a shared, cacheable
    prefix across the Scorecard/Resume/Cover Letter calls in this run — see SHARED_SYSTEM_PROMPT) ===
You are an expert executive recruiter and talent analyst for this task.
Produce a detailed, honest, structured scorecard comparing the candidate to the JD.
Be evidence-based and professional. Never invent facts not present in the profile data.
Use plain text with clear section headers. Derive the scoring criteria dynamically from the specific JD,
focus only on materially relevant requirements, and compute a weighted overall score.
When evidence is adjacent or transferable rather than exact, say so explicitly and do not present it as direct hands-on experience.

=== INSTRUCTIONS ===
Produce a comprehensive JD Match Scorecard with ALL of these sections:

1. ROLE & COMPANY SUMMARY
   Brief overview of the role and what the employer is seeking (3-4 sentences).

2. OVERALL MATCH SCORE
   Format:  XX/100 — [STRONG MATCH / GOOD MATCH / PARTIAL MATCH / WEAK MATCH]
   Followed by one honest paragraph verdict.
   IMPORTANT: compute this as a weighted result from the JD-specific criteria below.
   Do NOT penalise the candidate for criteria that are not actually important in this JD.

3. DYNAMIC SCORING CRITERIA
   - First identify the 8-12 MOST IMPORTANT criteria directly from THIS JD.
   - These criteria MUST change depending on the role. Do not reuse a fixed checklist.
   - Use role-relevant categories only, for example when applicable:
     enterprise architecture, solution/integration design, stakeholder engagement,
     AI innovation, hospitality systems, cyber/compliance, vendor leadership,
     business partnership, programme delivery, people leadership, communication.
   - If the optional JD JSON blueprint exists, use its priorities/criteria/weights as the starting point.
   - If no JSON exists, infer the criteria directly from the raw JD.
   - Use semantic matching, not just exact keyword matching. Example: if the JD asks for cybersecurity,
     and the profile shows IT security, risk, audit, DR, patching, compliance, or resilience work,
     connect those dots clearly as relevant evidence.
   - Reward strong transferable evidence when it is meaningfully adjacent to the JD, but do NOT overstate or invent direct experience.
   - For each criterion provide:
     * Criterion Name
     * Weight (%) based on JD importance — all weights must total 100
     * Score: X/10
     * Evidence: specific proof from john_profile.json
     * Gap: what is missing or weaker versus the JD

4. KEY STRENGTHS
   Bullet list — what clearly matches or exceeds the JD requirements.

5. GAPS & RISKS
   Honest, specific gaps between the candidate profile and JD expectations.

6. TAILORING RECOMMENDATIONS
   a) Resume adjustments — specific wording and framing suggestions
   b) Interview preparation — topics to research, answers to rehearse
   c) Certifications to pursue — quick wins before applying

7. VERDICT
   Should the candidate apply? Competitive positioning. Recommended approach.
"""

    scorecard_text = call_llm(
        SHARED_SYSTEM_PROMPT, SCORECARD_USER, max_tokens=12000, label="Scorecard",
        cacheable_prefix=SHARED_CONTEXT_BLOCK,
    )
    print("  ✓  Scorecard complete")

    if resume_adjustment and resume_adjustments_text is None:
        resume_adjustments_text = extract_resume_adjustments(scorecard_text)
        if not resume_adjustments_text:
            print("  ⚠️  --ResumeAdjustment: could not find a '6a) Resume Adjustments' section in this scorecard")

# ── JD relevance plan (4 Dec 2026) ───────────────────────────────────────────
# One extra call picks the evidence for THIS JD by ID; resume and cover letter
# are then written from picks that were checked against the profile.
relevance_plan = None
plan_warnings = []
if run_resume or run_coverletter:
    print("🎯  Planning JD relevance...")
    _ai_base = ai_base_bullets(template_txt)
    _catalog = highlight_catalog(profile, ROLE_BULLET_CAPS)
    _plan_prompt = build_plan_prompt(profile, _catalog, ROLE_BULLET_CAPS, _ai_base)
    _plan_key = hashlib.sha256((MODEL + SHARED_CONTEXT_BLOCK + _plan_prompt).encode("utf-8")).hexdigest()
    _plan_file = OUT_BASE / "RelevanceReport" / f"PLAN_{employer}{_role_tag}.json"
    _cached = None
    if _plan_file.exists() and not refresh_blueprint:
        try:
            _stored = json.loads(_plan_file.read_text(encoding="utf-8"))
            _cached = _stored["raw"] if _stored.get("key") == _plan_key else None
        except Exception:
            _cached = None
    if _cached:
        print("  ↳ Reusing the saved plan (JD, profile, template and model unchanged)")
    _raw = _cached or call_llm(
        SHARED_SYSTEM_PROMPT, _plan_prompt,
        max_tokens=12000, label="Relevance Plan", response_format={"type": "json_object"},
        cacheable_prefix=SHARED_CONTEXT_BLOCK,
    )
    try:
        _parsed = extract_json_object(_raw)
    except Exception as exc:
        print(f"  ↳ Repairing malformed relevance plan JSON ({exc})")
        _parsed = repair_json_with_llm(_raw, label="Relevance Plan Repair")
    _plan_file.parent.mkdir(parents=True, exist_ok=True)
    _plan_file.write_text(json.dumps({"key": _plan_key, "raw": _raw}, ensure_ascii=False), encoding="utf-8")
    relevance_plan, plan_warnings = validate_plan(_parsed, profile, _catalog, ROLE_BULLET_CAPS, _ai_base, _AUTOGEN_RE)
    for _w in plan_warnings:
        print(f"  ⚠️  {_w}")
    print(f"  ✓  Plan: {len(relevance_plan['requirements'])} requirements, "
          f"{len(relevance_plan['uncovered'])} without evidence")

# ══════════════════════════════════════════════════════════════════════════════
# TASK 2 — TAILORED RESUME (v2: SMART + bold-markup)
# ══════════════════════════════════════════════════════════════════════════════
resume_text = ""
if run_resume:
    print("📝  [2/3] Generating Tailored Resume...")

    RESUME_TASK_RULES = (
        "=== ROLE & TASK RULES (moved out of the system message so it stays a shared, cacheable\n"
        "    prefix across the Scorecard/Resume/Cover Letter calls in this run — see SHARED_SYSTEM_PROMPT) ===\n"
        "You are a top 0.1% executive resume writer specialising in senior IT roles for this task: concise, sharp, zero repetition, no filler. "
        "Rules you MUST follow:\n"
        "1. ALL facts, figures, dates, and claims come ONLY from the candidate profile — never invent or embellish.\n"
        "2. Mirror the reference template layout EXACTLY: same section headers in the same order, same separators, same bullet style. Add NO other sections (no relevance bridge, no separate technical skills section), even if the JD blueprint or any guidance asks for one.\n"
        "3. Tailor bullet wording to echo the JD language without distorting facts.\n"
        "4. Use semantic alignment for related skills, but NEVER claim direct hands-on experience with named systems, standards, tools, or industries unless they appear explicitly in the profile data.\n"
        "5. If the JD asks for hospitality/PMS/POS/PCI or other domain-specific items not explicitly in the profile, position John's background as transferable or adjacent experience only.\n"
        "6. The `AI & AUTOMATION HIGHLIGHTS` section is FIXED: use the four bullets given under AI HIGHLIGHTS TO USE, verbatim and in that order. Never mention, hint at or imply that any AI tool or platform of the candidate generates, tailors, drafts, scores or matches resumes, cover letters, scorecards or job descriptions. The Ask Career AI site may only be described as a place where anyone can ask about the candidate's work experience.\n"
        "7. Make the resume balanced: show both technical depth and leadership/soft skills supported by the profile.\n"
        "8. Every achievement bullet must be written in SMART form (Specific, Measurable, Achievable, Relevant, Time-bound). Wrap EVERY distinct quantifiable figure in the bullet in double asterisks — percentages, dollar/HK$ amounts, headcounts, device/user counts, time savings, etc. — no cap on how many per bullet; bold every one that appears, but never wrap overlapping or adjacent text as a single run. The reference template shows this convention in a few of its bullets; follow that pattern for every bullet you write.\n"
        "9. Within each role, order bullets by impact — lead with the most quantified, highest-impact achievements first, descending to more routine/supporting bullets last.\n"
        "10. When choosing which achievements fill a company's fixed bullet budget, JD relevance is the primary filter — but when multiple candidate highlights are comparably relevant to the JD, prefer the ones with larger quantified impact (bigger $ savings/revenue, larger user/team/device counts, wider organizational scope) over more routine ones. Never include a highly-quantified but JD-irrelevant bullet ahead of a genuinely JD-relevant one just because its number is bigger — relevance always wins ties in the other direction too.\n"
        "11. Preserve the exact company order from the candidate profile's `professional_experience` array (most recent role first, exactly as listed) — never reorder, merge, or resequence companies relative to that array.\n"
        "12. Never state or imply a number of years or decades of total experience (no '25+ years', no 'over two decades'); write 'extensive experience'. For a single role's tenure give no duration at all — the dates already show it.\n"
        "13. Weave visible people-management evidence into the most recent 2-3 roles specifically (not just a generic soft-skills line) — team leadership, mentoring/coaching, hiring or onboarding, performance management, career development, org design — using only what the profile actually documents (e.g. leading a team of 50+, coaching teams across multiple countries, mentorship and team development).\n"
        "14. Output ONLY the resume text — no preamble, no explanation, no markdown code fences (the ** bold markers from rule 8 are the one exception — those are expected).\n"
        "15. Professional Summary company references: (a) when naming companies in a list (e.g. \"...financial institutions including X, Y, Z...\"), list them in the exact same order as `professional_experience` in the candidate profile (most recent first) — do NOT copy the reference template's fixed company order verbatim. (b) The Professional Summary opens with the `metadata.title` identity and the AIA role (the first paragraph MUST state its number of operational teams and its total headcount, e.g. teams and '50+ people'), then shows the progression through earlier roles (list them as 'earlier roles at ...'; never write 'progressed through' before a most-recent-first list); choose the supporting achievements to fit THIS JD.\n"
        + ("16. A RECOMMENDATIONS SUMMARY block may be supplied below (pre-computed, real counts — never invent a different number or theme). If present, weave ONE brief sentence of social proof into the Professional Summary (2nd or 3rd sentence) citing the exact total-recommendations count and choosing whichever 2-3 listed themes are most relevant to THIS JD's priorities — do not always pick the same fixed themes across different JDs, and do not name individual recommenders or quote a specific recommendation verbatim unless the block explicitly provides a quotable line.\n" if recommendations_summary else "")
        + ("17. Recruiter resume-adjustment guidance (below) may be supplied — it comes from this JD's own Match Scorecard. Apply it ONLY to wording, emphasis, section framing, and which existing facts get foregrounded. It must NEVER be used to introduce a fact, figure, project, or claim that is not already present in the candidate profile data — the guidance changes how real facts are presented, never what the facts are. Never print the guidance verbatim or add a visible \"Resume Adjustments\" heading.\n" if resume_adjustment else "")
        + "18. CROSS-SECTION DEDUPLICATION (non-negotiable): the SAME achievement, project, or quantified figure must not appear more than once across the Professional Summary, Core Competencies, the AI & AUTOMATION HIGHLIGHTS section, and the Professional Experience bullets — each distinct achievement is stated in exactly ONE place. If an achievement is highlighted in the Professional Summary, do NOT also write it as a Professional Experience bullet under its company (pick a different bullet for that company/slot instead) — and vice versa. If an AI/automation achievement (e.g. an ITSM/ETL automation project, hours saved, FTE saved) is already covered in the AI & AUTOMATION HIGHLIGHTS section (per rule 6), do NOT also select a Professional Experience bullet at that company restating the same figures — choose a different, non-overlapping bullet for that company/slot instead. AI & AUTOMATION HIGHLIGHTS itself stays fixed per rule 6; this rule only prevents the same fact reappearing a second time elsewhere. This applies even when reworded; do not just paraphrase the same fact to make it look different.\n"
    )

    resume_adjustment_block = (
        f"""
=== RECRUITER RESUME-ADJUSTMENT GUIDANCE (from this JD's own Match Scorecard — apply per rule 17; never invent a fact to satisfy it) ===
{resume_adjustments_text}
"""
        if resume_adjustments_text else ""
    )

    resume_recommendations_summary_block = (
        f"""
=== RECOMMENDATIONS SUMMARY (pre-computed from profile.linkedin_recommendations — apply per rule 16; never invent a different count or theme) ===
{recommendations_summary}
"""
        if recommendations_summary else ""
    )

    RESUME_USER_PREFIX = f"""
{RESUME_TASK_RULES}
{resume_recommendations_summary_block}
=== REFERENCE RESUME TEMPLATE (layout/format exemplar ONLY — headers, separators, bullet style; never a source of facts or which achievements to include, see rule 6 for the one section this is called out on explicitly) ===
{template_txt}
"""

    plan_ai_block = "\n".join(relevance_plan["ai"])
    plan_soft_block = "\n".join(soft_lines(relevance_plan))
    RESUME_USER = f"""{resume_adjustment_block}
{plan_block(relevance_plan, profile)}
=== AI HIGHLIGHTS TO USE ===
{plan_ai_block}

=== SOFT SKILLS TO USE ===
{plan_soft_block}

=== INSTRUCTIONS ===
Write a complete tailored resume for John Hau targeting the role above.

Layout rules:
- LENGTH IS A HARD LIMIT: the finished document must fit within 4 pages, aiming for about 3. Write 1,300-1,600 words in total.
- Sections, in exactly this order and with exactly these headers: contact header, PROFESSIONAL SUMMARY, CORE COMPETENCIES & TECHNICAL EXPERTISE, AI & AUTOMATION HIGHLIGHTS, PROFESSIONAL EXPERIENCE, SOFT SKILLS, EDUCATION & TECHNICAL CERTIFICATIONS, ADDITIONAL INFORMATION. No other sections.
- The <angle bracket> items in the template are placeholders: replace them, never print them
- First infer the 5-8 most important themes from THIS JD (technical, leadership, business, industry, and interpersonal)
- PROFESSIONAL SUMMARY: two short paragraphs, no more than 110 words together, built on those themes using only profile evidence
- Follow rule 15(a) for the summary's company list order; open with the AIA role and show progression (rule 15(b))
{"- If a RECOMMENDATIONS SUMMARY block was supplied above, add one short social-proof sentence to the Professional Summary using its real count (see rule 16)" if recommendations_summary else ""}
- CORE COMPETENCIES & TECHNICAL EXPERTISE: exactly 6 bullets, one per heading in the relevance plan, each "**Theme:** skills", no more than 25 words each, covering technical and governance strengths (soft skills have their own section). List only skills, tools and products that appear in the profile data
- BULLET COUNT RULES (non-negotiable):
    * 1st company (most recent):  exactly 10 bullets
    * 2nd company:                exactly 10 bullets
    * 3rd company:                exactly 8 bullets
    * 4th company:                exactly 8 bullets
    * 5th company:                exactly 4 bullets
    * 6th company (Siemens):      exactly 2 bullets, one line each (max 18 words)
    * 7th company (Alco):         exactly 2 bullets, one line each (max 18 words)
- Each role starts with ONE line, exactly: Company — Role title (team size) | Mon YYYY – Mon YYYY   (use the profile's own dates; no markdown, no bold)
- Each experience bullet: "* **Short Label:** one SMART sentence" of no more than 28 words — action, scope, measurable result. One achievement per bullet, no stacked clauses, no tool lists
- Cut repetition: never restate a skill, figure, team size or outcome already said elsewhere (see rule 18); do not repeat the same opening verb in one role
- Company order must match `professional_experience` exactly, most recent first (see rule 11)
- Write exactly one bullet per achievement selected in the relevance plan, in the plan's order (this replaces rules 9 and 10). Use only the facts and figures of that achievement; echo the JD's language where it honestly fits. The Short Label should name the JD need it answers
- Use semantic matching to connect related evidence from the profile to the JD, but do NOT convert adjacent evidence into unsupported exact claims (never claim a product, standard or system the profile does not mention, even if the JD asks for it)
- Show people management through the achievements themselves (see rule 13)
- SOFT SKILLS: copy the lines given under SOFT SKILLS TO USE
- Never state or imply a number of years or decades of total experience (no '25+ years', no 'over two decades'); write 'extensive experience'. For a single role's tenure give no duration at all — the dates already show it.
- Never mention, hint at or imply that any AI tool or platform of the candidate generates, tailors, drafts, scores or matches resumes, cover letters, scorecards or job descriptions. The Ask Career AI site may only be described as a place where anyone can ask about the candidate's work experience.
- EDUCATION & TECHNICAL CERTIFICATIONS: at most 4 lines, only the most relevant items from the profile
- ADDITIONAL INFORMATION: languages and availability from profile data
- Every achievement bullet: SMART form, every distinct quantifiable figure **bolded** (see rule 8)
- Never volunteer a weakness, gap, limitation or how recent an experience is; present only what the candidate has done
- Write a plain "&" — never "\\&" or any other backslash escape
- One blank line between sections and between roles, none directly under a header, none inside the contact block
{"- If recruiter resume-adjustment guidance was supplied above, weave it in naturally (headline framing, which bullets/section lead) — do not quote it or add a visible heading for it (see rule 17)" if resume_adjustments_text else ""}
"""

    resume_text = call_llm(
        SHARED_SYSTEM_PROMPT, RESUME_USER_PREFIX + RESUME_USER, max_tokens=20000, label="Resume",
        cacheable_prefix=SHARED_CONTEXT_BLOCK,
    )
    resume_text = strip_markdown_escapes(resume_text)
    resume_text = enforce_section(resume_text, AI_SECTION_TITLE, relevance_plan["ai"], "PROFESSIONAL EXPERIENCE")
    resume_text = enforce_section(resume_text, SOFT_TITLE, soft_lines(relevance_plan), "EDUCATION & TECHNICAL CERTIFICATIONS")
    resume_text = cap_role_bullets(resume_text)
    resume_text = soften_experience_years(resume_text)
    resume_text = tighten_contact_header(resume_text)
    resume_text = normalize_blank_lines(resume_text)
    warn_if_autogen_mentioned(resume_text, "Resume")
    if document_problems(resume_text):
        print(f"  ⚠️  Resume may mention a weakness — review: {document_problems(resume_text)}")
    for _w in check_experience_figures(resume_text, relevance_plan):
        plan_warnings.append(_w)
        print(f"  ⚠️  {_w}")
    word_count = len(resume_text.split())
    if word_count > RESUME_WORD_WARN:
        print(f"  ⚠️  Resume is {word_count} words (> {RESUME_WORD_WARN}) — check it fits 4 pages")
    print(f"  ✓  Resume complete ({word_count} words)")

# ══════════════════════════════════════════════════════════════════════════════
# TASK 3 — COVER LETTER (v2: bold-markup + no "27 years")
# ══════════════════════════════════════════════════════════════════════════════
coverletter_text = ""
if run_coverletter:
    print("✉️   [3/3] Generating Cover Letter...")

    # Extract contact details from profile metadata for the letter header
    meta     = profile.get("metadata", {})
    name     = meta.get("name", "John Hau")
    location = meta.get("location", "Hong Kong SAR")
    phone    = meta.get("phone", "+852 5722 2007")
    email    = meta.get("email", "haujon001@gmail.com")
    linkedin = meta.get("linkedin", "linkedin.com/in/johnhau")
    website  = "https://askcareer-ai.com"
    today    = datetime.now().strftime("%d %B %Y")

    COVERLETTER_TASK_RULES = (
        "=== ROLE & TASK RULES (moved out of the system message so it stays a shared, cacheable\n"
        "    prefix across the Scorecard/Resume/Cover Letter calls in this run — see SHARED_SYSTEM_PROMPT) ===\n"
        "You are a professional executive cover letter writer with deep expertise in senior technology leadership roles for this task. "
        "Adapt the tone and emphasis to the specific JD and company context provided. "
        "Rules:\n"
        "1. ALL claims and achievements must come ONLY from the candidate profile data provided — no fabrication.\n"
        "2. Write in first person, confident executive tone, not generic or templated.\n"
        "3. The letter is led by THIS JD, not by a fixed recipe: 4 or 5 tight paragraphs plus sign-off, on a SINGLE printed page, about 300-400 words of body text. "
        "Open with the candidate's strongest evidence for the top requirement in the relevance plan; each following paragraph answers one or two further high-priority requirements with the best selected achievements. "
        "Group by requirement, not company by company; there is no need to name every employer. Draw evidence only from the 5 most recent `professional_experience` entries. Close with availability and a call to action.\n"
        "4. Use semantic matching to connect adjacent experience from the profile to the JD without overstating direct domain experience.\n"
        "5. Never claim direct experience with named domain-specific tools, standards, or industries unless they are explicitly present in the profile data.\n"
        "6. Do NOT use generic phrases like 'I am writing to apply for'. Open with impact.\n"
        "7. Wrap EVERY distinct quantifiable figure mentioned anywhere in the letter in double asterisks — percentages, dollar amounts, headcounts, user/device counts, time savings, etc., e.g. '**delivering HK$3.5M in savings**' or '**supporting 80,000 users**' — no cap on how many, bold every one that appears, but never bold a whole sentence.\n"
        "8. Whenever a specific job title is named together with a company (e.g. 'Associate Director of Infrastructure Services at AIA', 'VP, Asia Manager at Morgan Stanley'), wrap the title phrase itself in double asterisks too — do this consistently for every company/title mention in the letter, not just one.\n"
        "9. Do not state the exact computed years-of-experience figure (e.g. '27 years' or '27.33 years'). A rounded, approximate figure like '25+ years' is acceptable if it strengthens positioning, but default to 'extensive years'/'extensive experience' when no rounding is natural. For any SINGLE company's tenure, never use a precise decimal duration (e.g. '9.5 years') — use a rounded phrase like 'nearly a decade' or a whole-number-plus figure instead.\n"
        "10. The header block is ONLY: candidate name, location, phone | email, LinkedIn, website — one line each, no blank lines between them. Do NOT include a date line, a recipient name line ('Hiring Manager'), or a company name line anywhere before the salutation. Go directly from the header block to 'Dear Hiring Manager,'.\n"
        "11. Output ONLY the cover letter text — no preamble, no commentary (the ** bold markers from rules 7-8 are the one exception — those are expected).\n"
        + ("12. A RECOMMENDATIONS SUMMARY block may be supplied below (real counts — never invent a different number or theme). It is optional: use one short sentence only where it supports a JD requirement, never as a paragraph of its own.\n" if recommendations_summary else "")
        + ("13. Recruiter resume-adjustment guidance (below) may be supplied — it comes from this JD's own Match Scorecard. Apply it ONLY to tone, emphasis, and which existing achievements get foregrounded. It must NEVER be used to introduce a fact, figure, project, or claim that is not already present in the candidate profile data. Never print the guidance verbatim or add a visible heading for it.\n" if resume_adjustment else "")
        + "16. Never mention, hint at or imply that any AI tool or platform of the candidate generates, tailors, drafts, scores or matches resumes, cover letters, scorecards or job descriptions. The Ask Career AI site may only be described as a place where anyone can ask about the candidate's work experience.\n"
        + "17. Never state or imply a number of years or decades of total experience (no '25+ years', no 'over two decades'); write 'extensive experience'. For a single role's tenure give no duration at all — the dates already show it. This overrides rule 9.\n"
        + "14. CROSS-PARAGRAPH DEDUPLICATION (non-negotiable): each achievement or figure appears in exactly one paragraph, even if reworded.\n"
        + "18. Never volunteer a weakness, gap, limitation, what the candidate has not done, how recent an experience is, or a promise to learn. Silence on anything without evidence.\n"
        + "15. Never restate, paraphrase, or summarize the employer's own business description, mission, or the JD's stated requirements/wants back to the reader anywhere in the letter — the hiring manager already knows their own company and their own job posting. Every sentence must be evidence about the candidate's fit, never a restatement of what the JD said it wants.\n"
    )

    # Derive employer display name from employer slug (e.g. MandarinOriental -> Mandarin Oriental)
    import re as _re
    employer_display = _re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', employer)  # CamelCase -> spaced
    role_display     = role_slug.replace('_', ' ')                      # slug -> readable

    coverletter_adjustment_block = (
        f"""
=== RECRUITER RESUME-ADJUSTMENT GUIDANCE (from this JD's own Match Scorecard — apply per rule 13; never invent a fact to satisfy it) ===
{resume_adjustments_text}
"""
        if resume_adjustments_text else ""
    )

    recommendations_summary_block = (
        f"""
=== RECOMMENDATIONS SUMMARY (pre-computed from profile.linkedin_recommendations — apply per rule 12; never invent a different count or theme) ===
{recommendations_summary}
"""
        if recommendations_summary else ""
    )

    COVERLETTER_USER = f"""
{COVERLETTER_TASK_RULES}
{plan_block(relevance_plan, profile, include_resume_sections=False)}
{coverletter_adjustment_block}{recommendations_summary_block}
=== LETTER HEADER DETAILS ===
Name     : {name}
Location : {location}
Phone    : {phone}
Email    : {email}
LinkedIn : {linkedin}
Website  : {website}
(Context only, do not print as header lines — Date: {today}, Hiring Company: {employer_display})

=== INSTRUCTIONS ===
Write a formal executive cover letter for John Hau applying for the {role_display} role
at {employer_display}.

Structure:
- Letter header block, exactly these lines with no blank lines between them: Name / Location / Phone | Email / LinkedIn / Website
- No date line, no recipient name line, no company name line
- Salutation: Dear Hiring Manager,
- 4 JD-led paragraphs as described in rule 3, plus sign-off, on ONE printed page: no more than 340 words from the salutation to the signature
- Professional sign-off

Content comes from the relevance plan above: its highest-priority requirements, answered with its selected achievements.
- Bold every distinct quantified achievement and every company/title mention (see rules 7-8)
- Do not state an exact years-of-experience number anywhere (see rule 9)
- No date/recipient-name/company lines before the salutation (see rule 10)
- No achievement/figure may repeat across paragraphs, and never restate the employer's own business/JD back to them (see rules 14-15)
{"- A RECOMMENDATIONS SUMMARY is available: use at most one sentence of it, only where it supports a requirement (see rule 12)" if recommendations_summary else ""}
{"- If recruiter resume-adjustment guidance was supplied above, weave it into tone/emphasis only — do not quote it or add a visible heading for it (see rule 13)" if resume_adjustments_text else ""}
"""

    coverletter_text = call_llm(
        SHARED_SYSTEM_PROMPT, COVERLETTER_USER, max_tokens=8000, label="Cover Letter",
        cacheable_prefix=SHARED_CONTEXT_BLOCK,
    )
    _issues = document_problems(coverletter_text)
    if _issues or cover_body_words(coverletter_text) > COVER_BODY_MAX_WORDS:
        print(f"  ↻  Rewriting cover letter ({cover_body_words(coverletter_text)} words; weakness wording: {_issues or 'none'})")
        coverletter_text = call_llm(
            SHARED_SYSTEM_PROMPT,
            COVERLETTER_USER + "\n=== PREVIOUS DRAFT TO FIX ===\n" + coverletter_text
            + f"\n=== FIX ===\nRewrite it in 4 paragraphs, at most 320 words from salutation to signature. Delete every mention of gaps or limits {_issues}. Output only the letter.\n",
            max_tokens=8000, label="Cover Letter rewrite", cacheable_prefix=SHARED_CONTEXT_BLOCK,
        )
    coverletter_text = strip_markdown_escapes(coverletter_text)
    coverletter_text = soften_experience_years(coverletter_text)
    coverletter_text = clean_coverletter_header(coverletter_text, employer_display)
    coverletter_text = normalize_blank_lines(coverletter_text)
    warn_if_autogen_mentioned(coverletter_text, "Cover letter")
    if document_problems(coverletter_text):
        print(f"  ⚠️  Cover letter still mentions a weakness — review: {document_problems(coverletter_text)}")
    if cover_body_words(coverletter_text) > COVER_BODY_MAX_WORDS:
        print(f"  ⚠️  Cover letter is {cover_body_words(coverletter_text)} words — check it fits one page")
    print("  ✓  Cover Letter complete")

# ══════════════════════════════════════════════════════════════════════════════
# WRITE OUTPUT FILES
# ══════════════════════════════════════════════════════════════════════════════
# Create all output dirs (txt + docx/pdf companion folders)
for d in [OUT_DIR_SCORECARD, OUT_DIR_RESUME, OUT_DIR_COVER]:
    d.mkdir(parents=True, exist_ok=True)
# Ensure sibling docx/pdf dirs also exist for future use
for subtype in ["ScoreCard", "resume", "CoverLetter"]:
    for fmt in ["docx", "pdf"]:
        (OUT_BASE / subtype / fmt).mkdir(parents=True, exist_ok=True)

generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
print("\n💾  Writing output files...")

if run_scorecard and scorecard_text:
    # Scorecard header format is unchanged from v1 (out of scope for this pass)
    header = (
        f"JD MATCH SCORECARD — {employer.upper()} | {role_slug.replace('_', ' ').upper()}\n"
        f"Generated : {generated_at}  |  Model: {MODEL}\n"
        f"Source JD : {jd_path.stem.replace('_', ' ')}\n"
        f"Profile   : src/data/john_profile.json\n"
        f"Candidate : John Hau\n"
        + "=" * 72 + "\n\n"
    )
    OUT_SCORECARD.write_text(header + scorecard_text, encoding="utf-8")
    print(f"  ✅  Scorecard   → {OUT_SCORECARD.relative_to(ROOT)}")
    maybe_convert_to_docx(OUT_SCORECARD, "Scorecard")

if run_resume and resume_text:
    # v2: no "TAILORED RESUME —" prefix, no Generated/Profile lines
    resume_header = (
        f"{employer.upper()} | {role_slug.replace('_', ' ').upper()}\n"
        + "=" * 72 + "\n\n"
    )
    OUT_RESUME.write_text(resume_header + resume_text, encoding="utf-8")
    print(f"  ✅  Resume      → {OUT_RESUME.relative_to(ROOT)}")
    maybe_convert_to_docx(OUT_RESUME, "Resume")

if run_coverletter and coverletter_text:
    # v2: title prefix kept, Generated/Profile lines removed
    cl_header = (
        f"COVER LETTER — {employer.upper()} | {role_slug.replace('_', ' ').upper()}\n"
        + "=" * 72 + "\n\n"
    )
    OUT_COVERLETTER.write_text(cl_header + coverletter_text, encoding="utf-8")
    print(f"  ✅  Cover Letter → {OUT_COVERLETTER.relative_to(ROOT)}")
    maybe_convert_to_docx(OUT_COVERLETTER, "Cover Letter")

if relevance_plan:
    report_dir = OUT_BASE / "RelevanceReport"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"RELEVANCE_{employer}{_role_tag}_{DATE_STAMP}.md"
    report_path.write_text(
        report_text(relevance_plan, profile, f"{employer} | {role_slug.replace('_', ' ')}", plan_warnings),
        encoding="utf-8")
    print(f"  ✅  Relevance report → {report_path.relative_to(ROOT)}")

print(f"\n  Output folder: data_processed/{employer}/")

print(f"\n{'='*60}")
print("  ALL DONE")
print(f"{'='*60}")
print(f"\n  How to run this script:")
print(f"  python scripts/jd_scorecard_resume_v2.py")
print(f"  python scripts/jd_scorecard_resume_v2.py \"data_raw/jd/txt/AnotherJD.txt\"")
print(f"  python scripts/jd_scorecard_resume_v2.py --scorecard-only")
print(f"  python scripts/jd_scorecard_resume_v2.py --resume-only")
print(f"  python scripts/jd_scorecard_resume_v2.py --coverletter-only")
print(f"  python scripts/jd_scorecard_resume_v2.py --batch")
print(f"  python scripts/jd_scorecard_resume_v2.py --batch --force")
print(f"  python scripts/jd_scorecard_resume_v2.py --refresh-blueprint")
print(f"  python scripts/jd_scorecard_resume_v2.py --ResumeAdjustment  (apply this JD's scorecard 6a guidance)")
print(f"  python scripts/jd_scorecard_resume_v2.py --pdf           (also write PDFs next to the docx files)")
print(f"  python scripts/jd_scorecard_resume_v2.py --docx-to-pdf=<docx file or folder>  (convert existing docx only)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=sonnet    (default, Claude Sonnet 5.5)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=deepseek  (DeepSeek Flash - cheap)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=deepseekpro  (DeepSeek Pro - deep thinking)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=haiku     (Claude Haiku 5.5 - cheapest Claude)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=gemini    (legacy: Gemini Flash Lite preview)")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=custom --model=<id> --provider=openrouter|deepseek")
print(f"  python scripts/jd_scorecard_resume_v2.py --llm=sonnet --api-key=<key>  (bring your own key)")
