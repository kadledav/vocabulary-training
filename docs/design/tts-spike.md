# M6 spike: Kokoro with sherpa-onnx 2.0.1 from Rust

Date: 2026-11-21. Scope: design §17 row M6 ("spike first"), §10. Result: the
design's choice works; three findings change details of §10 (below).

## Setup

- Machine: Apple M5 Pro (arm64), measured natively on macOS and in a
  Podman 6.1.4 VM (linux/arm64, 7 vCPUs, 5.5 GiB) running the final image
  hardened as in Compose (read-only, `cap_drop ALL`, 2 CPUs, 1280 MB).
  amd64 is measured by the CI smoke test (`tools/tts-smoke.py`), not here.
- sherpa-onnx 2.0.1 (crates `sherpa-onnx`/`sherpa-onnx-sys` 2.0.1,
  2026-10-27; static libraries of the GitHub release v2.0.1, 2026-10-26),
  model `kokoro-multi-lang-v1_0` (fp32, sha256 `60703707…`) and
  `kokoro-int8-multi-lang-v1_0` (sha256 `72c34723…`), both uploaded
  2026-10-26; all checksums matched GitHub's asset digests.
- 2 inference threads (`VOCAB_TTS_THREADS=2`), voice `af_heart` (speaker 3)
  unless noted; `bf_emma` is speaker 21 (model metadata `speaker_names`).
- Texts: synthetic English sentences (3–40 words), single words, numbers,
  invented words; one 598-character text (the API maximum is 600).

## Numbers

| Measure | fp32 | int8 |
|---|---|---|
| Model load | 0.3–0.5 s | 0.5 s |
| RTF, sentences (13–40 words), macOS | 0.33–0.37 | 0.80–0.90 |
| RTF, single words, macOS | 0.44–0.57 | 1.1–1.4 |
| RTF overall (9 items, 30 s of audio), macOS | **0.36** | 0.88 |
| 19-word sentence (design threshold: ≤ 2 s) | **1.6–1.7 s** | 4.5 s |
| Peak RSS, macOS, spike program | 0.82 GB | 0.61 GB |
| RTF overall in the container (11 items, 42 s of audio) | **0.36** | – |
| 598-character text in the container | 10.6 s for 31 s of audio | – |
| Peak container memory (`docker stats`, incl. the 598-char text) | **0.91 GB** | – |
| Fix round, 150-symbol chunks, 1280 MB limit: idle / 50 × the 600-char text / 30 × worst accepted texts alternated (compounds, 15-digit numbers, long sentences) | 567 / 760 (flat) / 980 (plateau) MiB, never OOM | – |
| One unpunctuated chunk of 150 / 210 / 300 symbols (fresh container) | 753 / 887 / 998 MiB; two different 300-symbol chunks 1353 MiB (why chunks are ≤ 150) | – |
| Threads/PIDs in the container | 5 | – |
| Image size (linux/arm64) | 433 MB | – |
| MP3 size | ≈ 7.5 KB/s (≈ 60 kbit/s VBR q5): word ≈ 5 KB, sentence ≈ 25–40 KB | |
| Loudness of the clips (ffmpeg `ebur128` on the decoded MP3s) | −16.1 … −16.9 LUFS, true peak ≤ −1.4 dBTP | |

## Decisions

- **fp32** (`model.onnx`), not int8 (changed in v0.2.1 for memory: int8,
  see "Small memory" below; back to fp32 on 2026-12-11 because int8 adds a
  metallic tone, see "Back to fp32" at the end): int8 is 2.4× slower on this CPU (dynamic
  quantisation kernels) for 0.2 GB less memory; fp32 is well inside the
  design threshold. On x86 with VNNI int8 might be faster; the CI smoke
  test on amd64 shows the time per clip in the log (`synthesis_ms`), and the
  switch is a Dockerfile change (file name) only.
- **Voices**: `af_heart` (US, default) and `bf_emma` (UK), as designed.
- **Limits** (Compose, smoke test; 0.2.0, later lowered: see "Small
  memory" and "Back to fp32"): memory 1280 MB without swap (peak
  0.91 GB + 40 %), 2 CPUs, 64 PIDs; request timeout 60 s (the longest text
  takes ~11 s here).
