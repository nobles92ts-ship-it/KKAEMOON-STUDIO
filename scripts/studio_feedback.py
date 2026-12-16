"""Append-only local quality events. JSON output is data, never executable instructions."""
import argparse
import collections
import hashlib
import json
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from studio_guard import Guard, GuardError, default_runtime


def key(project):
    return os.path.normcase(str(Path(project).resolve()))


def connect():
    root = default_runtime()
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "quality_v2.sqlite3", timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS events(
        project TEXT, event TEXT, id TEXT, body TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(project,event,id))""")
    return db


def add(project, event, identity, body):
    data = json.dumps(body, sort_keys=True, ensure_ascii=False)
    args = (key(project), event, identity)
    with closing(connect()) as db, db:
        inserted = db.execute("INSERT OR IGNORE INTO events(project,event,id,body) VALUES(?,?,?,?)",
                              (*args,data)).rowcount
        if not inserted and db.execute("SELECT body FROM events WHERE project=? AND event=? AND id=?", args).fetchone()[0] != data:
            raise ValueError("event already exists with different evidence")
    return bool(inserted)


def observation(project, contract, result, out):
    # Repeated evaluations of the same evidence state count once.
    body = dict(actor=contract["actor"],card=contract["card"],source=contract["pins"]["source"],
                report=result["sha256"],required=out["required"],issues=out["issues"])
    token = hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
    return add(project,"verification",token,body)


def record(project, args):
    if not args.tag.strip() or not args.id.strip():
        raise ValueError("tag and id required")
    if args.cmd == "merge":
        c = json.loads(args.contract.read_text(encoding="utf-8-sig"))
        receipt = Guard().check_result(project,c)
        if c["role"]!="owner" or receipt["state"]!="finished":
            raise ValueError("finished owner required")
        import subprocess
        if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}",args.commit):
            raise ValueError("full merge commit required")
        subprocess.run(["git","-C",str(project),"merge-base","--is-ancestor",args.commit,"HEAD"],
                       check=True,timeout=15)
        body = dict(actor=c["actor"],card=c["card"],attempt=c["attempt"],revision=c["revision"],
                    report=receipt["result"]["sha256"],commit=args.commit,tag=args.tag)
        if args.id != c["card"]+"@"+args.commit:
            raise ValueError("merge id must be card@commit")
    else:
        with closing(connect()) as db:
            row = db.execute("SELECT body FROM events WHERE project=? AND event='merge' AND id=?",
                             (key(project),args.merge)).fetchone()
        if not row:
            raise ValueError("unknown integration")
        if not args.check.strip() or not args.evidence.is_file():
            raise ValueError("regression check and evidence required")
        data = args.evidence.read_bytes()
        if not data.strip():
            raise ValueError("empty evidence")
        body = dict(merge=args.merge, tag=args.tag, check=args.check, evidence=str(args.evidence.resolve()),
                    sha256=hashlib.sha256(data).hexdigest(),shared=args.shared)
    return dict(created=add(project,args.cmd,args.id,body),id=args.id)


def history(project):
    file = default_runtime() / "state.json"
    if not file.is_file():
        return None
    projects = json.loads(file.read_text(encoding="utf-8"))["projects"]
    entry = next((v for k,v in projects.items() if key(k)==key(project)), None)
    if entry is None:
        return None
    result = collections.defaultdict(collections.Counter)
    for task in entry["tasks"].values():
        c = task["contract"]
        if task["state"]!="finished" or c["role"]!="owner":
            continue
        actor=c["actor"].lower()
        group="codex" if actor.startswith("codex-") else "claude" if actor.startswith("claude-") else "unknown"
        stats=result[group]
        stats["finished"]+=1
        stats["attempt_gt_one"]+=c["attempt"]>1
        stats["without_report"]+="result" not in task
    return result


def review(project,tag=None):
    game = key(project)
    risks = collections.Counter()
    lessons, merged, affected, counters = [], {}, set(), collections.defaultdict(collections.Counter)
    with closing(connect()) as db:
        for p,event,identity,data in db.execute("SELECT project,event,id,body FROM events ORDER BY rowid DESC"):
            v=json.loads(data)
            if event=="defect" and (p==game or v["shared"]) and (not tag or v["tag"]==tag):
                lessons.append(dict(id=identity if p==game else "shared", tag=v["tag"],check=v["check"]))
            if p!=game:
                continue
            if event=="defect":
                affected.add(v["merge"])
            elif event=="merge" and (not tag or tag==v["tag"]):
                merged[identity]=v
            elif event=="verification" and not tag:
                for ac,reason in v["issues"]:
                    risks[reason.split(":")[0][:80]]+=1
                stats=counters[v["actor"]]
                stats["checks"]+=1
                stats["with_issues"]+=bool(v["issues"])
                stats["missing_ac"]+=sum(reason=="missing" for _,reason in v["issues"])
                stats["required_ac"]+=v["required"]
    for identity,v in merged.items():
        stats=counters[v["actor"]]
        stats["integrations"]+=1
        stats["retried"]+=v["attempt"]>1
        stats["affected"]+=identity in affected
    groups=collections.defaultdict(collections.Counter)
    for actor,stats in counters.items():
        name=actor.lower()
        family="codex" if name.startswith("codex-") else "claude" if name.startswith("claude-") else "unknown"
        groups[family].update(stats)
    for stats in groups.values():
        if stats["integrations"]:
            stats["affected_rate"]=stats["affected"]/stats["integrations"]
            stats["retry_rate"]=stats["retried"]/stats["integrations"]
    suggestion = "insufficient_comparable_data"
    if tag and all(groups.get(k,{}).get("integrations",0)>=20 for k in ("claude","codex")):
        def rank(k):
            return groups[k]["affected_rate"],groups[k]["retry_rate"]
        if rank("claude") != rank("codex"):
            suggestion = min(("claude","codex"),key=rank)
    return dict(observed_issue_counts=risks,history_all_tags=history(project),advisory=suggestion,actors=counters,providers=groups,lessons=lessons[:20],matching_lessons=len(lessons),
                integrations=len(merged),affected=len(affected.intersection(merged)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",type=Path,required=True)
    sub=parser.add_subparsers(dest="cmd",required=True)
    sub.add_parser("review").add_argument("--tag")
    for cmd in ("merge","defect"):
        p=sub.add_parser(cmd)
        p.add_argument("--id",required=True)
        p.add_argument("--tag",required=True)
        if cmd=="merge":
            p.add_argument("--commit",required=True)
            p.add_argument("--contract",type=Path,required=True)
        else:
            p.add_argument("--merge",required=True)
            p.add_argument("--check",required=True)
            p.add_argument("--evidence",type=Path,required=True)
            p.add_argument("--shared",action="store_true")
    args=parser.parse_args()
    if not args.project.is_dir():
        raise ValueError("project missing")
    result=review(args.project,args.tag) if args.cmd=="review" else record(args.project,args)
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    import subprocess
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (GuardError, OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(json.dumps({"blocked":str(exc)},ensure_ascii=False))
        sys.exit(2)
