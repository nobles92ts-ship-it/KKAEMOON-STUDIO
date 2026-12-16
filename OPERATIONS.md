# 깨문스튜디오 운영 매뉴얼

| 적용 범위 | 담당 | 운영 기록 |
|---|---|---|
| 게임 제작과 출시 | 게임당 디렉터 한 명 | 보드, 카드, Git, 검증 증거, 로컬 장부 |

## 한 묶음 운영하기

1. 디렉터는 요청 원문을 보드에 남기고 기능마다 카드 한 장을 만듭니다. 어떤 입력에서 어떤 결과가 보여야 하는지 `@AC`로 적습니다. 이전 결함을 `studio_feedback.py --project <게임> review --tag <기능>`으로 찾아 관련 회귀 기준을 추가합니다.
2. 카드마다 오너 한 명과 고칠 파일·함수를 정합니다. Codex가 기본 오너이며 화면 처리가 필요하거나 두 차례 제품 실패가 났을 때 Claude 오너에게 맡깁니다. 권장 동시 상한은 Claude 4 + Codex 4입니다. 서로 겹치는 변경은 순서를 정합니다. 시각 작업은 Claude 초안, Codex 제작, 검수 순으로 진행합니다. 아트 납품은 별도 staging 출력 경로에 받고 디렉터가 통합합니다. Gemini 조사 결과는 출처나 타임스탬프로 다시 확인합니다.
3. 디렉터는 Git 작업 사본을 만들고 시작 커밋·자산·합격 조건을 계약에 고정합니다. 오너는 자기 범위를 구현하고 좁은 시험을 실행한 뒤 변경 커밋, 실행 결과, 남은 문제를 제출합니다.
4. 디렉터는 범위와 제출물을 대조하고 통합 후보를 만듭니다. 후보 커밋을 고정해 새 검증 계약을 발행합니다. 창 없는 검사와 화면 검사는 서로 다른 검증 카드로 나눌 수 있습니다.
5. 검증관은 기대 결과와 실제 결과를 비교합니다. 화면 판정에는 실제 렌더와 캡처, 실행 판정에는 명령·종료 코드·관찰을 담은 로그를 보존합니다. 틀리면 RED, 실행하지 못하면 NOT_RUN과 이유를 기록합니다. 디렉터는 누락이나 실패를 보드에 남겨 후속 시도에서 확인합니다.
6. 근거와 독립 검증 통과를 확인한 디렉터가 본선에 반영하고 카드를 닫습니다. 보드에는 현재 묶음만 유지하고 지난 묶음은 별도 파일에 보존합니다. 시작과 마무리에 `python scripts/studio_size_gate.py <board.md> [<handoff.md>]`를 실행합니다.

## 로컬 가드와 계약

팀의 모든 에이전트가 한 PC에서 같은 장부를 사용합니다. 기본은 사용자 홈의 `.kkaemoon-studio/coordination`이며, 별도 위치가 필요하면 모든 참여자가 같은 `KKAEMOON_STUDIO_RUNTIME_DIR`을 설정합니다. 실행 중인 장부는 다른 PC로 복제하지 않습니다.

아래 명령에서 `G`는 `python scripts/studio_guard.py`를 뜻합니다. 각 명령에 `--project <정본 게임 폴더>`를 붙입니다. 작업 사본이 여러 개여도 동일한 정본 경로를 씁니다.

| 순서 | 명령과 인자 | 확인할 것 |
|---|---|---|
| 등록 | `G init --director <ID>` | 반환된 epoch를 보드와 계약에 기록 |
| 예약 | `G reserve --director <ID> --contract <JSON>` | `created: true`일 때만 작업자를 한 번 호출 |
| 수신 | `G ack --contract <JSON>` | 담당자는 실제 커밋·카드·범위를 대조한 뒤 실행 |
| 자원 | `G acquire --contract <JSON> --resources cpu-test` | 화면·CPU·성능·렌더는 사용 직전에 점유 |
| 반환 | `G release --contract <JSON> --resources cpu-test --stopped` | 해당 실행의 실제 종료 확인 |
| 제출 | `G submit --contract <JSON> --result-file <결과 MD>` | 프로젝트 안의 예약된 경로에 버전별로 보존 |
| 제출 확인 | `G check-result --contract <JSON>` | 제출 영수증과 파일 무결성 확인 |
| 종료 | `G finish --director <ID> --contract <JSON> --stopped --reason <근거>` | 디렉터가 실제 작업 종료를 확인하고 남은 자원 반환 |
| 상태·인계 | `G status`, `G handover --director <ID> --epoch <현재 epoch> --new-director <ID>` | 모든 작업 종료 뒤 새 epoch를 보드에 반영 |

