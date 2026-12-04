# Seniority and global-scope profile changes — DRAFT for approval (4 Dec 2026)

**Status:** approved and saved to the laptop profile on 4 Dec (backup `src/data/john_profile.json.20261204_V10.bak`). Committed (`4d5f00a`), pushed and deployed to the VPS the same day (profile hash-verified, jd-api rebuilt, rollback tag `jd-api:pre_seniority`). Language lists then set to French Professional, Cantonese Conversational.

**Rules added** to `scripts/jd_scorecard_resume_v2.py` (backup `archive/jd_scorecard_resume_v2.py.20261204_V9.bak`): `global_scope` is now sent to the model; a shared "career seniority and scope" block covers scorecard, plan, resume and cover letter; summary rule 15(b) opens with AIA.

**Test** (copy of the NVIDIA APAC IT Director JD, output in `data_processed/ZZModelTest/`): scorecard 66/100 (previous run 64), treats AIA as the largest role and counts regional/global experience; resume 4 pages in Word with 50+ people in the summary; cover letter 1 page and opens with AIA. The last summary wording tweak ("earlier roles at") has not been re-run.

## 1. Headline

**Before:** Senior Technology Leader, VP Workspace Virtualization Engineering

**After:** Senior IT Infrastructure Leader

## 2. Summary

**Before:** Senior technology leader with extensive years of IT infrastructure experience across Virtual Desktop Infrastructure (VDI), Desktop in Data Center (DiDC), End User Computing (EUC), lifecycle management, performance engineering, and global escalation leadership across major financial institutions: Morgan Stanley, Bank of America, AIA, Edge Technology Group, and Merrill Lynch. Former VP & Asia Manager for Workspace Virtualization Engineering at Morgan Stanley, serving as the primary APAC escalation lead for VDI issues across APAC, EMEA, and NA. Architected global VDI blueprints supporting 120,000 desktops and authored 8 global white papers. Hands-on innovator with proven ability to build AI-powered automation tools, dashboards, and agentic systems, including an independently built production-grade algorithmic trading platform combining quantitative modeling, machine learning, multi-agent LLM orchestration, and live risk-managed exchange execution.

**After:** Senior IT infrastructure leader across End User Computing, VDI, IT disaster recovery, production control and infrastructure services for major financial institutions. Most recently at AIA, led 3 operational teams (End User Services, ITDR and Production Control) plus the Windows 11 and office-relocation project teams, 50+ people in total across Hong Kong, Macau and China, and owned a HKD 28M infrastructure budget. This builds on a progression through Merrill Lynch (AVP, Windows End User Computing), Morgan Stanley (VP, APAC escalation lead for VDI across APAC, EMEA and NA; global VDI blueprints supporting 120,000 desktops; 8 global white papers), Edge Technology Group (2 systems and network teams) and Bank of America (security patching and virtual SME teams). Hands-on innovator with proven ability to build AI-powered automation tools, dashboards, and agentic systems, including an independently built production-grade algorithmic trading platform combining quantitative modeling, machine learning, multi-agent LLM orchestration, and live risk-managed exchange execution.

## 3. AIA scope

**Before:** Head of EUS/EUC, Service Desk, ITDR, Production Control | 50+ staff, APAC region

**After:** Head of EUS/EUC, Service Desk, ITDR, Production Control | 3 operational teams plus Windows 11 and office-relocation project teams, 50+ people | Hong Kong, Macau, China

## 4. AIA: new team_structure

**Before:** (none)

**After:** End User Services: internal helpdesk team of 6 and external helpdesk team of 9-12 serving agencies; 12 deskside engineers, including 2 team leads reporting directly to John; 1 service delivery manager managing the deskside engineers.

- Production Control (Autosys): 2 direct reports in Hong Kong; 1 team lead in China reporting to John and managing 3 staff; over 200,000 Autosys jobs served monthly.

- IT disaster recovery: 2 direct reports in Hong Kong and 1 project manager in China, all reporting to John.

- Projects: 1 further project manager; about 10 engineers on the Windows 11 migration (John was project owner and main technical lead); about 10 engineers on the office relocation. Project engineers are separate from the operational teams.

## 5. AIA: replace bullet

**Before:** Led End User Services, ITDR and Production Control teams for 50+ staff across HK , Macau and China ensuring stable endpoint and virtual desktop services

**After:** Led 3 operational teams (End User Services, ITDR and Production Control) plus the Windows 11 and office-relocation project teams, 50+ people in total across Hong Kong, Macau and China, ensuring stable endpoint and virtual desktop services

## 6. AIA: replace bullet

**Before:** Executed 3 disaster recovery drills in 2024 under HKMA-aligned requirements, achieving full regulatory compliance and 40+ process enhancements.

**After:** Main lead for 3 major IT disaster recovery drills each year under HKMA-aligned requirements, chairing governance across preparation, live exercise and recovery with 300+ IT staff across Application, Architecture and Infrastructure teams; 300+ applications for the Hong Kong business validated across the year with a 100% pass rate, full regulatory compliance, and 40+ process enhancements in 2024.

