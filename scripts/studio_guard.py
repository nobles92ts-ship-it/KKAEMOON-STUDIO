"""Local dispatch reservations, not a queue, process supervisor, or product judge.

All participants (Claude and Codex) use one machine-local ledger, `default_runtime()`.
Identity strings are workflow assertions, not OS authentication. Existing project
runners still apply. Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Iterator

RESOURCES = {"owner", "unity-code", "screen", "cpu-test", "performance", "render"}
CAPACITY = {"owner": 8, "unity-code": 3, "screen": 1, "cpu-test": 1,
            "performance": 1, "render": 1}
HEAVY = {"screen", "cpu-test", "performance", "render"}
CONFLICTS = {"screen": {"screen", "performance", "render"}, "cpu-test": {"cpu-test", "performance"},
             "performance": HEAVY, "render": {"screen", "performance", "render"}}
RUNTIME_ENV = "KKAEMOON_STUDIO_RUNTIME_DIR"


def default_runtime() -> Path:
    """Use one machine-local ledger shared by studio sessions."""
    value = os.environ.get(RUNTIME_ENV)
    return Path(value) if value else Path.home() / ".kkaemoon-studio" / "coordination"



class GuardError(ValueError):
    """Invalid contract, stale authority, or conflicting reservation."""


def _name(value: object) -> str:
    if (not isinstance(value, str) or not value.strip() or value != value.strip()
            or len(value) > 240):
        raise GuardError("identifier must be a nonempty string of at most 240 characters")
    if any(ord(char) < 32 for char in value):
        raise GuardError("control characters in identifier")
    return value


def _scope(value: object) -> str:
    value = _name(value).replace("\\", "/")
    filename, separator, function = value.partition("::")
    directory = filename.endswith("/")
    parts = filename.rstrip("/").split("/")
    if (not filename or filename.startswith("/") or ":" in filename
            or any(part in {"", ".", ".."} or part != part.rstrip(" .") for part in parts)
            or any(char in value for char in "*?[]") or (separator and not function)):
        raise GuardError("scope must be a project-relative file or file::function")
    if directory and separator:
        raise GuardError("directory scopes cannot name a function")
    if separator and (not function.strip() or function != function.strip() or "::" in function):
        raise GuardError("function scope must use an exact unambiguous name")
    return (str(PurePosixPath(filename)).casefold() + ("/" if directory else "")
            + ("::" + function.casefold() if separator else ""))


def _resources(values: object, role: str) -> list[str]:
    if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
        raise GuardError("resources must be a list")
    if len(values) != len(set(values)) or not set(values) <= RESOURCES:
        raise GuardError("unknown or duplicate resource")
    if role != "verifier" and set(values) & {"screen", "performance"}:
        raise GuardError("only verifiers can reserve screen or performance judging")
    if role != "owner" and set(values) & {"owner", "unity-code"}:
        raise GuardError("only implementation owners can hold owner/editor slots")
    return sorted(values)


def _contract(value: object) -> dict:
    fields = {"card", "revision", "attempt", "actor", "role", "epoch", "pins", "scopes", "resources"}
    if not isinstance(value, dict) or set(value) != fields:
        raise GuardError("contract requires exactly card/revision/attempt/actor/role/epoch/pins/scopes/resources")
    result = copy.deepcopy(value)
    for key in ("card", "actor", "epoch"):
        _name(result[key])
    for key in ("revision", "attempt"):
        if not isinstance(result[key], int) or isinstance(result[key], bool) or result[key] < 1:
            raise GuardError("revision and attempt must be positive integers")
    if result["role"] not in ("owner", "verifier", "art"):
        raise GuardError("role must be owner, verifier, or art")
    pins = result["pins"]
    if not isinstance(pins, dict) or set(pins) != {"source", "assets", "criteria"}:
        raise GuardError("pins require source, assets, and criteria")
    for key, digest in pins.items():
        lengths = (40, 64) if key == "source" else (64,)
        if key == "assets" and digest == "none":
            continue
        if (not isinstance(digest, str) or len(digest) not in lengths
                or any(char not in "0123456789abcdef" for char in digest)):
            raise GuardError("pins must be full lowercase digests; only assets may be none")
    if not isinstance(result["scopes"], list):
        raise GuardError("scopes must be a list")
    result["scopes"] = sorted({_scope(scope) for scope in result["scopes"]})
    result["resources"] = _resources(result["resources"], result["role"])
    if result["role"] == "owner" and (not result["scopes"] or "owner" not in result["resources"]):
        raise GuardError("owner requires file scopes and an owner slot")
    if result["role"] == "art" and not result["scopes"]:
        raise GuardError("art requires explicit staging output scopes")
    return result


class Guard:
    """Serialize local reservations across processes and project sessions."""

    def __init__(self, runtime_dir: Path | None = None) -> None:
        self.runtime_dir = Path(runtime_dir) if runtime_dir else default_runtime()

    @contextmanager
    def _transaction(self, write: bool = True) -> Iterator[dict]:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        with (self.runtime_dir / "state.lock").open("a+b") as lock:
            if lock.seek(0, os.SEEK_END) == 0:
                lock.write(b"\0")
                lock.flush()
            deadline = time.monotonic() + 3
            while True:
                try:
                    self._file_lock(lock, True)
                    break
                except OSError as error:
                    if time.monotonic() >= deadline:
                        raise GuardError("local state is busy; inspect, do not bypass") from error
                    time.sleep(0.02)
            try:
                state = self._load()
                yield state
                if write:
                    self._save(state)
            finally:
                self._file_lock(lock, False)

    @staticmethod
    def _file_lock(handle, acquire: bool) -> None:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK if acquire else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB if acquire else fcntl.LOCK_UN)

    def _load(self) -> dict:
        filename = self.runtime_dir / "state.json"
        if not filename.exists():
            return {"schema": 1, "projects": {}}
        try:
            state = json.loads(filename.read_text(encoding="utf-8"))
        except ValueError as error:
            raise GuardError("invalid local runtime; preserve it and investigate") from error
        return self._check(state)

    def _check(self, state: dict) -> dict:
        try:
            if (isinstance(state["schema"], bool) or state["schema"] != 1
                    or not isinstance(state["projects"], dict)):
                raise ValueError("wrong schema")
            for project_key, project in state["projects"].items():
                _name(project["director"])
                _name(project["epoch"])
                if not isinstance(project["tasks"], dict) or not isinstance(project["receipts"], dict):
                    raise ValueError("invalid tasks")
                for card, task in project["tasks"].items():
                    self._validate_task(project_key, project, card, task)
                for receipt in project["receipts"].values():
                    _contract(receipt["contract"])
                    self._validate_result(project_key, receipt["result"])
            for key, project in state["projects"].items():
                for card, task in project["tasks"].items():
                    if task["state"] != "finished":
                        self._available(state, key, card, task["contract"], task["held"], True)
            return state
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise GuardError("invalid local runtime; preserve it and investigate") from error

    @staticmethod
    def _validate_result(project: str, receipt: dict) -> None:
        if (not isinstance(receipt, dict) or set(receipt) != {"path", "sha256"}
                or not isinstance(receipt["path"], str)
                or not Path(receipt["path"]).is_absolute()
                or not Path(receipt["path"]).is_relative_to(Path(project))):
            raise GuardError("invalid result receipt")
        digest = receipt["sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise GuardError("invalid result digest")

    def _validate_task(self, key: str, authority: dict, card: str, task: dict) -> None:
        contract = _contract(task["contract"])
        held = _resources(task["held"], contract["role"])
        if task["contract"] != contract or card != contract["card"] or task["held"] != held:
            raise GuardError("noncanonical task record")
        status = task["state"]
        if status not in {"reserved", "received", "submitted", "finished"}:
            raise GuardError("invalid task state")
        if "result" in task:
            self._validate_result(key, task["result"])
        if status == "finished":
            _name(task["execution_end_reason"])
            if held:
                raise GuardError("finished task still holds resources")
            return
        if contract["epoch"] != authority["epoch"]:
            raise GuardError("active task has stale authority")
        lifetime = set(contract["resources"]) - HEAVY
        if not lifetime <= set(held):
            raise GuardError("active task lost a lifetime resource")
        if status == "reserved" and held != contract["resources"]:
            raise GuardError("unreceived task changed its resources")
        if (status == "submitted") != ("result" in task):
            raise GuardError("submission state and evidence disagree")

    def _save(self, state: dict) -> None:
        temporary = self.runtime_dir / ("state_" + uuid.uuid4().hex + ".tmp")
        try:
            with temporary.open("x", encoding="utf-8", newline="\n") as output:
                json.dump(state, output, ensure_ascii=False, indent=2)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.runtime_dir / "state.json")
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _project(project: Path) -> str:
        project = Path(project)
        if not project.is_dir():
            raise GuardError("project directory does not exist")
        return os.path.normcase(str(project.resolve()))

    def _authority(self, state: dict, project: Path, director: str | None = None,
                   epoch: str | None = None) -> tuple[str, dict]:
        key = self._project(project)
        if key not in state["projects"]:
            raise GuardError("unregistered project; current director must initialize at a safe boundary")
        authority = state["projects"][key]
        if director is not None and authority["director"] != director:
            raise GuardError("not the current writing director")
        if epoch is not None and authority["epoch"] != epoch:
            raise GuardError("stale director epoch")
        return key, authority

    @staticmethod
    def _same_game(projects: dict, key: str) -> str | None:
        """Another key nested in or around this one names the same game: one director only.

        Exception (2026-12-11 owner decision): an inner folder with its own .git directory is a
        separate repository, hence a separate game. A linked worktree has a .git *file* and stays one game.
        """
        path = Path(key)
        for other in projects:
            if other == key:
                continue
            if path.is_relative_to(other):
                inner = path
            elif Path(other).is_relative_to(path):
                inner = Path(other)
            else:
                continue
            if not (inner / ".git").is_dir():
                return other
        return None

    def init(self, project: Path, director: str) -> dict:
        """Register once. Never infer or replace an existing writing director."""
        _name(director)
        with self._transaction() as state:
            key = self._project(project)
            created = key not in state["projects"]
            if created:
                other = self._same_game(state["projects"], key)
                if other:
                    raise GuardError("same game is already registered as " + other + "; one director per game")
                state["projects"][key] = {
                    "director": director, "epoch": uuid.uuid4().hex, "tasks": {}, "receipts": {}}
            _, authority = self._authority(state, project, director)
            return {"created": created, "project": key, "director": director, "epoch": authority["epoch"]}

    @staticmethod
    def _overlap(left: str, right: str) -> bool:
        a, _, fa = left.partition("::")
        b, _, fb = right.partition("::")
        if (a.endswith("/") and b.startswith(a)) or (b.endswith("/") and a.startswith(b)):
            return True
        return a == b and (not fa or not fb or fa == fb)

    def _available(self, state: dict, project: str, card: str, request: dict,
                   resources: list[str], check_scopes: bool = False) -> None:
        for resource in resources:
            count = 0
            for other_project, authority in state["projects"].items():
                for other_card, task in authority["tasks"].items():
                    if task["state"] == "finished" or (other_project == project and other_card == card):
                        continue
                    if resource == "owner" and other_project != project:
                        continue
                    count += resource in task["held"]
                    if set(task["held"]) & CONFLICTS.get(resource, set()):
                        raise GuardError("resource conflict: " + resource)
            if count >= CAPACITY[resource]:
                raise GuardError("resource capacity reached: " + resource)
        if check_scopes:
            for other_card, task in state["projects"][project]["tasks"].items():
                if other_card == card or task["state"] == "finished":
                    continue
                if any(self._overlap(a, b) for a in request["scopes"] for b in task["contract"]["scopes"]):
                    raise GuardError("file/function already owned by " + other_card)

    def reserve(self, project: Path, director: str, contract: dict) -> dict:
        """Return created=true exactly once; duplicates must not spawn a worker."""
        contract = _contract(contract)
        with self._transaction() as state:
            key, authority = self._authority(state, project, director, contract["epoch"])
            old = authority["tasks"].get(contract["card"])
            if old:
                current = old["contract"]
                version = (contract["revision"], contract["attempt"])
                previous = (current["revision"], current["attempt"])
                if version == previous:
                    if contract != current:
                        raise GuardError("same business key with a different contract")
                    return {"created": False, "state": old["state"]}
                if version < previous or old["state"] != "finished":
                    raise GuardError("stale request or previous task still active")
            occupied = {Path(r["result"]["path"]).as_posix().casefold()
                        for r in authority["receipts"].values()}
            for scope in contract["scopes"]:
                if (Path(key) / scope).as_posix().casefold() in occupied:
                    raise GuardError("previous evidence path is immutable; reserve a new path")
            self._available(state, key, contract["card"], contract, contract["resources"], True)
            authority["tasks"][contract["card"]] = {
                "contract": contract, "held": contract["resources"][:], "state": "reserved"}
            return {"created": True, "state": "reserved"}

    def _task(self, state: dict, project: Path, contract: dict) -> tuple[str, dict]:
        contract = _contract(contract)
        key, authority = self._authority(state, project, epoch=contract["epoch"])
        task = authority["tasks"].get(contract["card"])
        if not task or task["contract"] != contract:
            raise GuardError("receipt/result does not match current card, actor, version, or pins")
        return key, task

    def ack(self, project: Path, contract: dict) -> dict:
        """Acknowledge the exact assigned contract before expensive work."""
        with self._transaction() as state:
            _, task = self._task(state, project, contract)
            if task["state"] not in {"reserved", "received"}:
                raise GuardError("task already submitted or finished; do not restart")
            task["state"] = "received"
            return {"state": task["state"]}

    def acquire(self, project: Path, contract: dict, resources: list[str]) -> dict:
        """Reserve heavy resources just before their phase; no command is executed."""
        with self._transaction() as state:
            key, task = self._task(state, project, contract)
            resources = _resources(resources, task["contract"]["role"])
            if task["state"] != "received":
                raise GuardError("resource phase requires a received, unfinished task")
            self._available(state, key, contract["card"], contract, resources)
            task["held"] = sorted(set(task["held"]) | set(resources))
            return {"held": task["held"][:]}

    def release(self, project: Path, contract: dict, resources: list[str], stopped: bool) -> dict:
        """Release a completed heavy phase; lifetime owner/editor slots stay held."""
        with self._transaction() as state:
            _, task = self._task(state, project, contract)
            values = set(_resources(resources, task["contract"]["role"]))
            if (stopped is not True or task["state"] not in {"received", "submitted"}
                    or not values <= HEAVY or not values <= set(task["held"])):
                raise GuardError("confirm phase end; only held heavy resources can be released")
            task["held"] = sorted(set(task["held"]) - values)
            return {"held": task["held"][:]}

    @staticmethod
    def _report_digest(project, task, result):
        root = Path(project).resolve()
        if not result.is_file() or not result.is_relative_to(root):
            raise GuardError("report missing or outside project")
        relative = _scope(result.relative_to(root).as_posix())
        if relative not in task["contract"]["scopes"]:
            raise GuardError("reserve the exact report path in scopes before writing")
        data = result.read_bytes()
        if not data.decode("utf-8-sig").strip():
            raise GuardError("empty report")
        return hashlib.sha256(data).hexdigest()

    def check_result(self, project, contract):
        with self._transaction(False) as state:
            _, task = self._task(state, project, contract)
            receipt = task.get("result")
            if not receipt:
                raise GuardError("no submission for this attempt")
            result = Path(receipt["path"]).resolve()
            if self._report_digest(project, task, result) != receipt["sha256"]:
                raise GuardError("report changed after submission")
            return {"integrity": "verified", "product_verdict": "not_evaluated",
                    "state": task["state"], "result": receipt}

    def submit(self, project: Path, contract: dict, result_file: Path) -> dict:
        """Pin a real report. RED and missing AC remain product judgments elsewhere."""
        with self._transaction() as state:
            _, task = self._task(state, project, contract)
            result = Path(result_file).resolve()
            if not result.is_file() or not result.is_relative_to(Path(project).resolve()):
                raise GuardError("result must be an existing file inside the project")
            digest = self._report_digest(project, task, result)
            receipt = {"path": str(result), "sha256": digest}
            if task["state"] == "submitted" and task.get("result") == receipt:
                return {"state": "submitted", "result": receipt}
            if task["state"] != "received":
                raise GuardError("task is unreceived, finished, or submitted with different evidence")
            _, authority = self._authority(state, project)
            if any(other is not task and other.get("result", {}).get("path", "").casefold() == receipt["path"].casefold()
                   for other in authority["tasks"].values()):
                raise GuardError("another card already owns this result path")
            if any(old["result"]["path"].casefold() == receipt["path"].casefold() for old in authority["receipts"].values()):
                raise GuardError("previous evidence path is immutable; use a versioned result file")
            task.update(state="submitted", result=receipt)
            return {"state": "submitted", "result": receipt}

    def finish(self, project: Path, director: str, contract: dict, stopped: bool, reason: str) -> dict:
        """Director confirms execution end, not acceptance or public release."""
        _name(reason)
        with self._transaction() as state:
            self._authority(state, project, director)
            _, task = self._task(state, project, contract)
            if stopped is not True:
                raise GuardError("execution end is unknown; keep resources and do not clone")
            if "result" in task:
                _, authority = self._authority(state, project)
                identity = json.dumps([contract["card"], contract["revision"], contract["attempt"]])
                authority["receipts"][identity] = {
                    "contract": copy.deepcopy(task["contract"]), "result": copy.deepcopy(task["result"])}
            task.update(state="finished", held=[], execution_end_reason=reason)
            return {"state": "finished", "product_verdict": "not_evaluated"}

    def handover(self, project: Path, director: str, epoch: str, new_director: str) -> dict:
        """Explicit authority change only after every registered execution has ended."""
        _name(new_director)
        _name(epoch)
        with self._transaction() as state:
            _, authority = self._authority(state, project, director, epoch)
            if any(task["state"] != "finished" for task in authority["tasks"].values()):
                raise GuardError("active or unknown executions prevent handover")
            authority.update(director=new_director, epoch=uuid.uuid4().hex)
            return {"director": new_director, "epoch": authority["epoch"]}

    def status(self, project: Path) -> dict:
        """Return a compact current snapshot, not the historical Markdown board."""
        with self._transaction(False) as state:
            _, authority = self._authority(state, project)
            active = {card: {"state": task["state"], "actor": task["contract"]["actor"],
                             "revision": task["contract"]["revision"],
                             "attempt": task["contract"]["attempt"], "held": task["held"]}
                      for card, task in authority["tasks"].items() if task["state"] != "finished"}
            return {"director": authority["director"], "epoch": authority["epoch"],
                    "runtime": str(self.runtime_dir), "active_count": len(active), "tasks": active}


def main(argv: list[str] | None = None) -> int:
    """JSON CLI. Exit 1 means no dispatch; created=false means no new worker."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "status", "reserve", "ack", "acquire", "release",
                                             "submit", "check-result", "finish", "handover"])
    parser.add_argument("--project", type=Path)
    parser.add_argument("--runtime-dir", type=Path,
                        help="isolated tests only; production uses ~/.kkaemoon-studio/coordination or " + RUNTIME_ENV)
    parser.add_argument("--director")
    parser.add_argument("--new-director")
    parser.add_argument("--epoch")
    parser.add_argument("--contract", type=Path)
    parser.add_argument("--resources", nargs="*", default=[])
    parser.add_argument("--result-file", type=Path)
    parser.add_argument("--stopped", action="store_true")
    parser.add_argument("--reason", default="execution ended")
    args = parser.parse_args(argv)
    guard = Guard(args.runtime_dir)
    try:
        if args.project is None:
            raise GuardError("--project is required")
        if args.command in {"init", "reserve", "finish", "handover"}:
            _name(args.director)
        request = None
        if args.command in {"reserve", "ack", "acquire", "release", "submit", "check-result", "finish"}:
            if args.contract is None:
                raise GuardError("--contract is required")
            request = json.loads(args.contract.read_text(encoding="utf-8-sig"))
        if args.command == "init":
            output = guard.init(args.project, args.director)
        elif args.command == "status":
            output = guard.status(args.project)
        elif args.command == "reserve":
            output = guard.reserve(args.project, args.director, request)
        elif args.command == "ack":
            output = guard.ack(args.project, request)
        elif args.command == "acquire":
            output = guard.acquire(args.project, request, args.resources)
        elif args.command == "release":
            output = guard.release(args.project, request, args.resources, args.stopped)
        elif args.command == "check-result":
            output = guard.check_result(args.project, request)
        elif args.command == "submit":
            if args.result_file is None:
                raise GuardError("--result-file is required")
            output = guard.submit(args.project, request, args.result_file)
        elif args.command == "finish":
            output = guard.finish(args.project, args.director, request, args.stopped, args.reason)
        else:
            output = guard.handover(args.project, args.director, args.epoch, args.new_director)
        print(json.dumps(output, ensure_ascii=False))
        return 0
    except (GuardError, OSError, ValueError) as error:
        print(json.dumps({"blocked": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
