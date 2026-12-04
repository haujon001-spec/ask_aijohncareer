# Gap correction (fix a false scorecard gap) — 5 Nov 2026

## What it does
On the **Reports** step (John's profile only, `/portal`), a new card "Is a gap not really true?" lists each gap from the scorecard. Under each gap, **"This gap is wrong — fix it"** starts a short correction flow:

1. You describe in your own words what you actually did (typos are fine).
2. If the note is too vague, the LLM asks at most 2 follow-up questions (one round).
3. The LLM drafts polished, recruiter-ready profile additions (SMART bullet with a bolded key phrase, JD terminology where it honestly maps) and shows them with "Based on your words: …".
4. **You review, then Approve or Reject.**
   - **Approve & regenerate:** copies today's current Scorecard/Resume/Cover Letter for that JD to `backup/gapfix-outputs/<timestamp>/`, backs up and updates `src/data/john_profile.json` (existing version history, restorable in the Profile tab), then re-runs Scorecard + Resume + Cover Letter with the same model.
   - **Reject:** the pending draft is deleted; nothing is written.

## Guard-rails
- The LLM may polish wording only. Every proposal needs a `groundingQuote` that is found verbatim in *your* messages, or it is rejected server-side.
- Level of involvement is preserved ("led / guided / governed" is never turned into "built / deployed").
- Near-duplicates of existing profile content are rejected. The draft may honestly say a gap is only partly closed.
- `/portal2` (other profiles) does not show this card.

## Files
- `backend/api/profile.js` — `POST /api/profile/gap-correction/propose`, `DELETE /api/profile/gap-correction/:proposalId`, `POST /api/profile/gap-correction/backup-outputs`; approval reuses `POST /api/profile/update-from-resume/approve`.
- `src/components/JDPortal/GapChallenge.jsx` (new), `JDReportsStep.jsx`, `JDWizard.jsx`, `JDRunStep.jsx` (passes `customModel` on), `src/utils/jdApi.js`.
- Backups of the previous versions: `archive/*.20261105_V1.bak`.

## Verified (5 Nov 2026)
Backend, on a throwaway no-auth server with a real Haiku call using the Goldman Sachs JD and the W365 gap: draft returned with exact identity match and verbatim grounding; Reject deleted the pending file; output backup copied 6 files; profile unchanged. Browser click-through and a full Approve + regenerate run: see next-session.md.

## Committed + deployed to the VPS (4 Dec 2026)
Commit `3a476b3`. Six files copied (sha256 verified), `jd-api` and `app` rebuilt. Live: containers healthy, new routes return 401 without login, the page bundle contains the new button text, no errors in logs. Deployed at the user's request **before** the logged-in click-through and a full approve-and-regenerate run. Rollback: image tags `john-career-copilot-{app,jd-api}:pre_gapfix`, files in `/root/backup_pre_gapfix_20261204/`; profile changes are restorable from the Profile tab.
