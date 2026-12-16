# Pixling and the KKAEMOON-STUDIO system review

Pixling shows how an AI feature owner, an independent verifier, and a person playing the game hand work to one another. On December 14, the studio review compared real submissions, dispatch records, and play evidence. It tightened the checks that catch missing observations and changed reports before an item moves forward.

[Pixling game page](https://aitryed.com/en/built/moon-studio/pixling/) · [한국어](studio-review.ko.md)

## Pixling at a glance

[![Pixling's six steps: write a card, implement and self-test, review video and play, verify independently, integrate and check the build, publish and record defects. Each arrow gives the condition for moving forward.](pixling-flow-en.png)](pixling-flow-en.png)

## What each stage checks

<details>
<summary>Write the card and assign an owner</summary>

The director keeps the original request on the board and assigns one owner to one feature card. The card pins a starting commit, edit scope, observable acceptance criteria, and a dedicated report path. The director adds a regression criterion when an earlier defect applies. The default studio roles use Claude for direction and independent visual verification, and Codex for implementation and separate headless checks.

</details>

<details>
<summary>Implement, self-test, and submit</summary>

The owner works in a separate Git worktree and runs focused tests. The director uses the guard to reserve one dispatch per card and sequences changes with overlapping scopes. A submission receipt pins the target and report hash. The owner submits the change and run evidence. The verifier records the criterion-by-criterion result on the candidate.

</details>

<details>
<summary>Human review and independent QA in Pixling</summary>

During a batch the team runs focused headless checks. At the end of a batch the creator reviews video and then plays the candidate. Independent QA follows this human review. A separate verifier runs the candidate to check changed behavior, smoke checks, and relevant screenshots. Reports record passes, failures, and checks that could not run, with evidence for each. Smoke checks include launching, creature creation, and the changed screen.

</details>

<details>
<summary>Check the build, approve release, and track reports</summary>

The director integrates the verified candidate and checks the actual build's version, bundle fingerprint, and core behavior. A person authorizes public release. Reproduced defects are linked to their commits and evidence. If a save slot disappears after an update, for example, the next save card can require an upgrade check that preserves the slot name and progress.

</details>

## What changed after the system review

| Problem observed | Change made |
| --- | --- |
| A submission could use a different report path or change after submission | Pin the reserved result path and hash, and recheck them at integration |
| A report could skip criteria or test another build | Link criterion IDs to observations and verify the criteria file, candidate commit and evidence hashes |
| A screen check could attach an unreadable file or overlook a failed play recording | Validate image files and cross-check the play summary, step count, and actual video stream |
| Old and current Pixling ledger locations could be counted under the same name | Retain each set of records and calculate figures against the correct time window |
| A confirmed defect could fail to reach the next card | Link the integration commit to reproducible evidence and retrieve it by feature tag |

The audit compared **474 submissions across five active work paths**. Every report existed and three differed from their recorded hashes. Nine also had exact-path mismatches, which may overlap with the hash findings. These are studio-wide figures. The Pixling ledger comparison considered 717 historical records and nine records at the new path independently. These are workflow records.

The follow-up quality review analyzed 2,198 steps across seven story-play logs. One complete run contained 11 instances of the same state lasting at least 12 steps. These signals may include dialogue and animation, so the verifier reviews the affected segments. The team also exercised 640 state transitions in isolated ledgers across eight seeds, including repeated dispatch, retries, termination, and handover. These checks describe the scope of the review. The long-term change in defect rate remains unmeasured.

## Release branches for subsequent games

[![Dev continues work on main, with selected fixes cherry-picked into the Stg milestone branch. The candidate enters Live Mirror after all required smoke checks pass. A mirror pass and human approval are required for Live.](studio-branches-en.png)](studio-branches-en.png)

Pixling follows the batch procedure above. Subsequent games use Dev → Stg → Live Mirror → Live. The director pins the milestone branch while development continues on `main`. Fixes go to `main` first, then selected commits are cherry-picked into the milestone. Staging verifies the source run and the actual build, including a full pass of required smoke checks, regression checks, installation, and updates. The release candidate runs with isolated data in Live Mirror before human release approval. Urgent reports from Live are reproduced and checked with a patched candidate in the mirror.

## Try it on your project

The public kit ships the card, dispatch, evidence, and regression workflow with runnable tools and an example. Copy the board and card templates and start with one criterion you can observe in your game. [Operations manual](../OPERATIONS.md) · [First-card guide](../README.en.md#start-here) · [Pixling public releases](https://github.com/nobles92ts-ship-it/pixling-download/releases)
