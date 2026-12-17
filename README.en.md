# KKAEMOON-STUDIO · 깨문스튜디오

A game production system for a human lead and AI agents. One director owns each game's board, one owner implements each card, and a fresh verifier checks the integrated build against observable acceptance criteria.

[한국어 가이드](README.md) · [Operations manual (Korean)](OPERATIONS.md) · [Full development, QA, and CI/CD guide](docs/studio-review.en.md#full-cicd-from-development-to-release)

## Start here

Install Git and Python 3.10 or later. Pillow supports screenshot validation and visual comparison.

```sh
git clone https://github.com/nobles92ts-ship-it/KKAEMOON-STUDIO.git
cd KKAEMOON-STUDIO
python -m pip install -r requirements.txt
python -B examples/first_card.py
```

The example uses a temporary Git project to run an owner handoff, an independent verification contract, an evidence check and a regression ledger entry. It prints the resulting verdict data as JSON.

1. Copy the [board](templates/board.md) and [card](templates/card.md) templates to your game project. Adopt the workflow at a batch boundary with no active work to take over.
2. Give the director your repository, run commands and one small feature. Write a checkable acceptance criterion before dispatch.
3. Use the [contract template](templates/dispatch.json). A director reserves it with `studio_guard.py`, launches a worker only on `created: true`, and asks the worker to acknowledge it before starting.
4. The owner implements in a separate Git worktree, tests, and submits. The director checks the submission, integrates it and opens a new verifier contract pinned to the integrated commit. The verifier runs the checks and reports observations with evidence.
5. The director reviews the product verdict and closes the card. Record subsequent defects as regression checks. For releases, promote Dev → Stg → Live Mirror → Live with an explicit human approval for the public release.

Default routing uses Claude Opus 5.5 for the director, Codex gpt-6.2-sol as the build owner (Claude Opus only when needed; art goes from a Claude draft to Codex), a fresh Claude Opus session for visual verification, a separate Codex session for headless verification, and Gemini for public reference research. Use equivalent roles with your available providers. Start with one owner and increase concurrency only within the available file and machine resource limits.

The tools handle one machine's reservation ledger, artifact integrity, screenshot and play-log review, and regression records. Use your agent tools for dispatch and your project's runner for builds and tests.

## The system at a glance

The pipeline and the AI on each step. The bottom row is the hotfix path.

[![Pipeline × AI roles](docs/studio-pipeline-en.png)](docs/studio-pipeline-en.png)

The same flow split by role. The label on each arrow is what gets handed to the next role.

[![System flow by role](docs/studio-system-en.png)](docs/studio-system-en.png)

[See who does what at each stage](docs/pipeline-steps.en.md)

## Pixling case study

[![See Pixling’s workflow and the studio system review](docs/pixling-flow-en.png)](docs/studio-review.en.md)

[See Pixling’s workflow and the studio system review](docs/studio-review.en.md)