- **MP3 encoder**: LAME 3.100 through `mp3lame-encoder` 0.2.5 /
  `mp3lame-sys` 0.1.11 (bundled source, built with autotools; LAME is
  LGPL-2.0-or-later, the Rust bindings LGPL-3.0), VBR quality 5, mono
  24 kHz, with a Xing/LAME tag frame so players know the exact duration.

## Findings that change the design (§10)

1. **sherpa-onnx 2.0 has no espeak-ng any more** (upstream PR 4055: "sherpa-onnx
   is GPL-free"). Kokoro's front-end is lexicon-only: every word not in the
   lexicon is **silently dropped** (in the spike: "1990", "3rd" and invented
   words; "dogs" and "wanted" are not in the US lexicon either) and
   **printed to stderr** ("OOV word skipped:
   '…'") — words of book sentences would land in the container log (R-24).
   Also, one engine instance merges the US and UK lexicons (last wins), so
   the UK voice would not get UK pronunciations (R-42).
   → `vocab-tts` does grapheme-to-phoneme itself (`phonemize` module): the
   lexicon of the voice's accent (Kokoro v1.0's misaki lexicons, 178k US /
   192k UK entries), numbers/years/ordinals read as words, accents folded,
   possessive and regular suffixes (-s, -ed, -ing, -ly) derived from the
   stem with the right ending sound, hyphenated parts, and letter-by-letter
   spelling as the last resort (counted in the log as `spelled_out`). The
   engine gets only phoneme code points (`GenerationConfig.phoneme_codepoints`);
   nothing it logs can contain text. Same speed and duration as the
   engine's own front-end in the spike.
2. **The image is not a GPL-3.0 combined work.** Without espeak-ng (and
   without copying the archive's `espeak-ng-data`) the image is
   `MIT AND Apache-2.0 AND BSD-3-Clause AND Unicode-3.0 AND LGPL-3.0-only
   AND LGPL-2.0-or-later` (LAME and its bindings are the only copyleft
   parts). `/licenses` carries those texts, `THIRD-PARTY-NOTICES.txt` (generated by `tools/licenses.py`) and `SOURCE.md`
   instead of the GPL text; the label says the same. The repository stays MIT.
3. **Loudness**: scaling the whole clip down to the −1.5 dBTP ceiling (design
   §10.3 step 6) leaves sentences at −18 … −20 LUFS (speech has a high crest
   factor). `postprocess` uses a look-ahead peak limiter (5 ms look-ahead,
   80 ms release) with make-up passes instead; the scaling remains as a final
   safety net. Result: every clip −16.1 … −16.9 LUFS.

## Other differences to §10.2 (from the M6 phase 1 brief)

- API `POST /v1/speak` (not `/v1/synthesize`), **no token**: the container is
  only on the `internal: true` network shared with the app (reasoning in
  design §10.2 and §13); every input is validated anyway. Text:
  invisible formatting characters are removed (a soft hyphen joins its
  word), every whitespace character (tab, CR, line breaks) becomes a
  space; then ≤ 600 characters, no control characters, no `<`/`>` — no
  SSML (400 `invalid_text`); no run of more than 64 non-space characters
  (422 `token_too_long`) or 15 digits (422 `number_too_long`); at most 900
  phoneme symbols, about 60 s of speech (422 `too_long_to_speak`). Voice
  from the list; speed 0.5–1.5; JSON object with exactly those fields;
  body ≤ 4 KiB. Responses carry `X-Duration-Ms`, `X-Loudness-Lufs`,
  `X-Voice` and `X-Approximate`; `422 nothing_to_say` when nothing in the
  text is speakable, `503 busy` (with `Retry-After`) when one synthesis runs
  and four wait, `503 timeout` after 60 s — the abandoned work is cancelled
  (skipped before the engine, stopped between chunks inside it). Chunks
  never exceed 300 phoneme symbols, even for one long word (Kokoro's
  context is 510). `GET /v1/voices`, `GET /healthz`.
- Configuration `VOCAB_TTS_LISTEN` (default `0.0.0.0:8090`),
  `VOCAB_TTS_MODEL_DIR` (`/model`), `VOCAB_TTS_THREADS` (2),
  `VOCAB_TTS_LOG_LEVEL` (info); unknown `VOCAB_TTS_*` = startup error. At
  start the service speaks "Hello." with both voices (self-test) before it
  listens.
- The clip identity in the app includes the front-end and engine versions
  (design §10.3 step 2), so a front-end change regenerates the clips (the
  old ones play until their replacement is ready).

## Building

`vocab-tts` is a workspace member but not a default member. Its engine
module (`src/engine/kokoro.rs`) and its only dependency on sherpa-onnx exist
only with `RUSTFLAGS="--cfg vocab_tts_engine"` (a target-specific
dependency on that cfg). `sherpa-onnx-sys` links the static libraries and,
**without `SHERPA_ONNX_LIB_DIR`, its build script downloads them from
GitHub without a checksum**; without the cfg it is not even compiled, so:

- Plain `cargo build/clippy/test --workspace` (any features) works offline
  without the libraries; such a service binary refuses to start ("this
  build has no TTS engine"). All tests run with a fake engine.
- `docker/Dockerfile.tts` sets the cfg and `SHERPA_ONNX_LIB_DIR` (archives
  added with `ADD --checksum`); `--target test` runs the tests linked
  against the real libraries.
- CI (`rust` job) also runs clippy on `vocab-tts` with the cfg and an empty
  `SHERPA_ONNX_LIB_DIR` (checks the engine code, links nothing).
- Locally with the engine: download the archive of your platform from the
  v2.0.1 release, compare `shasum -a 256` with GitHub's digest (macOS arm64
  `sherpa-onnx-v2.0.1-osx-arm64-static-lib.tar.bz2`
  `d7a9b14f337958e7373c8c650f046df33d210bbaff2f33cb8322dda663ee5e1c`),
  unpack it, then `SHERPA_ONNX_LIB_DIR=<dir>/lib RUSTFLAGS="--cfg
  vocab_tts_engine" cargo build -p vocab-tts`.
- `deny.toml` has no target filter (a target list cannot see the cfg), so
  cargo-deny checks the engine's crates too.

## Pronunciation coverage (phase 2)

Word lookup order: Kokoro lexicon of the accent → regular inflection of a
lexicon stem → CMUdict (cmusphinx/cmudict at `74790861`, BSD-2-Clause,
converted from ARPAbet to misaki per accent, `src/phonemize/arpabet.rs`)
→ inflection of a CMUdict stem → two known words written together
("mashup") → letter by letter. The API returns `X-Approximate` (words from
CMUdict, a compound split, or spelled) and the app stores it per clip.

| List (texts, US / UK) | before: lexicons + inflections | after: + CMUdict + compounds |
|---|---|---|
| synthetic uncommon words, phrasal verbs, compounds (342, `tests/data/uncommon-words.txt`) | 6 / 3 spelled | 4 / 0 spelled (7 / 3 approximate) |
| owner's export: headwords (74) | 0 / 1 spelled | 0 / 0 spelled (0 / 1 approximate) |
| owner's export: `speak` texts (74; 1 differs from its headword) | 0 / 1 | 0 / 0 |
| owner's export: forms (148) | 0 / 0 | 0 / 0 |
| owner's export: sentences (223) | 29 / 31 with a spelled word | 7 / 7 with a spelled word |

The owner's only out-of-lexicon headword was "potluck" (UK lexicon only;
now from CMUdict, marked approximate). The sentences' remaining spelled
words are the book's invented names and an all-caps acronym (letter by
letter is right for the acronym). Still spelled in the synthetic list (US):
"frisson", "pococurante", "tatterdemalion", "cack-handed" (its part
"cack"). The owner's data was read locally for these counts only; nothing
of it is in the repository.

