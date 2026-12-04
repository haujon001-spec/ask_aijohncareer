# CLAUDE.md — ask_aijohncareer

**Strict rule: read and follow `soul.md` in this folder before doing anything else.** It is the project constitution and it wins over any default behaviour.

The parts that bite most often:

1. **Never overwrite a working file.** Create a new dated version (`<name>_V<n>_YYYYMMDD.<ext>`) and back the previous one up first as `archive/<file>.YYYYMMDD_V<n>.bak` (soul.md §8.1 golden rule).
2. **No hallucinated success.** Nothing is "done" until it has been executed, ran without errors, and the output was verified (browser QA for HTML, a real run for scripts). Log what failed, what was fixed, final status (§3.1, §15).
3. **Ask before implementing** when a requirement, dependency or intended behaviour is unclear (§8.1).
4. **Generated HTML carries the metadata comment block** (generator, project root, deployed URL, timestamp, data source) at the top (§13).
5. **Dated file names**, UTF-8, docs under `docs/` as `DOCUMENTNAME_DDMMMYYYY.md` (§2, §10). `soul.md` and this file are the only `.md` files allowed in the root.
6. **Secrets never in code, logs, reports or commits** (§4).
7. **Cost-aware delegation**: strategic and high-stakes work on the high-capability model; mechanical work can go to a cheaper sub-agent (§16).

Sub-projects: `Jefferies_Round2/` holds the interview playbook (`Jefferies_Playbook_V<n>_*.html`, sources in `src/`, health-check tools in `tools/`, prior versions in `archive/`). Latest version is always the highest V number; read `src/content_v<n>_*.js` before changing content.
