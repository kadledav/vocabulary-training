# Execution Plan — phase 1

Status: **v0.3.1 deployed (app and audio service); v0.3.2 ready on `main`: the audio service is back on the full-precision Kokoro model (the int8 clips had a metallic tone), dependency fixes with dated cargo-deny exceptions.** Since 2026-12-12 the guarantor pushes `main` and, after a green CI run on that commit, the tag. v0.2.0 was never released (its tag was never pushed). Remaining: M11 MCP connector, M12 FSRS fitting and polish.
Guarantor: Claude (main session). The guarantor does not write application code; it briefs agents, runs verification commands, reviews, and decides.

Inputs: `docs/requirements.md` (v1.0) · `docs/design/architecture.md` (after guarantor review) · `docs/research/training-ui.md` · `docs/claude-export-instructions.md` · `docs/vocab-pack.schema.json`

---

## 0. Before the first milestone (guarantor)

- [ ] Design agent finished; guarantor reviewed `architecture.md` against every R-ID and fixed gaps with the design agent. Owner is **not** asked to approve (decision 2026-11-17) — only irreversible items are escalated (public exposure, paid services, licence problems, breaking the 14-day dependency rule).
- [ ] Milestone list in §2 filled in from the reviewed design.
- [ ] Toolchain check on the Mac (whatever the design chose: e.g. Rust toolchain, Docker) — report what is missing instead of installing silently.
- [x] Commits go straight to `main` (single branch, owner's decision 2026-11-17); the owner pushes.

## 1. Loop per milestone

| Step | Who | Model | What | Output |
|---|---|---|---|---|
| 1 | **Implementation agent** | Opus | Builds the milestone from the design section + R-IDs + "done when". Follows the owner's rules (below). | Code on `main` (uncommitted until acceptance), short report |
| 2 | **Guarantor check** | — | Runs build, `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings` (all feature combos), existing tests, lock-file dependency-age check. Anything red → back to step 1. | Pass / list of failures |
| 3 | **Testing agent** | Sonnet | Writes tests **from the requirements, not from the code**, keyed by R-ID, synthetic fixtures only; runs them. | Tests + failing list |
| 4 | **Bug-finding agent** | Opus, fresh context | Independent review of the milestone diff (doesn't see the implementer's reasoning): correctness, security (R-83/R-84), encapsulation, thin-app principle violations. Each finding verified before it counts. | Confirmed findings |
| 5 | **Fix loop** | Opus | Implementation agent fixes failing tests + confirmed findings. Max 2 rounds; then the guarantor decides (fix later / accept / escalate). | |
| 6 | **Guarantor acceptance** | — | R-ID checklist for the milestone, all checks green, commit on `main`, **usage check** (§3). | Milestone done |

Rules passed to every agent:
- Never use any dependency release < 14 days old (incl. transitive, ML models, base images, Actions); pin exactly; check the lock file.
- Encapsulated modules, small interfaces, no visibility widening for shortcuts.
- Rust: `fmt` + `clippy -D warnings` green; no `#[allow]` without a comment.
- Thin app: no language logic in the app.
- No book text, personal vocabulary or secrets in the repo; synthetic fixtures only.
- No commits/pushes by agents; the guarantor commits after acceptance.

## 2. Milestones

From the reviewed design (`docs/design/architecture.md` §17 — scope, "done when" and R-IDs are defined there).

| # | Milestone | Owner can try? |
|---|---|---|
| M1 | Foundations: workspace, config/clock/db, full schema + migration, HTTP skeleton, CI guards (dep-age, repo-guard, cargo-deny), Renovate | — |
| M2 | Pack format & import (incl. optional `seq`, P-1), Import page, minimal word list | — |
| M3 | Scheduler & session engine (API) | — |
| M4 | Practice UI: Understand card, rating bar, Today, Settings | — |
| M5 | Auth, hardened image, deployment | **Yes — first usable version** (browser speech) |
| M6 | Neural TTS (Kokoro + sherpa-onnx) | yes |
| M7 | Words: browse, detail, edit | yes |
| M8 | Produce card | yes |
| M9 | Leeches, progress, exports | yes |
| M10 | Spelling card | yes |
| M11 | MCP connector (Claude Desktop extension) | yes |
| M12 | FSRS personal parameters & polish | yes |

After **M5** the plan pauses: the owner deploys and practises with real words, gives feedback; the guarantor turns feedback into changes before M6+.

Environment notes (checked 2026-11-17): local Rust 1.95 — the repo pins 1.99.0 via `rust-toolchain.toml`, rustup fetches it. **No Docker on the Mac** — container builds and image smoke tests run only in GitHub Actions, i.e. after the owner pushes; the guarantor verifies Rust/JS checks locally and asks the owner to push when a milestone needs CI evidence.

## 3. Budget guard

Estimate: design 0.2–0.4 M tokens · implementation 3–6 M · testing 0.5–1.5 M · bug-finding 0.3–1 M · guarantor reviews 0.3–0.6 M → **≈ 5–10 M tokens for phase 1**. M1–M4 expected to fit in one weekly window.

- Check plan usage after **every step** (each agent run and each guarantor check).
- **Cap for the night run of 2026-11-17: 18 % weekly usage.** Before starting a step, estimate its cost (implementation step ≈ 2–4 %, testing/bug-finding ≈ 1–2 %, guarantor check < 1 %); don't start it if it would likely cross the cap. Running steps can't be cut exactly, so stop early rather than late.
- Default cap for later runs (unless the owner sets another): **weekly usage ≥ 80 %** → finish the current step, don't start the next one, tell the owner.
- The 5-hour window is not a stop criterion (owner's decision); if it runs out, work simply resumes when it resets.
- Extra usage is capped (monthly limit reached) — work stops at the plan limit, no surprise cost.

## 4. Owner actions (cannot be done by agents)

- At M4: create ZFS dataset `tank/services/vocabulary` with `data/`, `config/`, `cache/` and the ownership/ACL for the container UID/GID (from the design); create `.env` with secrets; deploy the stack (Portainer/TrueNAS); add the DNS name for the `home` entrypoint.
- **Pushes to GitHub are done by the owner** (no GitHub credentials in the agent shell). The guarantor commits accepted milestones locally on `main` and tells the owner when there is something to push.
- Paste the export instructions into the claude.ai project and produce the first real packs (incl. converting the old Bobiverse pages).

## 5. Progress log

| When | Step | Weekly usage after | Note |
|---|---|---|---|
| 2026-11-17 | Plan started, cap 18 % | 6 % | Design agent running |
| 2026-11-17 | Design done (316k tokens), guarantor review: accepted; domain scrubbed; P-1/3/4/5/6 applied, P-2 rejected | 7 % | committed 3078bd1 |
| 2026-11-17 | M1 implementation agent started | 7 % | |
| 2026-11-17 | M1 implemented (243k tokens); guarantor gates green (fmt, clippy ×2, 32 tests, dep-age 129 items, repo-guard, typecheck); testing agent skipped for M1 (foundations/tooling, starts at M2) | 8 % | |
| 2026-11-17 | M1 bug-finding review started | 8 % | |
| 2026-11-17 | M1 bug review: 11 findings (dep-age/repo-guard bypasses, CI order, slowloris); 10 fixed, #10 moved to M2, 2 low accepted. M1 committed 5ad8705 | 9 % | owner push pending |
| 2026-11-17 | M2 implementation agent started | 9 % | |
| 2026-11-17 | M2 implemented (376k tokens); gates green (122 tests, dep-age 192); guarantor smoke import of the owner's real export: 70 Bobiverse words/223 sentences OK, re-import no-op; general pack rejected (missing source.title → format gap, fix: optional title + instruction line) | 9 % | |
| 2026-11-17 | M2 testing agent (Sonnet) + bug-finding agent started in parallel | 9 % | |
| 2026-11-17 | M2 review: 10 findings (paste memory DoS, spelling fill, seq, preview≠commit, timeout drops packs, tag wipe, invisible chars, body limit, UI race, R-92) + testing agent 83 tests / 2 bugs (same as review); fix round F1–F12 sent incl. optional source.title | ~10 % | |
| 2026-11-17 | M2 fix round done (222 tests); real-export smoke: 74 words/223 sentences, both sources, preview = commit; M2 committed db93df9 | 10 % | owner push pending |
| 2026-11-17 | M3 implementation agent started | 10 % | |
| 2026-11-17 | M3 implemented (345k tokens); gates green (286 tests, dep-age 210, cargo-deny ok); accepted deviations incl. backlog counts only served kinds (risk: Produce cards unlocked before M8 all due at once — handle in M8); M3 testing + bug-finding agents started | 11 % | |
| 2026-11-17 | M3 testing agent: 35 contract tests, 1 low defect (UUID); bug review: 9 findings (undo vs import-unlocked cards, first-review format, scoped sentences, leech same-day, resume drops add-anyway, empty scope, expired block state, duplicated filters); fix round G1–G10 sent | ~12 % | |
| 2026-11-17 | M3 fix round done (336 tests, migration 0003); real-word smoke: block of 5 new words by usefulness, ratings/requeue/undo/finish OK; M3 committed f7c2aeb | 12 % | owner push pending |
| 2026-11-17 | M4 implementation agent started (est. 3–4 % incl. reviews) | 12 % | |
| 2026-11-17 | M4 implemented (343k tokens); gates green (339 Rust, 34 node, 18 Playwright webkit-phone+chromium-desktop, dep-age 216); guarantor visual check of screenshots OK (note: "More" content hidden under fixed rating bar); M4 testing + bug-finding agents started | 13 % | |
| 2026-11-17 | M4 testing agent: 37 e2e contract tests, 4 defects; bug review: 10 findings (double-tap reveals next answer, lost-response rating mismatch, stalled request lock, dep-age YAML block bypass, Czech keyboard digits, …); fix round H1–H11, T1–T4, G sent | ~14 % | |
| 2026-11-17 | M4 fix round done (339 Rust, 36 node, 111 Playwright ×2 repeat green); M4 committed 4c3fbe7 | | owner push pending |
| 2026-11-17 | **PAUSED** before M5 — end of the night run (M5 incl. reviews would likely cross that night's 18 % cap) | | next: M5 auth + image + deploy |
| 2026-11-17 | Resumed (owner: "continue"); `phase-1` fast-forwarded into `main`, single branch from now on; owner set the cap for this run to 20 % | 14 % | M5 implementation agent started |
| 2026-11-17 | M5 implemented (463k tokens): auth module, rate limits, login screen, hash-password, Dockerfile.server, image-smoke CI job, release workflow, deploy/; gates green (370 Rust, 118 Playwright, dep-age 240) | 15 % | first CI run of M1–M4 on GitHub: all jobs green |
| 2026-11-17 | M5 bug review: no auth/CSRF/session holes; 8 confirmed (dep-age bypasses ×5, default-port origin, rate_limit visibility, release pushed untested build) + 5 plausible accepted (Referrer-Policy for Firefox, Debian snapshot pin, .env note, lockout decay, 413). Testing agent: 34 contract tests, 0 defects | 16 % | |
| 2026-11-17 | M5 fix round incl. owner changes: config via env variables only (no config file), deployment UID:GID 3101:3101; gates green (398 Rust, 67 tool tests, 132 Playwright, cargo-deny ok, repo-guard ok; dep-age 0 too young, GitHub API rate-limited locally → verified in CI); real-export smoke with env config: login, 74 words/223 sentences import, re-import no-op, logout → 401, no book text in logs. M5 committed | 16 % | image build, smoke tests and release workflow only verifiable in CI after push |
| 2026-11-17 | First CI on main (8f3dca7): guards, rust, web, e2e green; image **builds** (musl + Debian snapshot), smoke test failed (logs need a GitHub login; likely `docker top -eo uid`) | 17 % | |
| 2026-11-17 | M5.1 (owner requests): first-run setup with a logged one-time code, no secrets in the env, change password, `reset-password` (refuses while serving), in-app connector token (password re-entry), single `/data` mount with auto-created dirs, umask 077; smoke test fixed and reports failures as public annotations. Focused security review: no claim/throttle bypass; 8 fixes applied. Gates green (407 Rust, 78 tool tests, 138 Playwright; dep-age rate-limited locally). Home repo: `docker/vocabulary/` stack committed locally | 17 % | waiting for owner push → CI image-smoke → tag v0.1.0 |
| 2026-11-20 | Whole-project review on the new model: backend logic, security/deployment, frontend/UX, supply chain/CI/release (4 agents). Public history rewritten (infrastructure names → placeholders, two book quotes, owner vocabulary in the research doc) and force-pushed; CI on the cleaned main all green incl. the image job | | |
| 2026-11-21 | v0.1.0 tagged, released (first run of the release workflow) and deployed by the owner | | |
| 2026-11-21 | Fix rounds A (app logic + security, 17 items), B (tooling, CI, multi-arch release, licences, 8 items), C (frontend, 13 bugs + 8 usability) + owner feedback (R-63 extra practice, learn more new words, new/day up to 100, zip/multi-file import, iOS audio hint). Independent review of round A (migration 0005 on deployed data): 6 follow-ups fixed. Gates: 466 Rust, 141 tool tests, 58 node, 183 Playwright (3 clean runs), licences ok, repo-guard ok, local arm64 image build + smoke ok (dep-age: 0 too young; action lookups rate-limited locally → CI). Committed as v0.1.1 | | owner: push main + tag v0.1.1 |
| 2026-11-21 | M6 on branch `m6-tts` (separate worktree, all on Opus): phase 1 TTS service (Kokoro fp32 via sherpa-onnx 2.0.1, own phonemiser because espeak-ng is gone → image is not GPL), phase 2 merge of v0.1.1 + server audio module, media-element playback, CMUdict fallback, release pipeline for the second image. Testing agent: 36 contract tests, 1 defect; bug review with the real image: 9 confirmed (2 high: OOM by one long token, crash-looping clip blocks the queue) + 4 follow-ups, all fixed. Guarantor check of the branch: 575 Rust, 166 tool tests, repo-guard and licences ok; agent: e2e 215 ×2, TTS smoke 62 checks, two-container run ok (arm64) | new week 2 % | amd64 + CI + release of the TTS image unverified until pushed; real iPhone unverified |
| 2026-11-21 | v0.1.1 released after a re-run (first release run failed once in the dependency-age step; cause not visible without a login → dep-age now reports every problem as a public CI annotation) and deployed by the owner. Export instructions renamed to `docs/vocabulary-export-instructions.txt`. Guard-window e2e tests moved to the page's own clock after one timing failure on a slow CI runner | | |
| 2026-11-21 → 27 | Owner: the NAS has little free RAM, target under 400 MB → **small audio service** (v0.2.1): int8 Kokoro, 1 thread, chunks ≤ 100 symbols, engine process started on demand and ended after 180 idle seconds. Idle about 1 MiB (whole app about 8 MiB), anon peak ≤ 432 MiB while generating, limit 640m (model file cache). Independent review with the real container: 9 findings (OOM at speed 0.5, a broken engine burning clip attempts, redeploy counted as a crash, audible forced joins, MP3 true peak, vacuous smoke check, protocol reader hang) — all fixed; two-container run: 3 restarts mid-clip + forced engine failure → 0 attempts, 0 crashes on every clip | | amd64 unverified until CI; joins keep a pitch/level fall before a forced cut |
| 2026-11-27 | **M7 Words** (browse, detail, edit; migration 0007): review found 11 defects (2 high: hidden aliases merging a different word, removed accepted answers resurrected) — all fixed: exact server-side Undo (`word_undo`), `word_pack_spelling` instead of aliases, ids never reused (`id_floor`), suspend leaves the open block. **M8 Produce card**: review found 13 (dead end on Today, first-time cards ahead of on-time reviews, "Also accept" not reaching the repeat) — all fixed except a pre-update open tab (needs a reload). Guarantor decision: only the form the sentence needs is "Correct"; headword/other form = "Right word", suggested 3 (R-56). First-time Produce/Spelling cards capped per day (`new_typed_per_day`, default 10). Merged into `main` as v0.3.0: 666 Rust tests, 172 tool tests, 255 Playwright, clippy ×3, local arm64 app image build + smoke ok | week 79 % | owner: push `main` + tag `v0.3.0`; then the home stack gets 0.3.0 and the `vocabulary-tts` service |
| 2026-11-27 | **M9 leeches, Progress, exports** (migration 0009): review found 6 defects (a stalled full-export download blocked exports for 10 min and held a read snapshot; "Recognise only" left a problem word for good; no Undo for a choice made in practice) — all fixed: export spooled to an unnamed temp file in the data dir, 30 s idle break-off, one `stats::is_problem_word` rule, "last done, first undone" between a rating and a leech choice. Reviewer confirmed table by table that neither export holds a credential. **M10 Spelling card** (migration 0008): review found 7 (a TTS clip that spells an unknown word letter by letter would have played the answer — now `audio_clip.spelled`, such clips are never prompts) — all fixed. Integration of M9 + M10 on `main`: 8 conflicts, guarantor decision: "Recognise only (no typing)" also switches spelling practice off; two flaky e2e tests traced to one test bug (page clock advanced before the reloaded card was drawn) and fixed in 4 places. Real upgrade check: a database written by the v0.1.1 binary (schema 5, unfinished block) → schema 9, nothing lost. Guarantor gates on `main`: 713 Rust tests, 172 tool tests, 110 node tests, 293 Playwright (agent: 3 runs in a row + mine), clippy ×3, local arm64 builds + smoke of both images ok | week ~90 % | amd64 builds, dep-age action lookups and the two-image release pipeline are verified only by CI; real iPhone (keyboard, audio unlock) unverified; an agent once ran an unpinned `npx prettier --check` (nothing written) |
| 2026-11-27 | Release run of `v0.3.0` failed twice over, publishing nothing: (1) CI's dep-age step got HTTP 400 from Docker Hub blob lookups — the tool forwarded the registry token to the redirect target (the cause of the earlier v0.1.1 failure too, now visible through the public annotations); fixed: no token to another host, registry lookups retried. (2) `cargo deny`: RUSTSEC-2026-0592 in `url` 2.5.8, which is only a build dependency of `sherpa-onnx-sys` (via `ureq`), in no shipped binary; the fixed 2.5.9 is from 2026-11-20 and usable from 2026-12-05 under the 14-day rule → dated, scoped exception in `deny.toml`. Lesson: cargo-deny was not installed locally, so this gate was left to CI; the pinned 0.20.2 is now run locally before a tag. Released as **v0.3.1** (same app as 0.3.0): 713 Rust, 179 tool tests, 293 Playwright, cargo-deny ok | week ~89 % | **2026-12-05: update `url` to ≥ 2.5.9 and remove the exception.** M11 connector waits on its branch for the owner's test in Claude Desktop; M12 stopped half-built (`docs/design/m12-handover.md` on its branch) |
| 2026-12-11 → 12 | Owner: the clips sound fine but carry an unpleasant metallic noise. Measured on clips of the released image: two steady tones at 4.8 and 9.6 kHz, 14–18 dB above their neighbours, in both voices, and smeared harmonics — the int8 model; the fp32 model has neither, post-processing and MP3 are not the cause. Owner decision: back to fp32. **v0.3.2**: `kokoro-multi-lang-v1_0` `model.onnx`, the rest of the small-memory setup unchanged; idle 1–2 MiB, anonymous peak ≤ 607 MiB (int8: 432), limit 640m → 960m (guarantor: 900m was the aim, but there the model is re-read from disk all the time); a sentence 2.5–4 s. The app makes the chosen voice's clips again, old ones play meanwhile. Independent review with the real image: change confirmed; 1 medium (the smoke test's file-cache check could not fail: cache charged to another container — now the tool drops the page cache, requires the cache to be charged and fails in CI otherwise; refault limit 12 000 pages from measurements), 4 low (Settings text while clips are remade, 120 s smoke timeout, stale comments, upgrade notes) — all fixed. Dependencies in their own commit: `url` 2.5.9 (exception for RUSTSEC-2026-0592 removed), `serde` back to 1.0.228 (1.0.229 was yanked), dated exceptions for `serde_json` RUSTSEC-2026-0649/-0650/-0659 (exposure checked: `Value` is parsed only from authenticated or internal bodies far below the size an overflow needs) and for the yanked `pin-project-lite` 0.2.17. Owner decision: release now with the dated exceptions instead of waiting. Guarantor gates: fmt, clippy ×3, 713 Rust, 182 tool tests, 110 node tests, licences, repo-guard, cargo-deny ok; agent: Playwright audio specs 32, image build + strict smoke ok (arm64) | week 69 % before the review | amd64 and the cache drop (`sudo -n`) on a GitHub runner are verified only by CI. **2026-12-16: `pin-project-lite` ≥ 0.2.19; 2026-12-21: `serde_json` ≥ 1.0.157; 2026-12-22: `serde` 1.0.230 — update and remove the exceptions.** After the release: home stack gets 0.3.2 by digest and the 960m limit. M11 and M12 unchanged |

### Resume notes for M5
- Docker is not installed on the Mac: image build and smoke tests run only in GitHub Actions → the owner pushes, guarantor reads CI results.
- Carry-overs: Origin check + auth on all state-changing routes (M3/M4 endpoints are unauthenticated until M5); per-endpoint rate limits (login, import); dep-age must learn Dockerfile/compose image digests and Debian package pins before the first Dockerfile lands (it fails closed on them today).
- Risk noted in M3: Produce cards unlocked before M8 all become due when Produce is enabled — spread them in M8.

### Owner feedback after the first deployment (v0.1.0, 2026-11-21) — goes into v0.1.1

- **Dead end after the daily block:** "Continue +20" is offered when nothing is due; no way to keep practising. Fix: honest end state plus two explicit choices — *Practise more* and *Learn N more new words*.
- **Extra practice (new requirement R-63):** when nothing is due, the owner can start an extra block of words already seen, weakest first (lowest predicted recall from their own ratings; words rated 3–5 today first; words rated 1–2 today excluded). Reviews count as normal FSRS reviews (early reviews are modelled by elapsed time; at most one memory-lowering failure per card per study day still applies). Backend: a block kind `extra` in the session builder; UI: button on Today and on the block summary.
- **Import from files:** Import page accepts a `.zip` or several `.json`/`.txt` files (unpacked in the browser, same preview as paste; no server-side zip handling, no new dependency).
- **Export template:** up to 30 words per pack, all packs in one answer or one file, never a zip (done in `docs/vocabulary-export-instructions.txt`).
- **New words per day up to 100** (was 0–15; default stays 5): the owner wants to go through many words at the start and lower it later. Server validation, Settings field and R-54 text change; the Settings hint says that many new words today mean many reviews in the next days; the backlog pause (R-54) stays as the safety net and Today must say clearly when it is the reason no new words are offered.
- **Audio silent on iPhone (Chrome on iOS = WebKit):** browser speech works on the laptop, not on the phone. Round C: make the fallback robust on iOS — call `speak()` directly in the tap handler, no `cancel()` immediately before `speak()` (use it only when something is speaking, then speak on the next tick), wait for `voiceschanged` before choosing a voice and never pass a voice object from a stale list, set `lang` always, on-device voices only, visible "playing"/"no audio available on this device" state and a hint about the phone's silent switch. Cannot be verified on a real iPhone here — the owner tests it. The real fix is M6 (server-generated audio played through a normal audio element), which becomes the next milestone after v0.1.1.
  - Update: the owner's phone was in silent mode — browser speech does work on the iPhone. Keep the robustness changes small; the important part is the visible hint ("No sound? Check the silent switch") shown once on iOS-like devices. M6 audio must play through a media element so it behaves like other media and is audible in silent mode.
- **Licensing (owner, 2026-11-21): "change the licence to be proper, it's public anyway".** Decision: the repository and the server image stay MIT (MIT source may be combined into a GPL work). The TTS image is distributed as a GPL-3.0-or-later combined work: image label says so, `/licenses/` in that image holds the GPL text, the third-party notices and a short "corresponding source" note (this repository at the release tag plus the pinned upstream archives with their checksums). The root README states both licences.