## Small memory (2026-11-21, v0.2.1)

The owner's home server has little free RAM; the 0.2.0 container kept the
fp32 model loaded all the time (567 MiB idle, up to 980 MiB). Decision:
the smallest setup that still speaks English well, same Kokoro voices and
pronunciations; speed does not matter (clips are made once, in the
background). Target: the whole app under 400 MB.

**Setup of the measurements:** the image in the Podman VM of the spike
(linux/arm64, Apple M5 Pro), hardened as in Compose, `--cpus 1` unless
noted; memory is the container's cgroup (`memory.current`/`memory.peak`,
`anon` of `memory.stat`), not in-process counters; texts synthetic (the
smoke test's sentences and words, the 598-character text, the worst
accepted texts). "Fresh" = a new container per text (one request after the
start). amd64 is not measured here (the CI smoke test prints its numbers).

### What each lever does

| Lever | Measured | Kept |
|---|---|---|
| int8 model instead of fp32 (2 threads, model loaded at start) | anon after start 573 → 324 MiB; after the sentences 637 → 388; after the 598-char text 768 → 525; after the worst texts 942 → 712. Sentences 1.1–1.5 s → 1.6–2.0 s, words 0.4 → 0.5–0.6 s | yes |
| 1 instead of 2 inference threads (int8) | same memory (324/388/525/712 MiB); sentences 1.6–2.0 → 1.9–2.4 s, the 598-char text 15 → 18–22 s | yes (1 thread, 1 CPU) |
| Compact lexicons (one string and a sorted index instead of hash maps) | lexicons ~80 → ~20 MiB RSS, load 130 ms; container with model, after start, 325 → 271 MiB. Phonemes and tallies of every lexicon and CMUdict word (both accents) byte-identical | yes (front-end id unchanged by it) |
| Chunk length 150 / 100 / 75 / 50 symbols (fresh, int8, 1 thread, hash-map lexicons) | a sentence: 384 / 384 / 384 / 370 MiB; the 598-char text 524 / 524 / 411 / 432; compounds up to 600 characters 702 / 534 / 499 / 412; spelled 64-letter word 510 / 442 / 405 / 417 | 100 (a sentence of up to ~17 words stays one chunk; longer ones are cut at a pause); front-end `g2p-4` |
| One engine call per chunk instead of one for all | same memory (470 vs 474 MiB for the 598-char text), same audio duration (±1 ms) | needed for the next row |
| New ONNX Runtime session only before a longer chunk | no help: the 598-char text (sentence-long chunks) still 464 MiB | no |
| New session for every chunk, dropped after it | the 598-char text 464 → 406 MiB, compounds 474 → 413; +0.35 s per chunk (words 0.6 → 1.0 s, sentences +0.3 s) | yes |
| Engine process started on demand, ended after `VOCAB_TTS_IDLE_SECONDS` | container 1–3 MiB (anon ≤ 2 MiB) after the start self-test and after the idle time; the start self-test (both voices) takes ~1.5 s | yes (default 180 s) |
| ONNX Runtime options (arena, memory pattern, mmap of the model) | not in the public API of the pinned `sherpa-onnx` 2.0.1 (`OfflineTtsModelConfig` has threads, provider, debug only) | not available |
| Lexicons loaded per request, dropped before the engine runs | would save ~20 MiB of the peak for ~130 ms per clip | not done |
| glibc malloc tuning (`MALLOC_ARENA_MAX`, thresholds) | not measured | — |