계약의 `pins.source`에는 전체 Git 커밋 ID, `pins.criteria`에는 기준 파일의 SHA-256, `pins.assets`에는 자산 manifest SHA-256 또는 자산이 없을 때 `none`을 씁니다. 파일이나 함수는 프로젝트 기준 상대 경로로 쓰고 결과 경로도 예약합니다. 검증 계약은 `role: verifier`와 자체 결과 경로로 새로 발행합니다. 같은 요구를 재작업하면 attempt를 높이고 합격 조건이 바뀌면 revision을 높입니다. 중복 호출이나 상태 불명 시 기존 작업부터 확인합니다.

가드는 등록된 작업과 자원만 봅니다. 디렉터는 전달과 수신, 게임의 실제 작업 사본, 프로세스 종료를 확인합니다. 제출과 자원 반환 뒤에도 제품 판정은 보드의 별도 상태로 남깁니다.

## 증거와 회귀 기록

```sh
python scripts/studio_acceptance.py --project <게임> --tree <검증판> --contract <검증-JSON> --criteria <기준-MD>
python scripts/studio_media.py screen <승인-PNG> <현재-PNG> --overlay <차이-PNG>
python scripts/studio_media.py play <주행-JSONL>
python scripts/studio_feedback.py --project <게임> merge --contract <오너-JSON> --commit <반영-커밋> --id <통합-ID> --tag <기능>
python scripts/studio_feedback.py --project <게임> defect --merge <통합-ID> --id <결함-ID> --tag <기능> --check <재현-입력과-기대-상태> --evidence <증거-파일>
python scripts/studio_feedback.py --project <게임> review --tag <기능>
```

- `@OBS`의 PASS에는 증거의 SHA-256과 보고서 기준 상대 파일 경로를 적습니다. 도구는 기준 파일·Git HEAD·제출물 해시와 누락을 대조합니다. 검증관은 증거 내용과 실제 동작을 판정합니다.
- 유지해야 할 화면에는 승인된 PNG의 해시와 절대 경로를 `@BASE <AC-ID> <sha256> <path>`로 고정할 수 있습니다. 동일한 해상도, 세이브, 언어, 게임 상태에서 비교합니다. 차이가 나오면 검증관이 확인합니다.
- 주행 분석은 반복 상태와 지연 구간의 검토 신호를 찾습니다. 입력 형식은 `scripts/studio_media.py`와 `scripts/tests/test_quality_loop.py`의 합성 기록을 참고합니다.
- 통합을 기록하고, 이후 재현된 결함과 관찰 근거를 해당 통합에 연결합니다. 다음 카드에서 같은 기능 태그를 조회해 회귀 AC로 가져옵니다.

## 출시 흐름

[개발·QA·브랜치·배포 전체 가이드](docs/studio-review.ko.md#전체-cicd-개발에서-공개까지)에서 저장 기능 예제로 각 단계와 전환 조건을 볼 수 있습니다.

| 환경 | 사용하는 판 | 다음 단계 판단 |
|---|---|---|
| Dev | `main` 및 오너 작업 사본 | 구현과 좁은 시험, 통합 확인 |
| Stg | 고정 마일스톤 브랜치 `ms/<version>` | 소스 실행과 실제 빌드를 각각 확인 |
| Live Mirror | 출시 후보와 격리 데이터 | 설치·업데이트·저장 이어가기, 출시 직전 점검, 핫픽스 재현 |
| Live | 사용자가 받은 공개 빌드 | 초기 오류와 제보 모니터링 |

시험은 **사전 준비 → QA 기능 시험 → 출시 후보 회귀 → 심사 대기 중 탐색 → 업데이트 점검** 순서입니다. 사전 준비에서 검증관이 기획·시험 기준을 읽고 오너가 기본 시험을 자동화합니다. Stg에서는 소스 실행을 검증한 뒤 빌드를 만들고, 빌드의 필수 기본 동작 검사 항목 전체가 통과해야 기획 데이터 검사로 넘어갑니다. 실패·미실행·증거 누락은 통과 수에 넣지 않습니다. 미러를 통과한 스토어 제출과 최종 공개는 사람 결정입니다. Live에서 생긴 문제는 격리된 미러에서 재현합니다.

## 도구 검증

```sh
python -B -m unittest discover -s scripts/tests -v
python -B examples/first_card.py
```

첫 명령은 격리 장부의 중복 예약, 권한·범위·자원 충돌, 결과 무결성, 화면·주행 분석과 회귀 기록을 검사합니다. 두 번째는 작은 합성 프로젝트를 통해 CLI 연결을 확인합니다.
