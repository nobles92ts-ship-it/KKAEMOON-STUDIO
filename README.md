# KKAEMOON-STUDIO · 깨문스튜디오

한 사람이 방향을 정하고 여러 AI 에이전트와 게임을 만드는 운영 시스템입니다. 게임마다 디렉터 한 명이 보드를 관리합니다. 기능 오너가 카드 한 장을 끝까지 구현하고, 별도 검증 세션이 통합판에서 합격 조건과 증거를 대조합니다.

[English guide](README.en.md) · [운영 매뉴얼](OPERATIONS.md) · [전체 개발·QA·CI/CD 가이드](docs/studio-review.ko.md#전체-cicd-개발에서-공개까지)

## 시작하기

Git과 Python 3.10 이상이 필요합니다. 이미지 비교와 스크린샷 검증에는 Pillow가 필요합니다. 콘솔에서 `python3`으로 실행하는 환경에서는 아래의 `python`을 바꿔 쓰세요.

```sh
git clone https://github.com/nobles92ts-ship-it/KKAEMOON-STUDIO.git
cd KKAEMOON-STUDIO
python -m pip install -r requirements.txt
python -B examples/first_card.py
```

예제는 임시 Git 프로젝트에서 오너 예약·제출, 별도 검증 계약, 증거 대조, 회귀 기록까지 실행합니다. 성공하면 최종 JSON에 `evidence_complete: true`와 예제 검증 결과가 표시됩니다.

1. 게임 저장소에 [보드](templates/board.md)와 [카드](templates/card.md)를 복사합니다. 기존 프로젝트는 활성 작업을 끝낸 뒤 첫 묶음을 시작합니다.
2. 디렉터에게 저장소 위치, 게임 실행법, 보드와 운영 매뉴얼을 전달합니다. 디렉터는 첫 카드의 관찰 가능한 합격 조건을 적고 오너를 배정합니다.
3. [계약 양식](templates/dispatch.json)과 매뉴얼에 따라 예약하고, 작업을 별도 Git 작업 사본에 받습니다. 통합한 뒤 새 검증 세션을 열고 실제 게임을 켜거나 시험을 실행합니다.
4. 근거를 확인한 디렉터가 카드를 닫습니다. 첫 묶음에서는 작은 기능 하나로 이 순서를 끝까지 진행해 보세요.

## 기본 배정

| 역할 | 기본 배정 | 책임 |
|---|---|---|
| 디렉터 | Claude Opus 5.5 | 게임당 한 세션. 요청, 보드, 카드, 합격 조건, 통합, 보고 |
| 기능 오너 | Codex gpt-6.2-sol (필요할 때만 Claude Opus). 아트는 Claude 초안 → Codex 마무리 | 카드 한 장의 설계 세부, 구현, 시험, 제출 |
| 검증관 | 화면은 새 Claude Opus 세션, 창 없는 시험은 별도 Codex 세션 | 통합판을 실행하고 근거별 판정 제출 |
| 공개 레퍼런스 조사 | Gemini | 출처와 장면 시점 제출. 적용 여부는 디렉터 판단 |
| 제품 책임자 | 사람 | 방향, 취향, 밸런스와 공개 배포 승인 |

사용 가능한 에이전트에서 역할을 배정할 수 있습니다. 오너와 검증 세션은 분리합니다. 실행 도구는 같은 PC에서 계약·파일 범위·자원·증거를 관리하며, 메시지 전달과 게임 빌드·실행은 팀의 에이전트 도구와 러너를 사용합니다.

## 시스템 한눈에 보기

개발 파이프라인과 단계별 담당 AI입니다. 맨 아래 줄은 긴급 수정 경로입니다.

[![개발 파이프라인 × 담당 AI](docs/studio-pipeline-ko.png)](docs/studio-pipeline-ko.png)

같은 흐름을 담당별로 나누면 이렇습니다. 화살표 위 글자가 다음 담당에게 넘기는 결과물입니다.

[![담당별 시스템 흐름](docs/studio-system-ko.png)](docs/studio-system-ko.png)

[단계별로 누가 무엇을 하는지 보기](docs/pipeline-steps.ko.md)

## 깨알 운영 사례

[![깨알 운영 흐름과 시스템 점검 보기](docs/pixling-flow-ko.png)](docs/studio-review.ko.md)

[깨알 운영 흐름과 시스템 점검 보기](docs/studio-review.ko.md)
