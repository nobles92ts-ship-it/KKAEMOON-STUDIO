"""Verify evidence for one current verifier dispatch. Never merge or release."""
import argparse
import hashlib
import json
import sqlite3
from studio_feedback import observation
import subprocess
import sys
from pathlib import Path

from studio_guard import Guard, GuardError


def digest(data):
    return hashlib.sha256(data).hexdigest()


def evaluate(criteria, report, folder):
    required = {}
    baselines, screens, comparisons = {}, {}, {}
    for line in criteria.splitlines():
        if line.strip().startswith("@BASE"):
            parts = line.split(maxsplit=3)
            if len(parts)!=4 or parts[0]!="@BASE" or parts[1] in baselines:
                raise ValueError("invalid or duplicate @BASE")
            baselines[parts[1]]=parts[2:]
    for line in criteria.splitlines():
        if not line.strip().startswith("@AC"):
            continue
        parts = line.split(maxsplit=3)
        if (len(parts) != 4 or parts[0] != "@AC" or parts[2] not in ("screen", "test")
                or parts[1] in required):
            raise ValueError("invalid or duplicate AC: " + line)
        required[parts[1]] = parts[2]
    if not required:
        raise ValueError("no @AC requirements")
    seen, issues = set(), []
    for line in report.splitlines():
        if not line.strip().startswith("@OBS"):
            continue
        row = line.strip().split(maxsplit=4)
        if len(row) < 3 or row[0] != "@OBS" or row[1] not in required or row[1] in seen:
            raise ValueError("invalid or duplicate observation: " + line)
        key, status = row[1:3]
        seen.add(key)
        if status != "PASS":
            issues.append([key, status])
            continue
        if len(row) != 5:
            issues.append([key, "missing_evidence"])
            continue
        path = (folder / row[4]).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():
            issues.append([key, "missing_or_external_file"])
            continue
        data = path.read_bytes()
        if not data.strip() or digest(data) != row[3]:
            issues.append([key, "invalid_evidence_digest"])
        elif required[key] == "screen":
            try:
                from PIL import Image
                from io import BytesIO
                with Image.open(BytesIO(data)) as im:
                    if im.format not in ("JPEG", "PNG") or min(im.size) < 2:
                        raise ValueError("expected PNG/JPEG screenshot")
                    im.load()
                    screens[key] = path
            except (ImportError, OSError, ValueError) as exc:
                issues.append([key, "image_unverified: " + str(exc)])
    issues.extend([key, "missing"] for key in sorted(required.keys() - seen))
    for key,(sha,filename) in baselines.items():
        from studio_media import compare
        if required.get(key)!="screen":
            raise ValueError("@BASE requires a matching screen AC")
        if key not in screens:
            continue
        baseline=Path(filename)
        if not baseline.is_absolute() or not baseline.is_file() or digest(baseline.read_bytes())!=sha:
            issues.append([key,"invalid_baseline"])
            continue
        if baseline.samefile(screens[key]):
            issues.append([key,"baseline_reused_as_observation"])
            continue
        info=compare(baseline,screens[key])
        comparisons[key]=info
        if info["review"]:
            issues.append([key,"visual_review_required"])
    return {"comparisons": comparisons, "required": len(required), "issues": issues, "evidence_complete": not issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "tree", "contract", "criteria"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_text(encoding="utf-8-sig"))
    result = Guard().check_result(args.project, contract)["result"]
    if contract["role"] != "verifier":
        raise ValueError("verifier required")
    criteria = args.criteria.read_bytes()
    if digest(criteria) != contract["pins"]["criteria"]:
        raise ValueError("criteria changed")
    head = subprocess.check_output(["git", "-C", str(args.tree), "rev-parse", "HEAD"],
                                   timeout=20, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).strip()
    if head != contract["pins"]["source"]:
        raise ValueError("wrong build HEAD")
    path = Path(result["path"])
    data = path.read_bytes()
    if digest(data) != result["sha256"]:
        raise ValueError("report changed")
    out = evaluate(criteria.decode("utf-8-sig"), data.decode("utf-8-sig"), path.parent)
    recorded = observation(args.project, contract, result, out)
    print(json.dumps(dict(out, recorded=recorded, source=head, product_verdict="not_evaluated"), ensure_ascii=False))
    return int(not out["evidence_complete"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (sqlite3.Error, GuardError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"blocked": str(error)}, ensure_ascii=False))
        sys.exit(2)
