# 01 — FOSSEE requirements: everything published (verified live 19 Nov 2026)
Sources: https://fossee.in/winter-internship/2026 and https://esim.fossee.in/internship (eSim page "Last updated on: 17 November 2026"). Your ZIP's PDFs are an OLDER snapshot — follow this file.

## A. Programme terms (fossee.in/winter-internship/2026)
- Remote internship, "minimum of one month", continuous support and mentoring.
- Terms: **Full-time (one month, 8 h/day)** or **Part-time (two months, 4 h/day)**.
- Pick a project, pick a screening task, complete **at least one** screening task.
- Selection is "purely based on the evaluation criteria of each screening task". Some teams may also run an **interview**.
- Submitted tasks are reviewed by FOSSEE experts/mentors; **top submissions** are selected; results appear on the website.
- FOSSEE will publish more screening tasks for other projects "next week" — recheck the page.
- Previous editions: https://fossee.in/winter-internship/2025 and /2024.

## B. Dates (IST, as published)
| Event | Date |
|---|---|
| Registration start | 2 Nov 2026 |
| Submission start | 6 Nov 2026 |
| **Registration AND submission end** | **23 Nov 2026** |
| Declaration of results | 28 Nov 2026 |
| Internship start | 7 Dec 2026 |
NOTE: neither page states a clock time for the deadline. Submit by the evening of 22 Nov to be safe. The eSim site has a **daily maintenance window 04:00–04:30 AM IST** — don't rely on it then.

## C. Registration and selection (eSim page)
- Select a screening task and **fill the registration form**: https://docs.google.com/forms/d/e/1FAIpQLSdFJCq7eOZjMSvq8kJN9ZtwNuQ0kM5D3gXOplQRYsduss5WMQ/viewform
- Interns choose Full-time or Part-time.
- **Selected interns must submit a duly signed NOC from their institution head.** Format is emailed to selected candidates. Failure to submit the NOC passes the seat to the waitlist. (Start asking your VIT Bhopal office about NOC now — it is needed only after selection but takes time.)
- FOSSEE contacts selected candidates by email: use an email you check daily.
- Queries: **contact-esim@fossee.in**, subject exactly `Winter Internship 2026 eSim - Query`.
- The eSim page says 7 screening tasks; submit at least one.

## D. Task 5 — full official text, structured
Title: "Tool manager (CSE and related fields)".
Problem: design an "Automated Tool Manager" for eSim (**preferably in Python**) that automates installation, configuration, update and management of external tools and dependencies. Submission must meet **any 2** of requirements 1–5 (6 is optional).

| Req | Official wording (condensed, nothing dropped) | EnvDoctor coverage |
|---|---|---|
| 1 Tool Installation Management | Download and install required external tools (e.g. Ngspice, KiCad) automatically; ensure compatibility with Linux/Windows; handle version control so correct versions are installed | apt backend for Ubuntu with plan/approve/verify; OS detection refuses unsupported hosts with an explanation; version rules (evidence-based). Windows: detection only |
| 2 Update and Upgrade | Check for updates for external tools and libraries; let the user update with minimal manual intervention | `check-updates` (apt-cache Installed vs Candidate) + `upgrade <tool>` via same approved executor |
| 3 Configuration Handling | Automate configuration based on user or predefined settings; handle path management and environment variables so tools work with eSim | JSON config with path overrides, validator, atomic write + backups, child-process env overlay (never global PATH) |
| 4 Dependency Checker | Check and manage dependencies of installed tools; give feedback when dependencies are missing or incompatible | capability profiles, findings with evidence, Ready/Degraded/Blocked |
| 5 User Interface | Simple CLI or GUI; view installed tools, versions, and available updates; **log of actions (installations, updates, errors)** | CLI + `history` command + JSONL action log; optional thin GUI |
| 6 Optional | Cross-platform (Linux/Windows/Mac); integration with package managers (apt, Homebrew, Chocolatey) | apt backend; adapter interface ready for others; Windows/Mac honest "detect-only" |

**Deliverables (all four):**
1. **Design Document** — architecture, overall design, module breakdown, how installation/updates/configuration components interact → `docs/ARCHITECTURE.md` (+ `DESIGN.md` summary).
2. **Code Implementation** — prototype demonstrating **at least tool installation and version checking** (any language; Python preferred).
3. **Instructions for Execution** — clear steps to run and test, including dependency installation → `README.md`.
4. **Presentation (optional)** — 5–10 minute video/presentation: approach, design choices, demo → `docs/DEMO_SCRIPT.md`. Do it; it's free credit.

