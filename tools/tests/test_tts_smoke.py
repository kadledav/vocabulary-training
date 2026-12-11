"""Pure parts of tools/tts-smoke.py: the filesystem rule (no programs but
/vocab-tts and the base image's shared libraries), the MP3 frame parser and
the memory figure of `docker stats`. The image itself is exercised in CI.

Run: python3 -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))

_spec = importlib.util.spec_from_file_location("tts_smoke", TOOLS / "tts-smoke.py")
assert _spec and _spec.loader
smoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smoke)

ELF = b"\x7fELF"


def frame(bitrate_index: int = 8, rate_index: int = 1, padding: int = 0, mono: bool = True) -> bytes:
    """One MPEG-2 layer III frame (header + zero payload)."""
    bitrate = smoke.BITRATES_V2[bitrate_index]
    rate = smoke.RATES_V2[rate_index]
    length = 72 * bitrate * 1000 // rate + padding
    header = bytes([0xFF, 0xF3, (bitrate_index << 4) | (rate_index << 2) | (padding << 1), 0xC0 if mono else 0x00])
    return header + bytes(length - 4)


class ImagePrograms(unittest.TestCase):
    def test_r83_only_the_service_and_shared_libraries(self):
        entries = [
            ("vocab-tts", True, ELF),
            ("lib/aarch64-linux-gnu/libc.so.6", True, ELF),
            ("usr/lib/x86_64-linux-gnu/libstdc++.so.6.0.33", True, ELF),
            ("lib/ld-linux-aarch64.so.1", True, ELF),
            ("lib64/ld-linux-x86-64.so.2", True, ELF),
            ("model/model.onnx", True, b"\x08\x07\x12\x07"),
            ("licenses/SOURCE.md", True, b"# Co"),
            ("etc/passwd", True, b"root"),
        ]
        self.assertEqual(smoke.image_programs(entries), [])

    def test_r83_shells_and_other_programs_are_found(self):
        entries = [
            ("bin/sh", False, b""),  # a symlink counts
            ("usr/bin/openssl", True, ELF),
            ("usr/local/bin/tool", True, ELF),
            ("lib/helper", True, ELF),  # in a lib dir but not a shared library
            ("./bin/busybox", True, ELF),
        ]
        self.assertEqual(
            smoke.image_programs(entries),
            ["bin/busybox", "bin/sh", "lib/helper", "usr/bin/openssl", "usr/local/bin/tool"],
        )


class Mp3Frames(unittest.TestCase):
    def test_r40_counts_frames_and_duration(self):
        data = frame() * 50 + frame(bitrate_index=5, padding=1) * 10
        frames, rate, duration_ms = smoke.mp3_frames(data)
        self.assertEqual((frames, rate), (60, 24000))
        self.assertEqual(duration_ms, 60 * 576 * 1000 // 24000)

    def test_r40_rejects_what_is_not_a_clean_mono_mpeg2_stream(self):
        cases = {
            "empty": b"",
            "garbage": b"ID3\x04" + bytes(100),
            "truncated": frame() * 3 + frame()[:50],
            "stereo": frame(mono=False),
            "bad bitrate": bytes([0xFF, 0xF3, 0xF4, 0xC0]) + bytes(100),
            "rate change": frame(rate_index=1) + frame(rate_index=0),
            "mpeg-1": bytes([0xFF, 0xFB, 0x90, 0xC0]) + bytes(400),
        }
        for label, data in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                smoke.mp3_frames(data)


class Memory(unittest.TestCase):
    def test_r83_cgroup_numbers(self):
        stat = "anon 4194304\nfile 121634816\nkernel 917504\nanon_thp 0\nfile_mapped 0\n"
        self.assertEqual(
            smoke.cgroup_numbers("130023424\n", "400556032\n", stat),
            {"current": 130023424, "peak": 400556032, "anon": 4194304, "file": 121634816},
        )
        # Older kernels have no memory.peak.
        self.assertEqual(smoke.cgroup_numbers("1048576", None, "anon 1\n"), {"current": 1048576, "anon": 1})
        # Refaults of memory.stat and OOM kills of memory.events (the engine
        # process is a child: Docker's OOMKilled stays false when it dies).
        numbers = smoke.cgroup_numbers(
            "1048576", "", "anon 1\nworkingset_refault_anon 5\nworkingset_refault_file 42\n",
            "low 0\nhigh 0\nmax 12\noom 1\noom_kill 1\noom_group_kill 0\n",
        )
        self.assertEqual(numbers, {"current": 1048576, "anon": 1, "refaults": 42, "oom_kill": 1})
        self.assertEqual(smoke.mib({"anon": 1 << 20, "refaults": 42, "oom_kill": 0}),
                         "anon 1 MiB, refaults 42, oom_kill 0")
        self.assertEqual(smoke.mib({"current": 3 << 20, "anon": 1 << 20}), "current 3 MiB, anon 1 MiB")

    def test_r83_limit_covers_the_measured_peak(self):
        # docs/design/tts-spike.md, "Back to fp32": an anonymous peak of
        # ~600 MiB for the worst accepted texts at every speed and ~340 MiB
        # of file cache read for every chunk (the model and the voices) in
        # one engine process (arm64; amd64 is measured by CI): the limit
        # holds both for words and sentences, and the anonymous peak check
        # keeps its margin to an OOM kill.
        self.assertGreaterEqual(smoke.MEMORY_LIMIT_BYTES, (580 + 340) * 2**20)
        self.assertGreaterEqual(smoke.MEMORY_LIMIT_BYTES / smoke.ANON_MARGIN, 600 * 2**20)
        self.assertGreaterEqual(smoke.ANON_MARGIN, 1.15)
        self.assertLess(smoke.MEMORY_LIMIT_BYTES, 1024 * 2**20)

    def test_r83_refaults_count_only_when_the_model_cache_is_charged_here(self):
        model = 325_560_556
        self.assertTrue(smoke.cache_measured(int(model * smoke.CACHE_SHARE) + 1, model))
        # Charged to another cgroup: the container shows (almost) no cache.
        self.assertFalse(smoke.cache_measured(0, model))
        self.assertFalse(smoke.cache_measured(20 * 2**20, model))
        # The model size is unknown (the image could not be listed).
        self.assertFalse(smoke.cache_measured(400 * 2**20, None))
        # Far below one full re-read of the model (4 KiB pages), so a limit
        # that squeezes the model out still fails.
        self.assertLess(smoke.REFAULT_LIMIT * 4, model // 4096)

    def test_r83_unmeasured_memory_checks_fail_in_ci_and_are_reported_elsewhere(self):
        saved = (smoke.STRICT, list(smoke.RESULTS))
        # No `::error` annotation from this test in CI, no output.
        quiet = contextlib.ExitStack()
        quiet.enter_context(mock.patch.object(smoke.gha, "error"))
        quiet.enter_context(contextlib.redirect_stdout(io.StringIO()))
        try:
            smoke.RESULTS.clear()
            smoke.STRICT = True
            smoke.unmeasured(["memory: a"], "cgroup not readable here")
            smoke.STRICT = False
            smoke.unmeasured(["memory: b"], "cgroup not readable here")
            self.assertEqual(smoke.RESULTS[0][:2], ("memory: a", False))
            self.assertIn("not measured", smoke.RESULTS[0][2])
            self.assertEqual(smoke.RESULTS[1][:2], ("memory: b", None))
            self.assertIn("NOT MEASURED", smoke.RESULTS[1][2])
        finally:
            quiet.close()
            smoke.STRICT = saved[0]
            smoke.RESULTS[:] = saved[1]

    def test_r83_http_waits_as_long_as_the_service_may_take(self):
        # The service's own request timeout is 600 s (vocab-tts http.rs).
        self.assertGreaterEqual(smoke.HTTP_TIMEOUT, 600)

    def test_r83_the_smoke_test_runs_under_the_compose_limit(self):
        compose = (TOOLS.parent / "deploy" / "docker-compose.example.yml").read_text()
        tts = compose.split("  vocabulary-tts:\n", 1)[1]
        self.assertIn(f"    mem_limit: {smoke.MEMORY_LIMIT}\n", tts)
        self.assertEqual(smoke.MEMORY_LIMIT_BYTES, int(smoke.MEMORY_LIMIT.rstrip("m")) * 2**20)


if __name__ == "__main__":
    unittest.main()
