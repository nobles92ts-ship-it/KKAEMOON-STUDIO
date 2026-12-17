# -*- coding: utf-8 -*-
"""KKAEMOON-STUDIO size gate: fails when the board or handoff grows too large again.

    python scripts/studio_size_gate.py <board md> [<HANDOFF md>]

rc 0 = pass · 1 = over the limit · 2 = file missing. The director runs it at the start and end of each batch.
When over the limit, move finished batches to cards\\board_<batch>_archived.md. Do not truncate.

"""
from __future__ import annotations

import sys
from pathlib import Path

BOARD_MAX = 40 * 1024
HANDOFF_MAX = 60 * 1024
#: The board's «Director:» line must sit within this many lines, where a session reads first
DIRECTOR_LINE_MAX = 12


def check_board(p: Path) -> list[str]:
    raw = p.read_bytes()
    bad = []
    if len(raw) > BOARD_MAX:
        bad.append(f"board {len(raw) // 1024}KB > {BOARD_MAX // 1024}KB — move finished batches to cards\\board_<batch>_archived.md")
    lines = raw.decode("utf-8", "replace").splitlines()
    at = next((i for i, l in enumerate(lines, 1) if l.startswith("> Director:")), None)
    if at is None:
        bad.append("board has no «> Director:» line")
    elif at > DIRECTOR_LINE_MAX:
        bad.append(f"board «> Director:» line is at line {at} > {DIRECTOR_LINE_MAX} — move it to the top")
    return bad


def check_handoff(p: Path) -> list[str]:
    n = p.stat().st_size
    if n > HANDOFF_MAX:
        return [f"HANDOFF {n // 1024}KB > {HANDOFF_MAX // 1024}KB — move past records to a history file"]
    return []


def main(argv: list[str]) -> int:
    if not 2 <= len(argv) <= 3:
        print(__doc__)
        return 2
    paths = [Path(a) for a in argv[1:]]
    for p in paths:
        if not p.is_file():
            print(f"missing: {p}")
            return 2
    bad = check_board(paths[0])
    if len(paths) > 1:
        bad += check_handoff(paths[1])
    for b in bad:
        print("over ·", b)
    if not bad:
        print("pass ·", " · ".join(f"{p.name} {p.stat().st_size // 1024}KB" for p in paths))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv))