Why so much more than the file: the int8 model file is 109 MiB, the loaded
model ~233 MiB of RSS (ONNX Runtime's initialised and pre-packed weights);
a chunk's working memory comes on top (60–150 MiB, growing with its length,
and with every further chunk a session runs: hence the fresh session).

### Final setup

(Of v0.2.1–0.3.x. Since 2026-12-11 the model is fp32 again and the limit
960 MB; everything else here still holds: "Back to fp32" below.)

int8 model, 1 thread (`cpus: 1`), chunks of ≤ 100 symbols (a pause counts
as three; fewer for slower speech), a fresh session per chunk, an engine
process that ends 180 s after the last request, `mem_limit` 640 MB (no
swap; see "After the review" below: anonymous peak ≤ 432 MiB plus 181 MiB
of the model's file cache). Above the limit the kernel kills only the
engine process: that clip fails as a crash (`500 engine_crashed`, three of
them and the app marks it "crashed the audio service"), the service stays
up. (The table below is from before the review; the peaks there are
anonymous memory plus whatever file cache the limit left.)

| Container memory (cgroup) | 0.2.0 (fp32, 2 threads) | 0.2.1 |
|---|---|---|
| Idle (after the start, and after the idle time) | 567 MiB | 1–3 MiB (anon ≤ 2 MiB) |
| Start self-test (model loaded once, then released) | — | peak 274 MiB |
| Between clips while the engine process lives | — | 155–230 MiB (lexicons and freed heap) |
| Peak: 12 words and sentences in a row | ~895 MiB (anon 637) | 349 MiB |
| Peak: one sentence (fresh) | — | 328–377 MiB |
| Peak: the 598-character text | 760 MiB | 406 MiB |
| Peak: everything, worst accepted texts included | 980 MiB | 415 MiB |
| Image (linux/arm64) | 437 MB | 226 MB |

| Time, 1 thread (int8) | `--cpus 1` (= unrestricted for one thread) | `--cpus 0.5` | 0.2.0, 2 threads |
|---|---|---|---|
| Sentence (11–13 words) | 2.2–2.7 s | 5.0–6.0 s | 1.1–1.5 s |
| Word | 0.9–1.0 s | 2.0–2.3 s | 0.4 s |
| The 598-character text | 19.8–19.9 s | 44–57 s | 10.6 s |
| Worst accepted text (600 characters of compounds) | 23 s | 67 s | 12 s |
| First request after an idle time (lexicons + model) | +0.5 s | +1–2 s | — |

300 clips (100 words, 200 sentences): ~10 min at one core here, ~22 min at
half a core; if a NAS core is 3–5 times slower (not measured), 30–60 min
at one core.

Two containers (app and TTS under the Compose limits, one import of 30
synthetic words with three sentences each, 120 clips, `VOCAB_TTS_IDLE_SECONDS=30`):
all 120 clips ready, none failed, one engine process for all of them; the
TTS container peaked at 399 MiB (sampled every second: at most 372 MiB),
the app container at 21 MiB (during the import; 6–7 MiB otherwise). Idle
before and 30 s after the last clip: TTS 1 MiB, app 7 MiB. So the whole
app is far under 400 MB while idle, and about 405–420 MiB (425–440 MB)
at the peak of clip making: under 400 MB is not reached while clips are
being made. (The run shared the CPU with a build, so its 11 minutes are no
speed figure.)

Samples (6 sentences, 6 words, US and UK voice; fp32 of 0.2.0 vs. this
setup; ffmpeg on the decoded MP3s): durations equal within ±0.1 s except
the one 21-word sentence that is now cut at its comma (±0.3 s); loudness
−16.0 … −16.9 LUFS (0.2.0) and −16.0 … −16.8 LUFS (0.2.1); no clipping
(highest sample −1.6 dBFS, highest true peak −1.4 dBTP; 0.2.0: −1.5 dBFS,
−1.2 dBTP). Whether int8 sounds as good is the owner's call (the samples
are outside the repository).

