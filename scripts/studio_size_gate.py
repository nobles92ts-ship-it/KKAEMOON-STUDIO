# -*- coding: utf-8 -*-
"""문스튜디오 크기 게이트 — 보드 · 핸드오프가 다시 불어나면 운다.

    python scripts/studio_size_gate.py <보드 md> [<HANDOFF md>]

rc 0 = 통과 · 1 = 넘음 · 2 = 파일 없음. 디렉터가 묶음 시작과 마무리에 실행한다.
넘으면 끝난 묶음을 cards\\보드_<묶음>_접음.md 로 옮긴다. 자르지 않는다.

"""
from __future__ import annotations

import sys
from pathlib import Path

BOARD_MAX = 40 * 1024
HANDOFF_MAX = 60 * 1024
#: 보드 «디렉터:» 줄이 이 줄 안에 있어야 한다 — 세션이 처음 읽는 자리
DIRECTOR_LINE_MAX = 12


def check_board(p: Path) -> list[str]:
    raw = p.read_bytes()
    bad = []
    if len(raw) > BOARD_MAX:
        bad.append(f"보드 {len(raw) // 1024}KB > {BOARD_MAX // 1024}KB — 끝난 묶음을 cards\\보드_<묶음>_접음.md 로")
    lines = raw.decode("utf-8", "replace").splitlines()
    at = next((i for i, l in enumerate(lines, 1) if l.startswith("> 디렉터:")), None)
    if at is None:
        bad.append("보드 «> 디렉터:» 줄이 없다")
    elif at > DIRECTOR_LINE_MAX:
        bad.append(f"보드 «> 디렉터:» 줄이 {at}번째 > {DIRECTOR_LINE_MAX} — 맨 위로")
    return bad


def check_handoff(p: Path) -> list[str]:
    n = p.stat().st_size
    if n > HANDOFF_MAX:
        return [f"HANDOFF {n // 1024}KB > {HANDOFF_MAX // 1024}KB — 지난 기록은 역사 파일로"]
    return []


def main(argv: list[str]) -> int:
    if not 2 <= len(argv) <= 3:
        print(__doc__)
        return 2
    paths = [Path(a) for a in argv[1:]]
    for p in paths:
        if not p.is_file():
            print(f"없음: {p}")
            return 2
    bad = check_board(paths[0])
    if len(paths) > 1:
        bad += check_handoff(paths[1])
    for b in bad:
        print("넘음 ·", b)
    if not bad:
        print("통과 ·", " · ".join(f"{p.name} {p.stat().st_size // 1024}KB" for p in paths))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv))
