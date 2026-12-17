"""Isolated contract tests; never open a game, live board, or real runtime."""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from studio_guard import Guard, GuardError, main  # noqa: E402


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="moon_contract_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "game"
        self.project.mkdir()
        self.runtime = self.root / "local_runtime"
        self.guard = Guard(self.runtime)
        self.authority = self.guard.init(self.project, "director-1")
        self.contract = {
            "card": "batch-1/C1", "revision": 1, "attempt": 1,
            "actor": "owner-1", "role": "owner",
            "epoch": self.authority["epoch"],
            "pins": {"source": "a" * 40, "assets": "none", "criteria": "b" * 64},
            "scopes": ["src/world.py::tick", "result.md", "result_r1_a1.md"], "resources": ["owner"],
        }

    def request(self, **changes):
        result = copy.deepcopy(self.contract)
        result.update(changes)
        return result

    def reserve(self, request=None, project=None, director="director-1"):
        return self.guard.reserve(project or self.project, director, request or self.contract)

    def evidence(self, name="result.md"):
        result = self.project / name
        result.write_text("# Result\nA real report, not a product PASS.\n", encoding="utf-8")
        return result

    def test_evidence_integrity(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, self.contract, self.evidence("other.md"))
        report = self.evidence()
        report.write_bytes(b"  ")
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, self.contract, report)
        self.guard.submit(self.project, self.contract, self.evidence())
        self.guard.finish(self.project, "director-1", self.contract, True, "done")
        self.assertEqual(self.guard.check_result(self.project, self.contract)["integrity"], "verified")
        report.write_bytes(b"changed")
        with self.assertRaises(GuardError):
            self.guard.check_result(self.project, self.contract)

    def test_normal_receipt_submission_and_finished_are_distinct(self):
        self.assertTrue(self.reserve()["created"])
        self.assertEqual(self.guard.ack(self.project, self.contract)["state"], "received")
        result = self.guard.submit(self.project, self.contract, self.evidence())
        self.assertEqual(result["state"], "submitted")
        self.assertEqual(self.guard.status(self.project)["active_count"], 1)
        with self.assertRaises(GuardError):
            self.guard.finish(self.project, "director-1", self.contract, False, "done")
        self.guard.finish(self.project, "director-1", self.contract, True, "process ended")
        self.assertEqual(self.guard.status(self.project)["active_count"], 0)
        self.assertFalse(self.reserve()["created"])

    def test_duplicate_cannot_start_another_worker(self):
        self.reserve()
        self.assertFalse(self.reserve()["created"])
        with self.assertRaises(GuardError):
            self.reserve(self.request(actor="other"))

    def test_unreceived_work_cannot_submit_or_take_heavy_resource(self):
        self.reserve()
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, self.contract, self.evidence())
        with self.assertRaises(GuardError):
            self.guard.acquire(self.project, self.contract, ["screen"])

    def test_receipt_must_match_revision_attempt_and_all_pins(self):
        self.reserve()
        variants = [self.request(revision=2), self.request(attempt=2),
                    self.request(actor="wrong"), self.request(epoch="wrong")]
        for field in ("source", "assets", "criteria"):
            req = self.request()
            req["pins"][field] = "c" * (40 if field == "source" else 64)
            variants.append(req)
        for req in variants:
            with self.subTest(req=req), self.assertRaises(GuardError):
                self.guard.ack(self.project, req)

    def test_no_automatic_restart_after_unknown_end(self):
        self.reserve()
        with self.assertRaises(GuardError):
            self.reserve(self.request(attempt=2))
        self.guard.finish(self.project, "director-1", self.contract, True, "cancel confirmed")
        second = self.request(attempt=2)
        self.assertTrue(self.reserve(second)["created"])
        with self.assertRaises(GuardError):
            self.guard.ack(self.project, self.contract)

    def test_reopen_runtime_resumes_without_starting_work_again(self):
        self.reserve()
        other = Guard(self.runtime)
        self.assertFalse(other.reserve(self.project, "director-1", self.contract)["created"])
        other.ack(self.project, self.contract)
        self.assertEqual(self.guard.status(self.project)["active_count"], 1)

    def test_submission_is_not_a_product_verdict(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        report = self.evidence()
        report.write_text("# RED: required AC not met\n", encoding="utf-8")
        self.assertEqual(self.guard.submit(self.project, self.contract, report)["state"], "submitted")
        self.assertNotIn("verdict", self.guard.status(self.project))

    def test_result_is_pinned_and_cannot_be_overwritten_in_same_attempt(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        report = self.evidence()
        first = self.guard.submit(self.project, self.contract, report)
        self.assertEqual(first, self.guard.submit(self.project, self.contract, report))
        report.write_text("changed", encoding="utf-8")
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, self.contract, report)

    def test_missing_or_outside_result_is_rejected(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        for result in (self.project / "absent", self.root / "private.txt"):
            if result.name == "private.txt":
                result.write_text("outside", encoding="utf-8")
            with self.subTest(result=result), self.assertRaises(GuardError):
                self.guard.submit(self.project, self.contract, result)

    def test_director_and_epoch_are_fenced(self):
        with self.assertRaises(GuardError):
            self.reserve(director="stale-director")
        with self.assertRaises(GuardError):
            self.guard.init(self.project, "stale-director")
        self.assertFalse(self.guard.init(self.project, "director-1")["created"])
        self.reserve()
        with self.assertRaises(GuardError):
            self.guard.handover(self.project, "director-1", self.contract["epoch"], "director-2")
        self.guard.finish(self.project, "director-1", self.contract, True, "cancel confirmed")
        new = self.guard.handover(self.project, "director-1", self.contract["epoch"], "director-2")
        self.assertNotEqual(new["epoch"], self.contract["epoch"])
        with self.assertRaises(GuardError):
            self.reserve()

    def test_owner_capacity_is_shared_across_sessions(self):
        for i in range(8):
            self.reserve(self.request(card=f"B/C{i}", actor=f"actor-{i}", scopes=[f"src/file{i}.py"]))
        with self.assertRaises(GuardError):
            self.reserve(self.request(card="B/C9", scopes=["src/other.py"]))

    def test_file_and_function_scope_conflicts(self):
        self.reserve()
        self.reserve(self.request(card="B/C2", scopes=["src/world.py::render"]))
        for scope in ("src/world.py", "src\\WORLD.py::tick"):
            with self.subTest(scope=scope), self.assertRaises(GuardError):
                self.reserve(self.request(card="B/C3", scopes=[scope]))

    def test_rejects_unsafe_or_ambiguous_scope(self):
        for scope in ("../other.py", "src/*.py", "/absolute.py", "C:/outside.py", "src/a.py::"):
            with self.subTest(scope=scope), self.assertRaises(GuardError):
                self.reserve(self.request(scopes=[scope]))

    def test_art_directory_output_is_owned_and_cannot_overlap(self):
        art = self.request(card="ART/A", actor="art-01", role="art", scopes=["staging/species/"], resources=[])
        self.reserve(art)
        with self.assertRaises(GuardError):
            self.reserve(self.request(card="ART/B", actor="art-02", role="art",
                                     scopes=["staging/species/frame.png"], resources=[]))
        with self.assertRaises(GuardError):
            self.reserve(self.request(role="art", resources=["screen"]))

    def test_cli_full_workflow_and_error_paths(self):
        request = self.project / "contract.json"
        request.write_text(json.dumps(self.contract), encoding="utf-8")
        common = ["--runtime-dir", str(self.runtime), "--project", str(self.project)]
        def invoke(command, *extra):
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                code = main([command, *common, *extra])
            return code, output.getvalue(), errors.getvalue()
        director = ["--director", "director-1"]
        contract = ["--contract", str(request)]
        self.assertEqual(invoke("init", *director)[0], 0)
        self.assertEqual(invoke("reserve", *director, *contract)[0], 0)
        self.assertEqual(invoke("status")[0], 0)
        self.assertEqual(invoke("ack", *contract)[0], 0)
        self.assertEqual(invoke("acquire", *contract, "--resources", "cpu-test")[0], 0)
        self.assertEqual(invoke("release", *contract, "--resources", "cpu-test", "--stopped")[0], 0)
        self.assertEqual(invoke("submit", *contract)[0], 1)
        self.assertEqual(invoke("submit", *contract, "--result-file", str(self.evidence()))[0], 0)
        self.assertEqual(invoke("finish", *director, *contract, "--stopped")[0], 0)
        self.assertEqual(invoke("handover", *director, "--epoch", self.contract["epoch"],
                                "--new-director", "director-2")[0], 0)
        self.assertEqual(invoke("reserve", *director, *contract)[0], 1)

    def test_screen_and_performance_conflict_across_projects(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        self.guard.acquire(self.project, self.contract, ["cpu-test"])
        other = self.root / "other-game"
        other.mkdir()
        init = self.guard.init(other, "director-2")
        req = self.request(card="QA", actor="qa", role="verifier", epoch=init["epoch"],
                           scopes=[], resources=[])
        self.guard.reserve(other, "director-2", req)
        self.guard.ack(other, req)
        for resource in ("performance", "cpu-test"):
            with self.subTest(resource=resource), self.assertRaises(GuardError):
                self.guard.acquire(other, req, [resource])
        self.guard.acquire(other, req, ["screen"])            # screen checks run alongside cpu-test
        self.guard.release(other, req, ["screen"], True)
        self.guard.release(self.project, self.contract, ["cpu-test"], True)
        self.guard.acquire(other, req, ["screen", "performance"])
        with self.assertRaises(GuardError):
            self.guard.acquire(self.project, self.contract, ["render"])

    def test_owner_cannot_take_screen_or_performance_resource(self):
        for resources in (["owner", "screen"], ["owner", "performance"]):
            with self.subTest(resources=resources), self.assertRaises(GuardError):
                self.reserve(self.request(resources=resources))

    def test_three_unity_slots_machine_wide(self):
        for i in range(2):
            self.reserve(self.request(card=f"U{i}", scopes=[f"u{i}.cs"], resources=["owner", "unity-code"]))
        self.reserve(self.request(resources=["owner", "unity-code"]))
        with self.assertRaises(GuardError):
            other = self.root / "other"
            other.mkdir()
            epoch = self.guard.init(other, "director-1")["epoch"]
            self.reserve(self.request(card="C2", epoch=epoch, scopes=["different.cs"], resources=["owner", "unity-code"]), project=other)

    def test_resources_do_not_release_on_timeout_or_unconfirmed_end(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        self.guard.acquire(self.project, self.contract, ["cpu-test"])
        with self.assertRaises(GuardError):
            self.guard.release(self.project, self.contract, ["cpu-test"], False)
        with self.assertRaises(GuardError):
            self.guard.release(self.project, self.contract, ["owner"], True)
        self.assertEqual(self.guard.status(self.project)["active_count"], 1)

    def test_malformed_input_and_runtime_fail_closed(self):
        for req in (self.request(revision=True), self.request(attempt=0),
                    self.request(role="director"), self.request(resources=["unknown"]),
                    self.request(pins={"source": "fake"}), self.request(actor="")):
            with self.subTest(req=req), self.assertRaises(GuardError):
                self.reserve(req)
        state = self.runtime / "state.json"
        state.write_text("{broken", encoding="utf-8")
        with self.assertRaises(GuardError):
            self.guard.status(self.project)
        self.assertEqual(state.read_text(encoding="utf-8"), "{broken")

    def test_handover_requires_the_exact_epoch(self):
        with self.assertRaises(GuardError):
            self.guard.handover(self.project, "director-1", None, "director-2")

    def test_windows_scope_aliases_are_rejected(self):
        for i, scope in enumerate(("src/world.py.", "src/world.py ", "src./world.py", "src/world.py:: tick")):
            with self.subTest(scope=scope), self.assertRaises(GuardError):
                self.reserve(self.request(card=f"alias-{i}", scopes=[scope]))

    def test_end_confirmation_must_be_literal_true(self):
        self.reserve()
        for value in ("false", 1, None):
            with self.subTest(value=value), self.assertRaises(GuardError):
                self.guard.finish(self.project, "director-1", self.contract, value, "not confirmed")

    def test_semantically_corrupt_runtime_does_not_disable_capacity(self):
        self.reserve()
        state_file = self.runtime / "state.json"
        state = json.loads(state_file.read_text(encoding="utf-8"))
        authority = next(iter(state["projects"].values()))
        authority["tasks"][self.contract["card"]]["held"] = []
        state_file.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaises(GuardError):
            self.guard.status(self.project)

    def test_attempt_history_survives_and_old_result_path_cannot_be_reused(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        old = self.evidence("result_r1_a1.md")
        receipt = self.guard.submit(self.project, self.contract, old)["result"]
        self.guard.finish(self.project, "director-1", self.contract, True, "process ended")
        with self.assertRaises(GuardError):
            self.reserve(self.request(attempt=2))
        next_request = self.request(attempt=2, scopes=["result_r1_a2.md"])
        self.reserve(next_request)
        self.guard.ack(self.project, next_request)
        self.assertIn(receipt["sha256"], (self.runtime / "state.json").read_text(encoding="utf-8"))
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, next_request, old)

    def test_simultaneous_cards_cannot_share_a_result_path(self):
        self.reserve()
        self.guard.ack(self.project, self.contract)
        report = self.evidence()
        self.guard.submit(self.project, self.contract, report)
        second = self.request(card="B/C2", actor="owner-2", scopes=["src/other.py"])
        self.reserve(second)
        self.guard.ack(self.project, second)
        with self.assertRaises(GuardError):
            self.guard.submit(self.project, second, report)

    def test_shared_result_scope_is_blocked_before_writing(self):
        self.reserve(self.request(scopes=["src/first.py", "cards/shared.md"]))
        with self.assertRaises(GuardError):
            self.reserve(self.request(card="B/C2", actor="owner-2",
                                      scopes=["src/second.py", "cards/shared.md"]))

    def test_concurrent_delivery_starts_only_once(self):
        request = self.project / "contract.json"
        request.write_text(json.dumps(self.contract), encoding="utf-8")
        cmd = [sys.executable, str(SCRIPTS / "studio_guard.py"), "reserve",
               "--runtime-dir", str(self.runtime), "--project", str(self.project),
               "--director", "director-1", "--contract", str(request)]
        def run(_):
            return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=15)
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(run, range(3)))
        self.assertTrue(all(result.returncode == 0 for result in results), results)
        self.assertEqual(sum(json.loads(result.stdout)["created"] for result in results), 1)

    def test_cli_error_does_not_create_project_state(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "studio_guard.py"), "ack",
            "--runtime-dir", str(self.runtime), "--project", str(self.project)],
            capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertNotEqual(result.returncode, 0)

    def test_cli_unicode_identifiers_are_utf8_json(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "studio_guard.py"), "status",
            "--runtime-dir", str(self.runtime), "--project", str(self.project)],
            capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["director"], "director-1")
        other = self.root / "game_café_🚀"
        other.mkdir()
        result = subprocess.run([sys.executable, str(SCRIPTS / "studio_guard.py"), "init",
            "--runtime-dir", str(self.runtime), "--project", str(other), "--director", "director_café_🚀"],
            capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["director"], "director_café_🚀")