**Evaluation criteria (verbatim headings):** Functionality (installation, updates, configuration) · Design (clarity, efficiency, ease of use, modularity) · Documentation (design document + code documentation) · Creativity (additional features/unique approaches) · Code Quality (readability, structure, best practices).

**Submission guidelines:**
- Submit design document, code and instructions as a **GitHub repository link**.
- Repository must be **private**; give access to **https://github.com/Eyantra698Sumanto** AND **https://github.com/OfficialVarad** (the ZIP PDF listed only the first).
- Email **contact-esim@fossee.in** with subject exactly **`eSim Winter Internship - 2026 Submission Task 5`** and the submission details.
- The page also says "share back the link for your forked repository and the documented report by the below-mentioned deadline" — generic template wording; no separate deadline appears. Include in the email: repo link, short report/design-doc link (or attach PDF of `docs/DESIGN.md`), video link if any. Fork wording is ambiguous: a private repo is what the guidelines require; to be safe also mention in the email that the repo is a standalone private repo (not a fork).

## E. Email template (fill and send ≥ 12 h before the deadline)
```
To: contact-esim@fossee.in
Subject: eSim Winter Internship - 2026 Submission Task 5

Dear FOSSEE eSim Team,

Please find my submission for Screening Task 5 (Tool Manager).

Name: <full name>        Institute: VIT Bhopal University
Registration form submitted: yes (<date>)
Private repository: <https://github.com/<user>/esim-envdoctor>
Access granted to: Eyantra698Sumanto, OfficialVarad
Design document: docs/DESIGN.md (also attached as PDF)
Demo video (5-10 min): <link>
Requirements addressed: 1 (installation), 2 (updates), 3 (configuration), 4 (dependency checker), 5 (CLI + action log)
Tested on: <Ubuntu 24.04 version/environment>; Windows: detection and smoke tests only.
Note: this work complements the existing eSim Tool Manager (PRs #534/#575/#588) by adding verification and compatibility assurance; see docs/EXISTING_FOSSEE_RESEARCH.md.

Regards,
<name>, <phone>
```

## F. Other eSim tasks (not chosen — for completeness)
| Task | Gate / key facts |
|---|---|
| 1 Research Migration (electronics) | Proposal must be approved by email (within one working day) before starting; circuits must not already exist; criteria: complexity, accuracy, number completed |
| 2 Communication protocol modelling (electronics) | circuit-level protocol (UART/SPI/I²C) using only eSim; proposal procedure link on site |
| 3 Complete IoT system (circuit level) | sensors + blocks in one schematic, only eSim |
| 4 eSim Upgradation (CSE) | Fix install problems of eSim 2.5 on Ubuntu 25.04 on `installers` branch; **note eSim 2.6 now lists 25.04 as supported** |
| 6 KiCad plugin (CSE) | Proposal approval by email first; KiCad 9; private repo; both collaborators |
| 7 PCB design | eSim 2.6, ≥2 copper layers, PR to FOSSEE/eSim_PCB_Design_Project_Files; private repo; both collaborators |
Osdag tasks (Civil + Software) also exist on the FOSSEE page; not relevant to this build.

## G. Legal/IP notes from the footer
- Page content is CC BY-SA 4.0. The FOSSEE logo/graphics are copyrighted — **do not use FOSSEE/IITB logos in your repo or video** without permission.
- eSim is GPL-3.0; license your repo GPL-3.0-or-later.

## H. Final submission checklist
- [ ] Registration Google Form submitted
- [ ] Repo private; both collaborators added (check Settings → Collaborators shows "pending/accepted")
- [ ] README: install + run + test instructions work from a CLEAN environment (Docker or fresh WSL)
- [ ] `docs/DESIGN.md` (architecture + module breakdown + component interaction)
- [ ] Demo shows at least: install + version check (plus doctor/smoke/update/config)
- [ ] Video 5–10 min, link public/unlisted and tested in a private window
- [ ] Email sent with exact subject; copy yourself
- [ ] NOC process started with institute
- [ ] Re-open fossee.in/winter-internship/2026 and esim.fossee.in/internship on 22 Nov for any change