### Timeouts

The longest accepted text takes ~20 s here at one thread and ~40 s at half
a CPU (`--cpus 0.5`); a NAS core may be several times slower, and the first
request after an idle time loads lexicons and model first. So: the
service's request timeout is 600 s (was 60), the app waits 630 s for a clip
(was 75) and a timeout costs the clip an attempt (retried 30 s … 24 h
later), never a crash; the engine process gets 120 s to load; a crash is
only an engine process that died (`engine_crashed`) or a connection that
broke. The 2 GiB clip cache cap, input limits, long-token and crash-loop
protections are unchanged.

### After the review (2026-11-27)

An independent review ran the container (arm64 Podman, 512m, 1 CPU) and
found that accepted input could still exceed the limits, and that stops,
engine start failures and the file cache were handled badly. Same setup as
above; "anon" is `anon` of `memory.stat` sampled every 20 ms, "file" the
file cache, refaults `workingset_refault_file`; the page cache was dropped
before every run.

**Speed and length.** The 100-symbol chunk and the 900-symbol cap ignored
the speed: at `speed` 0.5 every chunk makes twice the audio, and the
engine's memory grows with a chunk's audio. Now the chunk limit is divided
by the stretch (1/speed for speeds below 1), a pause counts as three
symbols (a chunk of "a, a, a, …" made 7.5 s of audio, one of words 5.5 s),
and a text whose audio is estimated (58 ms per weighted symbol + 400 ms per
chunk, divided by the speed; above every measured text by 6–60 %) at more
than 50 s is refused with 422 before the engine starts; audio beyond 50 s
while speaking stops the engine the same way.

