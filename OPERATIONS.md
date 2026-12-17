# KKAEMOON-STUDIO operations manual

| Scope | Owner | Records |
|---|---|---|
| Game production and release | One director per game | Board, cards, Git, verification evidence, local ledger |

## Running a batch

1. The director records the original request on the board and writes one card per feature. Each card states, with `@AC`, which result must appear for which input. The director looks up earlier defects with `studio_feedback.py --project <game> review --tag <feature>` and adds the related regression criteria.
2. Each card gets one owner and a defined set of files and functions to change. Codex is the default owner. A Claude owner takes the card when screen work is needed or after two product failures. The recommended concurrency limit is 4 Claude + 4 Codex. Overlapping changes are given an order. Visual work goes from a Claude draft to Codex production to review. Art deliveries land in a separate staging output path, and the director integrates them. Gemini research results are re-checked against their sources or timestamps.
3. The director creates a Git worktree and pins the starting commit, assets and acceptance criteria in the contract. The owner implements within that scope, runs narrow tests, then submits the change commit, the run results and any open issues.
4. The director compares the submission with the scope and builds an integration candidate. The director pins the candidate commit and issues a new verification contract. Headless checks and screen checks can be split into separate verification cards.
5. The verifier compares expected and actual results. Screen verdicts keep the real render and capture; run verdicts keep a log with the command, exit code and observations. A mismatch is recorded as RED; a check that could not run is recorded as NOT_RUN with the reason. The director records gaps and failures on the board so the next attempt checks them.
6. Once the evidence and an independent verification pass are confirmed, the director merges to the mainline and closes the card. The board holds only the current batch; past batches are kept in a separate file. Run `python scripts/studio_size_gate.py <board.md> [<handoff.md>]` at the start and end of each batch.

## Local guard and contracts

All agents on the team use the same ledger on one PC. The default location is `.kkaemoon-studio/coordination` in the user's home folder. If you need another location, every participant sets the same `KKAEMOON_STUDIO_RUNTIME_DIR`. Do not replicate a live ledger to another PC.

In the commands below, `G` means `python scripts/studio_guard.py`. Add `--project <canonical game folder>` to each command. Use the same canonical path even when there are several worktrees.

| Step | Command and arguments | What to check |
|---|---|---|
| Register | `G init --director <ID>` | Record the returned epoch on the board and in contracts |
| Reserve | `G reserve --director <ID> --contract <JSON>` | Launch the worker once, and only when `created: true` |
| Acknowledge | `G ack --contract <JSON>` | The assignee checks the actual commit, card and scope before running |
| Acquire | `G acquire --contract <JSON> --resources cpu-test` | Take screen, CPU, performance and render resources just before use |
| Release | `G release --contract <JSON> --resources cpu-test --stopped` | Confirm the run has actually stopped |
| Submit | `G submit --contract <JSON> --result-file <result MD>` | Keep each version at the reserved path inside the project |
| Check result | `G check-result --contract <JSON>` | Verify the submission receipt and file integrity |
| Finish | `G finish --director <ID> --contract <JSON> --stopped --reason <reason>` | The director confirms the work has ended and releases remaining resources |
| Status / handover | `G status`, `G handover --director <ID> --epoch <current epoch> --new-director <ID>` | After all work has stopped, record the new epoch on the board |

In the contract, `pins.source` holds the full Git commit ID, `pins.criteria` the SHA-256 of the criteria file, and `pins.assets` the SHA-256 of the asset manifest, or `none` when there are no assets. Write files and functions as paths relative to the project, and reserve the result path as well. A verification contract is issued fresh with `role: verifier` and its own result path. Raise the attempt when the same requirement is reworked, and raise the revision when the acceptance criteria change. On a duplicate call or an unknown state, check the existing work first.

The guard only sees registered work and resources. The director confirms delivery and acknowledgement, the game's actual worktree, and process termination. Even after submission and resource release, the product verdict stays as a separate state on the board.

## Evidence and regression records

```sh
python scripts/studio_acceptance.py --project <game> --tree <verified-tree> --contract <verifier-JSON> --criteria <criteria-MD>
python scripts/studio_media.py screen <approved-PNG> <current-PNG> --overlay <diff-PNG>
python scripts/studio_media.py play <run-JSONL>
python scripts/studio_feedback.py --project <game> merge --contract <owner-JSON> --commit <merge-commit> --id <merge-ID> --tag <feature>
python scripts/studio_feedback.py --project <game> defect --merge <merge-ID> --id <defect-ID> --tag <feature> --check <repro-input-and-expected-state> --evidence <evidence-file>
python scripts/studio_feedback.py --project <game> review --tag <feature>
```

- A PASS on `@OBS` lists the evidence's SHA-256 and its file path relative to the report. The tool checks the criteria file, Git HEAD and submission hashes, and reports anything missing. The verifier judges the evidence content and the actual behavior.
- A screen that must stay the same can be pinned with the approved PNG's hash and absolute path as `@BASE <AC-ID> <sha256> <path>`. Compare at the same resolution, save, language and game state. The verifier reviews any difference.
- Play-log analysis flags repeated states and slow stretches for review. For the input format, see the synthetic records in `scripts/studio_media.py` and `scripts/tests/test_quality_loop.py`.
- Record each merge, then link later reproduced defects and their evidence to that merge. On the next card, query the same feature tag and carry the results forward as regression ACs.

## Release flow

The [full development, QA, branching and release guide](docs/studio-review.en.md#full-cicd-from-development-to-release) walks through each step and its transition conditions with a save-feature example.

| Environment | Build in use | Decision for the next step |
|---|---|---|
| Dev | `main` and owner worktrees | Implementation, narrow tests, integration check |
| Stg | Pinned milestone branch `ms/<version>` | Check the source run and the real build separately |
| Live Mirror | Release candidate with isolated data | Install, update, save continuity, final pre-release check, hotfix reproduction |
| Live | The public build players received | Monitor early errors and reports |

Testing runs in this order: **preparation → QA feature tests → release candidate regression → exploration while awaiting store review → update check**. During preparation the verifier reads the design and test criteria, and the owner automates the basic tests. In Stg, the source run is verified before the build is made, and every required basic-behavior check on the build must pass before moving on to design-data checks. Failures, checks that did not run and missing evidence do not count as passes. Store submission after the mirror passes, and the final public release, are human decisions. Problems found in Live are reproduced in the isolated mirror.

## Testing the tools

```sh
python -B -m unittest discover -s scripts/tests -v
python -B examples/first_card.py
```

The first command checks the isolated ledger for duplicate reservations, permission, scope and resource conflicts, result integrity, screen and play-log analysis, and regression records. The second runs a small synthetic project to confirm the CLI works end to end.