## 7. BoA: replace bullet

**Before:** Authored in-depth VDI Top-N issue analysis with actionable recommendations, presented directly to senior management, alongside executive presentations and technical write-ups for audiences at all levels.

**After:** Authored in-depth VDI Top-N issue analysis with actionable recommendations; as a trusted senior IT contributor, presented data analysis, risk issues and new technology recommendations directly to senior managers and SVPs in Singapore and the US, up to 3 levels above.

## 8. BoA: replace bullet

**Before:** Major Incident Management - to proactively coordinated cross-team resolution of Outlook hang issue impacting **over 200 users** across APAC. Started and led the bridge with Microsoft Premier Support, reproduced the issue and took Wireshark packet captures and full memory dumps, which helped Microsoft identify a third-party antivirus DLL hook interfering with core processes

**After:** Volunteered to resolve a major Outlook hang affecting over 200 users across APAC: led the bridge with Microsoft Premier Support, reproduced the issue and analysed Wireshark captures and full memory dumps, helping Microsoft identify a third-party antivirus DLL hook; kept senior management updated, managed vendors, delivered tactical and strategic fixes, handled conflict and drove teamwork to resolution.

## 9. BoA: replace bullet

**Before:** Managed a patching and deployment team of 6 FTEs and 1 contractor delivering APAC security patching operations, coordinating day-to-day BAU patching with infrastructure, application, security and operations teams.

**After:** Managed a security patching and deployment team of 6 full-time employees in India and 1 contractor in Hong Kong delivering APAC patching operations, coordinating BAU patching with infrastructure, application, security and operations teams.

## 10. BoA: new bullet

**Before:** (none)

**After:** Recognised for solving complex problems that others could not, then training staff on the solutions.

## 11. Edge: replace bullet

**Before:** Managed 2 teams with 12 subordinates (systems and network engineering)

**After:** Managed 2 systems and network teams (12 directs) as senior technical advisor for complex issues, engineering IT solutions.

## 12. Edge: replace bullet

**Before:** Redesigned the backup architecture into 3 tiers, lifting success rate from 40-68% to 99%; identified backup failures and deployed fixes that brought new revenue to the firm.

**After:** Redesigned backup for VVIP clients into a 3-tier solution, lifting success rate from 40-68% to 99%; identified backup failures and deployed fixes that brought new revenue to the firm.

## 13. Edge: replace bullet

**Before:** Facilitated local teams to align with global 24x7 support model

**After:** Established full 3-zone 24x7 support where none existed before.

## 14. Edge: replace bullet

**Before:** Alerted VIP clients to potential delays in migrating end-of-life Windows servers and proposed a plan and timeline to the client's CTO, avoiding penalties and further delays.

**After:** Raised backup-failure risk, missing forensic data on client network devices and end-of-life product risk on own initiative, winning VVIP client approval to act; e.g. planned the Windows Server 2012 to 2016/2019 upgrade with internal teams and the client CTO and upgraded all applications and systems on time, avoiding penalties and further delays.

## 15. Edge: new bullet

**Before:** (none)

**After:** Spearheaded the proof of concept for moving on-premises SaaS and PaaS services to the cloud (Azure and AWS).

## 16. AIA: replace bullet (old one merged into the DR bullet)

**Before:** Chaired ITDR governance across the pre-, during and post-exercise phases, coordinating DR reviews and communications with hundreds of colleagues across Application, Architecture and Infrastructure teams.

**After:** Ran Production Control (Autosys) serving over 200,000 jobs monthly, with 2 direct reports in Hong Kong and a team lead in China managing 3 staff.

## 17. ITDR achievement scale

**Before:** Several hundred applications tested

**After:** 300+ applications validated across the year; 300+ IT staff participating

## 18. ITDR achievement metric

**Before:** 3 DR tests per year, 100% success rate

**After:** 3 major DR drills per year, 100% pass rate

## 19. New section global_scope

**Before:** (none)

**After:** global: Morgan Stanley: APAC escalation lead for VDI across APAC, EMEA and NA, working in global virtual teams. Bank of America: presented to global leadership and global committees; 2 restructuring recommendations adopted globally.

- regional: AIA: Hong Kong, Macau and China. Bank of America: APAC, including a 15-person virtual SME team across Asia, a patching team in India and Hong Kong, and training in 10 APAC countries. Edge Technology Group: Hong Kong, Singapore and Australia.

- people: Worked with and mentored people over the years: colleagues, direct reports, managers, vendors, clients and business users, from IT systems engineers up to MD level.

- recommendations: 16 LinkedIn recommendations, all written in 2019 about the Morgan Stanley period, from Hong Kong, Shanghai, Tokyo, Australia, London, Europe, Budapest and Canada, including direct reports, a client and a vendor.

- owner_context: Context only, not for printing verbatim: trusted senior IT leader who raises risks alone and fearlessly; strong positive reputation across regions over the years.