class SharedLedgerTests(unittest.TestCase):
    """Check director authority across sessions and project paths."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="moon_shared_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "game"
        self.project.mkdir()
        self.shared = self.root / "shared"

    def test_default_runtime_is_outside_appdata_and_env_overrides(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "appdata")}):
            os.environ.pop("KKAEMOON_STUDIO_RUNTIME_DIR", None)
            self.assertEqual(Guard().runtime_dir, Path.home() / ".kkaemoon-studio" / "coordination")
        with mock.patch.dict(os.environ, {"KKAEMOON_STUDIO_RUNTIME_DIR": str(self.shared)}):
            self.assertEqual(Guard().runtime_dir, self.shared)

    def test_same_game_cannot_get_a_second_director_under_another_path(self):
        guard = Guard(self.shared)
        guard.init(self.project, "claude-director")
        inner = self.project / "_no_sync" / "studio"
        inner.mkdir(parents=True)
        for path in (inner, self.root):
            with self.assertRaisesRegex(GuardError, "same game"):
                guard.init(path, "codex-root")
        self.assertFalse(guard.init(self.project, "claude-director")["created"])

    def test_inner_folder_with_its_own_repository_is_a_separate_game(self):
        inner = self.project / "_no_sync" / "story"
        (inner / ".git").mkdir(parents=True)
        for first, second in ((self.project, inner), (inner, self.project)):
            with self.subTest(first=first.name):
                guard = Guard(self.shared.parent / ("nested_" + first.name))
                guard.init(first, "director-a")
                self.assertTrue(guard.init(second, "director-b")["created"])
        linked = self.project / "_no_sync" / "wt"
        linked.mkdir()
        (linked / ".git").write_text("gitdir: elsewhere", encoding="utf-8")   # a worktree belongs to the same game
        guard = Guard(self.shared)
        guard.init(self.project, "director-a")
        with self.assertRaisesRegex(GuardError, "same game"):
            guard.init(linked, "director-b")

if __name__ == "__main__":
    unittest.main()