| Worst texts (600 characters, or the longest prefix accepted after the fix) | before: anon / clip | after: anon / clip |
|---|---|---|
| speed 1.0: compounds, long text with and without punctuation, numbers, years, commas, ellipses, dashes, one-word sentences | ≤ 448 MiB / up to 80 s ("Oh. Oh. …"), 44 s ("a, a, …") | ≤ 418 MiB / ≤ 42 s |
| speed 0.5: the same | ≤ 636 MiB / up to 184 s (61–72 s for ordinary long texts; 509 MiB anon killed the engine at 512m) | ≤ 432 MiB / ≤ 47 s (the 600-character texts are 422) |

**Memory limit and file cache.** A fresh session per chunk opens the model
again, so the model file (114 MB) is read for every chunk. Its pages stay
in the page cache only if the limit leaves room next to the anonymous
peak; at 512m they were dropped whenever anon peaked and read from disk
again. Measured with 50 mixed clips (15 words, 30 sentences, 5 texts of
~550 characters):

| Limit | anon peak | file cache | memory.peak | file pages read again | OOM kills |
|---|---|---|---|---|---|
| 512m (before; review) | 422 MiB | squeezed | 512 MiB | 328 000 | 0 |
| 512m (after the other fixes) | 416 MiB | ≤ 181 MiB, squeezed | 512 MiB | 255 116 | 0 |
| **640m** | 413–422 MiB | 181 MiB | 603–606 MiB | **0** | 0 |

(The 640m limit was for the int8 model; with fp32 it is 960m since
2026-12-11, "Back to fp32" below.)

Keeping the model in anonymous memory instead is not possible with the
pinned sherpa-onnx (it takes a path; it reads the file into a buffer
itself), and one session per text instead of per chunk costs ~60 MiB more
anon. So the limit is 640m: the worst anonymous peak after the speed fix
(432 MiB) has a margin of 48 % to it, and the model's file cache (181 MiB)
fits next to it. The real RAM the service holds is the anonymous memory
(≤ 432 MiB while it works, a few MiB idle); the file cache is reclaimable:
under host memory pressure the kernel drops it and the next chunk reads the
model from disk again (slower, not failing). The smoke test checks the
sampled anonymous peak (≤ limit / 1.15), `oom_kill` = 0 and the refaults.

