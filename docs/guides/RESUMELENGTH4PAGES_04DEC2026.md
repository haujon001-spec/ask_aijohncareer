# Shorter resumes (4 pages max) — 4 Dec 2026

## What changed (`scripts/jd_scorecard_resume_v2.py`)
- Sections, in order: contact header, Professional Summary, Core Competencies & Technical Expertise (6 bullets), AI & Automation Highlights, Professional Experience, Education & Technical Certifications, Additional Information. The relevance bridge, technical skills, soft skills and earlier-roles sections are gone.
- Bullets per role: 7 / 6 / 5 / 5 / 4 (was 12 / 12 / 10 / 10 / 8 plus earlier roles). Extra bullets are trimmed in code. Target 900-1,200 words; the run warns above 1,500.
- AI section is fixed at four achievements and is copied from the template, overwriting whatever the model writes. **To change those four bullets, edit the template.**
- Backslash escapes (`\&`, `\~`) are stripped from resume and cover-letter output. Existing files were left as they are.
- Resume header shows the role with spaces instead of underscores.

## Template
`data_raw/resume/txt/JohnHauResumeTemplate_V3_20261204.md` (placeholders plus the fixed AI bullets). The old `JohnHauResume2026_MorganStanley.md` is unchanged. `data_raw/` is gitignored, so **the template is not in git and must be copied to the VPS together with the two scripts**; the script exits if it is missing.

## Word layout (`scripts/docx_render.py`)
Resumes with role lines written as `Company — Title | Mon YYYY – Mon YYYY` get the compact layout (0.6" margins, 10 pt, navy headings, two-column role headers). Older resumes, cover letters and scorecards render as before.

## Verified (Goldman Sachs JD, Sonnet)
- Resume: 3 pages in Word, 1,140 words, no `\&`, no W365 claim, no leftover placeholders. All numbers found in `john_profile.json`; spot-checked tool names are in the profile.
- Cover letter: regenerated, no `\&`.
- Bullet caps, AI-section overwrite/insert and escape stripping tested offline.
- Old 5 Nov resume, cover letter and scorecard txt produce identical document XML with the old and new renderer.
- Not tested: a run through the portal UI, `--pdf`, other JDs, DeepSeek/Haiku, the VPS.

## Rollback
`archive/jd_scorecard_resume_v2.py.20261204_V1.bak`, `archive/docx_render.py.20261204_V1.bak`.

## Not deployed
VPS deploy and git commit wait for the user's review of the new resume.

## Round 2 (4 Dec 2026, afternoon) — supersedes the section list, bullet budget and AI bullets above
- Bullets per role: AIA 10, Bank of America 10, Edge 7, Morgan Stanley 7, Merrill Lynch 4, Siemens 2, Alco 2. All dates shown. Merrill period in `john_profile.json` is now `May 1998 – Aug 2007`.
- New SOFT SKILLS section (3 bullets) before Education.
- AI section (in the template): crypto trading platform, AI Breeds Portal, Ask Career AI, Hanoi 36 (live per user: QR web form, vouchers, scheduled Google Sheets sync, portal dashboard, daily email and notifications).
- Resume and cover letter must not mention document generation/JD matching; the run warns if wording slips through. No total years of experience ("extensive experience"); enforced in prompt and in code.
- Underscores replaced by spaces in scorecard and cover-letter titles and the scorecard "Source JD" line (file names unchanged).
- Verified on Goldman Sachs: resume 4 pages (page 4 holds only the last few lines), 1,471 words, bullet counts exact, experience numbers all found in the profile; cover letter 1 page. Scorecard title change not exercised by a run.
- Backups: `archive/*.20261204_V2.bak`; first-run outputs in `archive/goldman_04DEC2026_run1/`.

## Deployed to VPS (4 Dec 2026) — supersedes "Not deployed" above
- AI Breeds bullet now says 2 AI providers (template; `john_profile.json` project entry not changed).
- Copied both scripts + template (sha256 matched), rebuilt `jd-api` only. On the VPS profile only the Merrill Lynch period was changed, because that profile has newer edits than the laptop.
- Verified: containers healthy; `/`, `/portal`, `/api/health`, `/jd-api/api/health` = 200; a Goldman resume run inside a throwaway `jd-api` container (temp output folder, since removed) gave the new layout, exact role lines, 2 providers, no `\&`. Page count not checkable on Linux; cover letter not run on the VPS.
- Rollback: image tag `john-career-copilot-jd-api:pre_resume4p`; files in `/root/backup_pre_resume4p_20261204/`.

## Two providers everywhere (4 Dec 2026) — supersedes the "profile entry not changed" note
AI Breeds wording in `john_profile.json` (laptop and VPS, targeted edit) now says two-provider fallback, and the named five-provider chain was removed. `tech_stack` provider names left as they were. Backups: `archive/john_profile.json.20261204_V4.bak`; VPS `/root/backup_pre_two_providers_20261204/`.

## JD-driven selection (4 Dec 2026) — supersedes the fixed AI text, soft-skill and cover-letter recipe notes above
- New `scripts/resume_relevance.py` (added to `Dockerfile.jd-api`). One extra LLM call per JD picks achievements by ID, competency headings, soft skills (only exact profile strings) and the order/wording of the same four AI highlights (template holds the approved facts; new figures are rejected).
- Resume and cover letter share the saved plan: `data_processed/<Employer>/RelevanceReport/PLAN_*.json`, with a readable `RELEVANCE_*.md` (never send it to an employer).
- Bullets per role: 10 / 10 / 8 / 8 / 4 / 2 / 2.
- Cover letter is led by the JD (4 paragraphs, one page); it is rewritten once if too long or if it volunteers a weakness.
- Fixed silent truncation: the profile was cut at 100,000 characters (soft skills, languages lost) and the JD blueprint at 6,000. Over-limit is now an error.
- Hanoi 36 added to `john_profile.json` `ai_projects` (laptop only so far).
- Verified (Sonnet) on Goldman Sachs and Citi: resumes 4 pages, cover letters 1 page, bullet counts exact; the two jobs shared 12 of 44 selected achievements in the first run. Not tested: portal run, DeepSeek/Haiku, VPS.
- Backups: `archive/*.20261204_V5.bak`, `archive/dynamic_04DEC2026_run1/`. Not committed or deployed.

## JD-driven selection deployed (4 Dec 2026) — supersedes "Not committed or deployed"
`jd-api` rebuilt with the two scripts and `Dockerfile.jd-api`; Hanoi 36 appended to the VPS profile (nothing else changed). Verified with a throwaway Goldman resume + cover letter run in a `jd-api` container: bullets 10/10/8/8/4/2/2, soft skills from the profile, letter 321 words from salutation, shared plan reused, no errors; site and health checks 200. Page counts not checkable on Linux. Rollback: image `john-career-copilot-jd-api:pre_dynamic`, files in `/root/backup_pre_dynamic_20261204/`.
