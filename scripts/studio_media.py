"""Read-only observations. A difference is a review request, never a verdict."""
import argparse
import json
import sys
from pathlib import Path
from collections import Counter


def compare(reference, actual, output=None, tolerance=12):
    from PIL import Image, ImageChops
    if not 0 <= tolerance < 255:
        raise ValueError("tolerance must be 0..254")
    with Image.open(reference) as a, Image.open(actual) as b:
        if a.size != b.size:
            return dict(review=True, reason="size", expected=a.size, actual=b.size)
        diff = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA"))
        r, g, blue, alpha = diff.split()
        peak = ImageChops.lighter(ImageChops.lighter(r, g), ImageChops.lighter(blue, alpha))
        mask = peak.point(lambda x: 255 if x > tolerance else 0)
        count = mask.histogram()[255]
        if output:
            overlay = b.convert("RGB")
            overlay.paste((255, 0, 120), mask=mask)
            with Path(output).open("xb") as f:
                overlay.save(f, "PNG")
        return dict(review=bool(count), changed=count, fraction=count/(a.width*a.height),
                    bbox=mask.getbbox(), tolerance=tolerance)


def analyze(path):
    flags = Counter()
    recent, spans, badges = [], [], []
    last, start, n, peak, previous = None, None, 0, 0, None
    closed = False
    summary = None
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line in stream:
            row = json.loads(line)
            if closed:
                raise ValueError("data after summary")
            if row.get("event") == "summary":
                if row.get("steps") != n:
                    raise ValueError("summary step mismatch")
                summary = {k:row.get(k) for k in ("status","video","forbidden_calls")}
                closed = True
                continue
            after = row["after"]
            step = row["step"]
            if type(step) is not int or not isinstance(after, dict) or not after.get("mode"):
                raise ValueError("invalid step or state")
            if previous is not None and previous+1 != step:
                flags["step_gap"] += 1
                recent.clear()
                start = None
            previous = step
            n += 1
            reason = str(row.get("stuck") or "").lower()
            if any(x in reason for x in ("timeout", "timed out", "no response", "ssh", "invalid verdict format")):
                flags["transport_or_model"] += 1
                start = None
                recent.clear()
                continue
            if reason:
                flags["runner_stuck"] += 1
            key = tuple(after.get(k) for k in ("mode","area","tile","place","objective","badge_count","dialogue","selection"))
            recent.append(key)
            recent = recent[-12:]
            if len(recent) == 12 and recent[0] != recent[1] and recent == recent[:2]*6:
                flags["alternating_windows"] += 1
            if start is None or last != key:
                start = step
            last = key
            length = step-start+1
            peak = max(peak, length)
            if length == 12:
                flags["stationary_runs"] += 1
                spans.append(start)
            badge = after.get("badge_count")
            if type(badge) is int and (not badges or badge > badges[-1][0]):
                badges.append((badge,step))
    if not n:
        raise ValueError("empty ledger")
    if not closed:
        flags["no_summary"] += 1
    intervals = [b[1]-a[1] for a,b in zip(badges,badges[1:])]
    spikes = [badges[i+1][0] for i,x in enumerate(intervals) if i and x >= max(20, 2*intervals[i-1])]
    return dict(summary=summary,steps=n, flags=dict(flags), longest_same_state=peak, stationary_starts=spans[:10],
                milestone_steps=badges, slower_milestones=spikes, review=bool(flags or spikes))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    screen = sub.add_parser("screen")
    screen.add_argument("reference")
    screen.add_argument("actual")
    screen.add_argument("--overlay")
    screen.add_argument("--tolerance", type=int, default=12)
    sub.add_parser("play").add_argument("ledger")
    args = parser.parse_args()
    try:
        out = analyze(args.ledger) if args.cmd=="play" else compare(args.reference,args.actual,args.overlay,args.tolerance)
        print(json.dumps(out))
        sys.exit(int(out["review"]))
    except (ImportError, OSError, KeyError, TypeError, AttributeError, ValueError) as e:
        print(json.dumps({"blocked":str(e)}))
        sys.exit(2)