**Joins.** Where a text without punctuation is cut between words (no pause
within 100 symbols), each chunk ended like a sentence: 110–220 ms of
silence at the join (the reviewer's unpunctuated texts and a text of long
numbers). Now the silence on both sides of such a cut is trimmed (at
−40 dB under the chunk's peak, keeping 10 ms) and a 40 ms gap is put
between with 5 ms fades; a cut falls between two words of the text rather
than inside a number read digit by digit or a compound when that fits.
Measured on the same texts: silences at the joins 50–60 ms, the same as
the gaps between words inside a chunk (50–80 ms); no gap ≥ 80 ms left at a
join. What remains: the level and pitch fall at the end of each chunk
(4–10 dB in the last 300 ms before a join), because the model speaks each
chunk as a whole utterance. Only longer chunks would remove that, and they
cost memory, so it stays (a cut falls only in texts of more than ~17 words
without a comma).

**Peaks and loudness.** The limiter held −1.5 dBTP before encoding, and MP3
encoding raised the true peak by up to 0.9 dB (3 of 37 clips over the
ceiling, up to −0.8 dBTP). Now it keeps 1.5 dB of headroom (−3.0 dBTP
before encoding), aims lower and runs again when the true peak between
samples is still above it (instead of scaling the whole clip down), and
its make-up gain is no longer counted in the ±20 dB gain clamp (a quiet
long text ended at −17.1 LUFS). On 87 decoded MP3s (16 words, 16
sentences, 3 unpunctuated texts, numbers, abbreviations, and the 50 mixed
clips): true peak −5.0 … −1.9 dBTP (median −3.1, none above −1.5),
loudness −16.1 … −16.6 LUFS for everything but single words (ffmpeg
measures short words with their padding at −16.4 … −17.1, as before; the
service's own measure is −16.0 … −16.1).

**Engine start failures, stops, hangs.** A start that fails (also an
engine process killed while loading) is `503 engine_unavailable` with
`Retry-After`; the app waits 60 s without spending an attempt and does not
send the rest of its queue. `SIGTERM` (also during the start self-test)
kills the engine process, answers the request in progress with `503
shutting_down` and exits in about a second (`stop_grace_period: 30s` in the
Compose example is a backstop). The engine process writes a line after
every chunk; one that is silent for 180 s is stopped (the slowest chunk
seen, at a quarter of a CPU, took ~15 s). Its stdout carries only the
protocol: anything else, also a partial line glued to the answer (which
used to be skipped, so the request waited for the 600 s timeout), is an
error at once.

Two containers (app and TTS, 640m, `VOCAB_TTS_IDLE_SECONDS=30`): an import
of 8 synthetic words with 3 sentences (32 clips); the TTS container
restarted three times while a clip was being made (each time the request
got `503 shutting_down` within 10 ms, the app waited 60 s); then its
limit lowered to 150m (the engine process is killed while loading: four
`503 engine_unavailable` in 200 s, one per minute, logged once by each
side) and a second import of 16 clips; after the limit was restored the
next try worked (42 s later). All 48 clips ready, none failed, no attempt
and no crash counted on any of them.

## Back to fp32 (2026-12-11)

**Why.** The owner hears an unpleasant metallic noise in the clips of the
int8 model (v0.2.1–0.3.x). Measured on clips of the released 0.3.x image:
two steady narrow tones at 4800 Hz and 9600 Hz (24000/5, the iSTFT hop),
14–18 dB above the neighbouring bands, through the whole clip, in both
voices, and the voice harmonics above ~1.6 kHz smeared into noise. The
same service with the fp32 model has neither (the tone within 0.5 dB of
its neighbours), so post-processing and MP3 encoding are not the cause.
Decision (owner): back to the fp32 model, `kokoro-multi-lang-v1_0`
(`model.onnx`, 310 MiB; the int8 file is 109 MiB). The engine version
changes with it (`kokoro-multi-lang-v1_0+sherpa-onnx-2.0.1`), so the app
makes every clip again; the old clips play until their replacement is
ready. Everything else of "Small memory" stays: 1 inference thread,
chunks of at most 100 symbols (fewer for slower speech), a fresh ONNX
Runtime session per chunk, the engine process started on demand and
ended after `VOCAB_TTS_IDLE_SECONDS` (180), the same voices, speaker ids
and front-end.

**Acceptance.** "She was reluctant to admit that the journey had been far
more exhausting than she had expected." from the new image, decoded and
measured at the two tone frequencies against six neighbouring bands
(±100–300 Hz): `af_heart` +1.6 dB at 4800 Hz, −2.2 dB at 9600 Hz;
`bf_emma` −0.7 / −1.6 dB (the int8 clips of 0.3.x: +16.0 / +17.0 and
+14.1 / +17.8 dB). Durations within ~2 % of the int8 clips; loudness
−16.1 LUFS.

**Setup of the measurements.** The image built from this repository in
the Podman VM (linux/arm64, Apple M5 Pro), hardened as in Compose,
`--cpus 1`, one thread; a fresh container per row, the VM's page cache
dropped before each; "anon" is `anon` of `memory.stat` sampled every
0.1 s, `memory.peak` the cgroup's, refaults `workingset_refault_file`.
Texts: those of `tools/tts-smoke.py` and
`crates/vocab-tts/tests/engine_limits.rs` (all synthetic). amd64 is not
measured here (the CI smoke test prints its numbers).

| Container memory (cgroup), limit 1280m unless noted | int8 (0.3.x) | fp32 |
|---|---|---|
| Idle after the start self-test, and 180 s after the last clip (anon) | ≤ 2 MiB | 1–2 MiB |
| `memory.peak` of the start self-test (both voices) | 274 MiB | ~900 MiB (anon + the files read) |
| Anon peak: a word | — | 515 MiB |
| Anon peak: sentences of 9–17 words | 332–396 MiB | 529–576 MiB |
| Anon peak / `memory.peak`: the 598-character text | — | 578–604 / 989 MiB |
| Anon peak / `memory.peak`: half of it at speed 0.5 | — | 580–605 / 990 MiB |
| Anon peak: worst accepted texts at speed 1.0 (compounds up to 600 characters, a 15-digit number, a spelled 64-letter word; the others 422) | ≤ 418 MiB | ≤ 588 MiB |
| Anon peak: the same at speed 0.5 (a 15-digit number, a spelled 64-letter word; the others 422) | ≤ 432 MiB | ≤ 607 MiB |
| File cache while speaking (model, voices, lexicons, CMUdict) | 181 MiB | 383 MiB (the model and voices, ~340 MiB, read for every chunk) |
| OOM kills, engine crashes (every run, every limit below) | 0 | 0 |

The fp32 engine holds about 180 MiB more anonymous memory than int8 while
it works (owner's earlier measurement, 1280m: 395 vs 593 MiB for a
sentence and a 309-character text); idle nothing changes. In the
container the file cache of the model is charged to whoever read it
first: after a fresh start `memory.current` stays at ~370–385 MiB of
reclaimable page cache while anon is 1–2 MiB.

**The limit.** Anon plus the files read for every chunk (~340 MiB) is
~920 MiB for words and sentences and ~950 MiB for the worst texts. Runs
of 24 words and sentences ("normal") and of 59 requests (those, the
598-character text, every worst text at both speeds, then the words and
sentences again; "all"):

| Limit | anon peak | `memory.peak` | file pages read again: normal / all | OOM kills |
|---|---|---|---|---|
| 640m (the int8 limit) | 576 / 605 MiB | 640 MiB | 2 035 045 / 4 105 169 | 0 |
| 900m | 576 / 598 MiB | 900 MiB (limit hit 917 / 3541 times) | 61 080 / 230 006 | 0 |
| **960m** | 576 / 600–607 MiB | 960 MiB | **0** / 1 799–2 978 | 0 |
| 1024m | 578 / 603 MiB | 964 / 989 MiB | 0 / 0 | 0 |

At 640m nothing is killed either, but the model is read from disk again
for every chunk (~85 000 pages, the whole model, per clip). At 900m the
cache of the model is squeezed by every clip: words and sentences alone
read ~10 MiB of it again per clip, the mixed run ~900 MiB in all. At
**960m** words and sentences read nothing again; the worst accepted texts
squeeze the cache a little at their peak: up to ~12 MiB (2 978 pages) in
the mixed run here, and in seven runs of `tools/tts-smoke.py` (its own
requests: a word, sentences, the 600-character text, half of it at speed
0.5, every worst text at both speeds) 494–3 331 pages (≤ 13 MiB); an
independent review measured up to 7 952 pages (31 MiB) for a run of worst
texts and 6 227 with concurrent requests. Nothing is killed at any of
these limits. The anonymous peak (607 MiB) has a margin of 58 % to 960m,
more than the 15 % the smoke test requires. So the limit is 960m
(Compose example, smoke test). The real RAM the service holds is still
its anonymous memory: ≤ ~600 MiB while it works (int8: ≤ ~430), a few MiB
idle; the file cache is dropped by the kernel when the host needs the
memory. The image is 437 MB (linux/arm64; 226 MB with int8).

**The smoke test's cache check.** The model's page cache is charged to
the cgroup that reads it first. In the smoke test the containers before
the API checks read it, so the API container showed `file 0 MiB` and its
refault check passed without measuring anything (also in the first run
against this image, "refaults 0"). Now the tool drops the page cache
before the API container (root or `sudo -n` on Linux; inside the Podman
machine) and checks that the sampled file cache reaches 90 % of the
model file; in CI (`CI=true`) a memory check that cannot be measured
fails. Its refault limit is 12 000 pages (~47 MiB): 3.6 times the highest
of the seven runs above, a sixth of one full re-read of the model. Each of
those runs (CI=true, 960m): every check passed, anon peak 596–607 MiB,
file cache peak 383 MiB, `oom_kill` 0, about 2.5–3 minutes for the whole
tool.

| Time, one thread, `--cpus 1` | int8 (0.3.x) | fp32 |
|---|---|---|
| Word | 0.9–1.0 s | 1.2–1.4 s (1.7 s for the first after the start) |
| Sentence (9–13 words) | 2.2–2.7 s | 2.5–3.0 s (once 3.5 s) |
| Sentence (17 words, 5 s of audio) | — | 3.4–4.0 s |
| The 598-character text (31 s of audio) | 19.8–19.9 s | 23.3 s |
| Half of it at speed 0.5 (34 s of audio) | — | 29.0 s |
| Worst accepted text (600 characters of compounds, 34 s of audio) | 23 s | 27.5 s |
| A spelled 64-letter word at speed 0.5 (29 s of audio) | — | 23.2 s |
