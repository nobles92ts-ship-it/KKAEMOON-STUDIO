"""Run a local, disposable feature card and its evidence checks."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(*command):
    result = subprocess.run(
        command, stdout=subprocess.PIPE, encoding="utf-8",
        timeout=30, creationflags=NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError(f"Command {command[0]} exited {result.returncode}: {result.stdout.strip()}")
    return result.stdout.strip()


def python_script(name, *args):
    return json.loads(run(sys.executable, "-B", "-X", "utf8", SCRIPTS / name, *args))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(root):
    game = root / "game"
    evidence = game / "evidence"
    evidence.mkdir(parents=True)
    os.environ["KKAEMOON_STUDIO_RUNTIME_DIR"] = str(root / "coordination")

    def git(*args):
        return run("git", "-C", game, *args)

    def guard(command, *args):
        return python_script("studio_guard.py", command, "--project", game, *args)

    def publish_submission(contract, output):
        claim = guard("reserve", "--director", "demo-director", "--contract", contract)
        if not claim["created"]:
            raise RuntimeError("expected a new reservation")
        guard("ack", "--contract", contract)
        output()
        report = evidence / f"{contract.stem}.md"
        guard("submit", "--contract", contract, "--result-file", report)
        guard("finish", "--director", "demo-director", "--contract", contract,
              "--stopped", "--reason", "Example command completed synchronously")
        return report

    git("init", "-q")
    git("config", "user.name", "Studio Example")
    git("config", "user.email", "studio-example@example.invalid")
    git("config", "commit.gpgsign", "false")
    git("config", "core.hooksPath", str(root / "empty-hooks"))
    feature = game / "checkpoint.py"
    feature.write_text("print('start')\n", encoding="utf-8")
    criteria = game / "criteria.md"
    criteria.write_text("@AC CP-1 test Loading a save prints checkpoint-2.\n", encoding="utf-8")
    git("add", "checkpoint.py", "criteria.md")
    git("commit", "-qm", "Add initial checkpoint example")
    epoch = guard("init", "--director", "demo-director")["epoch"]

    def make_contract(role, actor, scopes, resources):
        contract = root / f"{role}.json"
        contract.write_text(json.dumps({
            "card": f"demo/checkpoint-{role}", "revision": 1, "attempt": 1,
            "actor": actor, "role": role, "epoch": epoch,
            "pins": {"source": git("rev-parse", "HEAD"), "assets": "none", "criteria": sha(criteria)},
            "scopes": scopes, "resources": resources,
        }), encoding="utf-8")
        return contract

    owner = make_contract("owner", "codex-demo-owner", ["checkpoint.py", "evidence/owner.md"], ["owner"])

    def implement():
        feature.write_text("print('checkpoint-2')\n", encoding="utf-8")
        observed = run(sys.executable, feature)
        if observed != "checkpoint-2":
            raise RuntimeError(f"owner check failed: {observed}")
        (evidence / "owner.md").write_text(f"Owner self-test: {observed}\n", encoding="utf-8")

    publish_submission(owner, implement)
    git("add", "checkpoint.py")
    git("commit", "-qm", "Restore checkpoint when loading")
    source = git("rev-parse", "HEAD")
    python_script("studio_feedback.py", "--project", game, "merge", "--contract", owner,
                  "--commit", source, "--id", f"demo/checkpoint-owner@{source}", "--tag", "save")

    verifier = make_contract("verifier", "codex-demo-verifier", ["evidence/verifier.md", "evidence/test.log"], [])

    def verify():
        observed = run(sys.executable, feature)
        result = evidence / "test.log"
        result.write_text(f"python checkpoint.py -> exit 0; stdout: {observed}\n", encoding="utf-8")
        if observed == "checkpoint-2":
            report = f"@OBS CP-1 PASS {sha(result)} test.log"
        else:
            report = f"@OBS CP-1 RED expected checkpoint-2, saw {observed}"
        (evidence / "verifier.md").write_text(report + "\n", encoding="utf-8")

    report = publish_submission(verifier, verify)
    checked = python_script("studio_acceptance.py", "--project", game, "--tree", game,
                            "--contract", verifier, "--criteria", criteria)
    feedback = python_script("studio_feedback.py", "--project", game, "review", "--tag", "save")
    print(json.dumps({"acceptance": checked, "report": report.read_text(encoding="utf-8").strip(),
                      "test_log": (evidence / "test.log").read_text(encoding="utf-8").strip(),
                      "feedback": feedback}, indent=2))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="kkaemoon-") as folder:
        main(Path(folder))
