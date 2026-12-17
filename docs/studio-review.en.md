# Pixling and the KKAEMOON-STUDIO system review

Pixling shows how an AI feature owner, an independent verifier, and a person playing the game hand work to one another. On December 14, the studio review compared real submissions, dispatch records, and play evidence. It tightened the checks that catch missing observations and changed reports before an item moves forward.

[Pixling game page](https://aitryed.com/en/built/moon-studio/pixling/) · [한국어](studio-review.ko.md)

[Jump to the full development, QA, and release flow](#full-cicd-from-development-to-release)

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

## Full CI/CD: from development to release

[![In Trunk, a plan review and a per-card loop of build, integration and independent verification lead to a merge to main. Branch runs feature QA and a release candidate regression. Mirror checks the same candidate before store submission and a pre-launch check, then it goes Live. The bottom row is the hotfix path. Colours show who handles each step.](studio-pipeline-en.png)](studio-pipeline-en.png)

[![Dev continues work on main, with selected fixes cherry-picked into the Stg milestone branch. The candidate passes the required BVT and regression checks before Live Mirror. Mirror checks, approval, and store-package verification precede release.](studio-branches-en.png)](studio-branches-en.png)

The original Pixling uses the batch process above. Below is the **shared development, QA, and release process for new games**, documented in the studio system review. Pinning the release candidate lets the team develop the next version while QA checks the current one.

**At a glance.** Design and plan tests → implement and verify in Dev → run functional QA, pass 100% of the build BVT, and check the release candidate in Stg → verify in Live Mirror and approve submission → store review and local exploration → verify the store package and release → feed reports into future cards or hotfixes.

CI (continuous integration) is the practice of combining and testing changes frequently. CD (continuous delivery) takes a verified build through the mirror and store on its way to players.

### The four environments

- **Dev is where features are built.** Owners work in separate branches and worktrees and run fast automated checks. `main` is the shared development branch.
- **Stg is where the upcoming release is tested.** At milestone kickoff, branch from a known `main` commit into a release branch such as `ms/0.1.0`. Internal QA uses a specific commit on that branch.
- **Live Mirror is where release is rehearsed.** Run the same release candidate that passed Stg. Use isolated save copies for offline games or a separate server and a copy of the data for server-backed games. Reproduce urgent reports here after release.
- **Live is the copy players use.** Before opening the release, check the package obtained from the store. After release, watch for errors and player reports.

### CI from design to a verified build

1. **Prepare the work.** The director records the request on the board and breaks it into cards. Before implementation, the verifier reads the design, raises questions, and drafts test cases and debug-tool needs. For a request to show the save-slot name, an acceptance criterion (AC) might be “After renaming a slot, saving, and restarting, the same slot shows the new name and retains the existing progress.” Include a reproduction case for any related past defect.
2. **Implement and verify independently.** The director pins the starting commit, work scope, and result path. One owner per card implements in a separate worktree and runs focused tests and automated essentials before committing. The director checks the result path and hash, assembles an integration candidate, and asks a separate verifier to record pass, failure, or skipped status with evidence for each criterion on that commit. Product defects return to the owner with reproduction steps. Independently verified changes can go into the development branch.
3. **Test the QA build.** On Stg, run the source version and check every item in the release. Once Critical through Normal fixes have been verified, run the build verification tests (BVT) from source. Build after those tests pass, then run the BVT again on the actual package. All applicable BVT items must pass before testing design data such as tables, values, and text.

**How to count the BVT pass rate.** Cover startup, a new game, save and resume, one core gameplay loop, and exit. If 1 of 6 items has a documented reason to be not applicable, the denominator is 5. Four passes and 1 skipped test give 80%. Five passes give 100%. Failures, skipped tests, and missing evidence block the candidate until the issue is addressed and the check repeated.

### Fixing the release branch while development continues

1. At milestone kickoff, branch `ms/0.1.0` from the chosen commit and record the test branch and commit on the board. New features for the next version continue to land on `main`.
2. Suppose Stg reveals that a save name resets after a restart. The owner starts from `main`, fixes the bug, and adds a regression test. Call the verified fix commit `A`.
3. **Cherry-pick only commit A** into `ms/0.1.0`. Cherry-picking applies the changes from a selected commit to another branch. The Stg version is recorded as a separate commit, A′. If it conflicts or needs an earlier change, the director checks the release scope and has the result verified again.
4. The verifier repeats the reproduction steps and related tests on Stg with A′. Run the build BVT again for a newly built candidate. Record the Stg commit, release version, and artifact fingerprint together.

### CD from release candidate to public release

1. **Review build and regression tests.** Build the release candidate from the Stg commit that passed functional QA and design-data checks, then record its version and artifact fingerprint. Run the full regression suite, verify remaining issues, and check installation, first launch, save compatibility, and automatic updates on the package.
2. **Mirror checks and store submission.** Run the release checklist on that same release candidate in Live Mirror. A blocking mirror failure returns the candidate to Stg. Submit the release candidate to the store once it passes mirror checks and a human approves submission.
3. **Explore during store review.** Play locally to find usability issues and defects. Put routine improvements on the next version's board. A defect that requires changing the candidate sends it back through the relevant checks and approvals.
4. **Verify the store package.** Compare the version and fingerprint of the package obtained from the store with the approval record. Recheck the release changes and BVT, then open the release after the public-release decision. Watch first-day errors and reviews after launch.

### After release, from ordinary defects to hotfixes

- For an ordinary defect, record the affected version, steps, expected behavior, actual behavior, and evidence. Link it to the integration commit and add the regression check to a future card.
- For an urgent defect such as blocked progress or save corruption, **collect the Live report → reproduce in Mirror → fix on Trunk → recheck in Mirror → pass the recheck and get user approval → deploy to Live**. A failed recheck goes back to the Trunk fix. Watch for recurrence after rollout.

### What is automated and what requires judgment

Automated tests repeat the same inputs quickly. The guard catches duplicate reservations and checks result paths and fingerprints. Linking `@AC` criteria to `@OBS` observations helps catch missing checks, wrong commits, and missing evidence. Screen differences and repeated gameplay states tell the verifier where to look. The verifier judges the rendered screen, logs, save compatibility, and game behavior. A human approves store submission and public release.

The public repository supplies local tools, templates, and an example for practicing the workflow. Connect your project's tests and build to its CI runner, and configure approval steps for store submission and public release.

**Example handoff record.** `0.1.0 candidate 2 · ms/0.1.0 @ A′ · build BVT 5/5 · save and resume PASS (run log and before/after captures) · mirror PASS · store submission approval recorded`. Use the full commit ID in place of A′ and include the build fingerprint, reasons for any skipped work, and the approver.

## Try it on your project

The public kit ships the card, dispatch, evidence, and regression workflow with runnable tools and an example. Copy the board and card templates and start with one criterion you can observe in your game. [Operations manual](../OPERATIONS.md) · [First-card guide](../README.en.md#start-here) · [Pixling public releases](https://github.com/nobles92ts-ship-it/pixling-download/releases)
