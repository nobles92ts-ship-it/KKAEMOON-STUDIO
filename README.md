# KKAEMOON-STUDIO

A game production system for a human lead and AI agents. One director owns each game's board, one owner implements each card, and a fresh verifier checks the integrated build against observable acceptance criteria and evidence.

[Operations manual](OPERATIONS.md) · [Full development, QA, and CI/CD guide](docs/studio-review.en.md#full-cicd-from-development-to-release)

## Start here

Install Git and Python 3.10 or later. Pillow supports screenshot validation and visual comparison. If your console runs Python as `python3`, use that in place of `python` below.

```sh
git clone https://github.com/nobles92ts-ship-it/KKAEMOON-STUDIO.git
cd KKAEMOON-STUDIO
python -m pip install -r requirements.txt
python -B examples/first_card.py
```

The example uses a temporary Git project to run an owner handoff, an independent verification contract, an evidence check and a regression ledger entry. On success, the final JSON shows `evidence_complete: true` and the example verdict.

1. Copy the [board](templates/board.md) and [card](templates/card.md) templates to your game project. Adopt the workflow at a batch boundary with no active work to take over.
2. Give the director your repository, run commands, the board and the operations manual. The director writes an observable acceptance criterion for the first card and assigns an owner.
3. Use the [contract template](templates/dispatch.json). A director reserves it with `studio_guard.py`, launches a worker only on `created: true`, and asks the worker to acknowledge it before starting.
4. The owner implements in a separate Git worktree, tests, and submits. The director checks the submission, integrates it and opens a new verifier contract pinned to the integrated commit. The verifier runs the game or the tests and reports observations with evidence.
5. The director reviews the product verdict and closes the card. Record subsequent defects as regression checks. For releases, promote Dev → Stg → Live Mirror → Live with an explicit human approval for the public release. Run your first batch end to end with one small feature.

## Default roles

| Role | Default assignment | Responsibility |
|---|---|---|
| Director | Claude Opus 5.5 | One session per game. Request, board, cards, acceptance criteria, integration, report |
| Feature owner | Codex gpt-6.2-sol (Claude Opus only when needed). Art goes from a Claude draft to Codex | Design details, implementation, tests and submission for one card |
| Verifier | A fresh Claude Opus session for screen checks, a separate Codex session for headless tests | Runs the integrated build and submits a verdict for each piece of evidence |
| Public reference research | Gemini | Submits sources and timestamps. The director decides whether to use them |
| Product lead | Human | Direction, taste, balance and approval of public releases |

Use equivalent roles with your available providers. Keep owner and verifier sessions separate. Start with one owner and increase concurrency only within the available file and machine resource limits.

The tools handle one machine's reservation ledger, file scopes, resources, artifact integrity, screenshot and play-log review, and regression records. Use your agent tools for dispatch and your project's runner for builds and tests.

## The system at a glance

The pipeline and the AI on each step. The bottom row is the hotfix path.

[![Pipeline × AI roles](docs/studio-pipeline-en.png)](docs/studio-pipeline-en.png)

The same flow split by role. The label on each arrow is what gets handed to the next role.

[![System flow by role](docs/studio-system-en.png)](docs/studio-system-en.png)

[See who does what at each stage](docs/pipeline-steps.en.md)

## Pixling case study

[![See Pixling’s workflow and the studio system review](docs/pixling-flow-en.png)](docs/studio-review.en.md)

[See Pixling’s workflow and the studio system review](docs/studio-review.en.md)
