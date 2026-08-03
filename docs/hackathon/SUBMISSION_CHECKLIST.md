# Pre-event baseline

Recorded in `docs/pre-event-baseline/README.md` and `GHW_WORK_LOG.md`:

- [x] Tag name recorded: `ghw-agents-2026-pre-event`.
- [x] Full commit hash recorded: `20b3dfe39a50e529a4320767455babc31b16c81c`.
- [x] Date and Bangladesh time recorded: 2026-08-03 19:37 +06 (UTC+6).
- [x] Features completed before August 7 listed.
- [x] Certified model recorded: `qwen3.5:9b`.
- [x] Experimental model recorded: `qwen2.5:3b` (experimental and unsupported).
- [x] 182 tests passed; 81.97% branch coverage.
- [x] Ruff, mypy, Bandit, build, clean-install, and GitHub Actions status recorded.
- [x] Known limitations recorded.
- [x] Explicit statement that execution, patching, and repair verification were **not** completed before the event.

Not completed before the event (do not mark done): event-week sessions, MLH challenges,
Discord participation, video publication, and submission.

# Hackathon submission checklist

## Functional

- [ ] `verirepo doctor` is green with `qwen3.5:9b`.
- [ ] Controlled demo baseline tests pass.
- [ ] Controlled planning run ends in `plan_ready`.
- [ ] Plan matches certification-only ground truth.
- [ ] Every public citation resolves to the pinned demo commit.
- [ ] Target repository remains unchanged.
- [ ] Safety/refusal run is available.

## Repository

- [ ] Latest validated branches merged through reviewed pull requests.
- [ ] `main` contains the current README and docs.
- [ ] GitHub Actions passes on `main`.
- [ ] No overlay instructions, temporary manifests, machine paths, or private reports remain unless intentionally documented.
- [ ] No secrets, `.env`, local model data, caches, or build artifacts are tracked.
- [ ] Release tag and changelog are accurate.

## Presentation

- [ ] README opens with problem, solution, differentiators, demo, and limitations.
- [ ] Architecture diagram renders on GitHub.
- [ ] Certified plan and run artifacts are sanitized and linked.
- [ ] Two-to-three-minute demo video is public.
- [ ] Demo states “MLH Global Hack Week: Agents” at the beginning when required by the chosen challenge.
- [ ] Submission copy matches the actual challenge requirements.
- [ ] Pre-event versus event-week work is disclosed honestly.

## Community and challenge participation

- [ ] Join the MLH Discord.
- [ ] Check in to relevant live sessions.
- [ ] Review the challenge list after it opens.
- [ ] Map only genuinely completed work to challenges.
- [ ] Submit links/screenshots in the required format.
- [ ] Keep the project repository public for any challenge that requires it.
