# Stage guide — who does what

The shared release process for every game except the original Pixling. The figures are in the [README](../README.en.md#the-system-at-a-glance).

Columns are roles and rows are release stages. A filled cell is what that role does at that stage; an empty cell (—) means nothing to do. Open a stage below the table to see when it starts, what it takes to pass, where it goes back to, and a worked example using a “save and continue” feature.

| Stage | User | Claude director | Build owner | Verifier | Shared tools | Pass / fail |
|---|---|---|---|---|---|---|
| **01 Plan review**<br>Trunk · main | Request · priority | Match past defects · acceptance criteria · book the work | — | Draft tests and needed tools before implementation | Defect history lookup · ledger booking | ✓ Criteria and scope fixed<br>✕ If unclear, recheck the original request |
| **02 Integrate**<br>Trunk · main · repeat per feature card | — | Check submission hashes and compile → merge to main | Build in a worktree · headless tests · art: Claude draft → Codex | Check change scope and regression risk · per-criterion verdict | Submission hash check | ✓ Merge to main after independent check<br>✕ Product defects: fix, then recheck |
| **03 Branch cut**<br>Branch · ms/version | — | Cut ms/version from main · fix scope | Next version keeps going on main | Prepare smoke test list · bug ledger · pass-rate sheet | Smoke test list | ✓ Milestone branch and test list ready<br>✕ Missing tests are added back in 01 |
| **04 Feature QA**<br>Branch · ms/version | — | Cherry-pick fix commits only | Fix defects on main | Update items · source smoke test → build smoke test | — | ✓ Build smoke test 100%, then data checks<br>✕ Fix in 02 → cherry-pick → recheck 04 |
| **05 Release candidate**<br>Branch · candidate build | — | Build the release candidate | — | Full regression · install · first launch · continue · auto-update | — | ✓ Hand over the same candidate once issues are fixed<br>✕ Recheck from 04 and make a new candidate |
| **06 Mirror check**<br>Mirror · candidate build + data copy | Approve, then submit | Report evidence and open risks | — | Release checklist on isolated data | — | ✓ Submit after mirror pass and user approval<br>✕ Blocking defects go back to 04 |
| **07 Pre-launch check**<br>Mirror · store build | — | Prepare checklist · hold launch on mismatch | — | Downloaded file version and hash · new features · smoke test | — | ✓ Launch once it matches the approved build<br>✕ Mismatch: hold launch → reproduce in 06 |
| **08 Live follow-up**<br>Live · public version | — | Read errors and reviews · link defects to commits and cards | — | Reproduce reports | Defect ID · quality history | ✓ Link version, evidence and card<br>✕ Urgent outages take the hotfix path |

<details>
<summary>01 Trunk · Plan review</summary>

- **Starts when.** A new feature or change request arrives.
- **Who checks what.** The director matches the request against past defects. Before implementation, the verifier drafts tests and lists the tools needed.
- **To pass.** Acceptance criteria, ownership scope and evidence paths are fixed and the work is booked.
- **Hold and rework.** If a criterion is vague, go back to the request.
- **Records kept.** Original request · work card · verification criteria
- **Example · save and continue.** The director splits saving and loading the position and fixes a shared data format. The verifier plans a test: save at point A, quit the game completely, relaunch and check it starts at A.

</details>

<details>
<summary>02 Trunk · Integrate</summary>

- **Starts when.** An owner finishes a change in their worktree.
- **Who checks what.** The owner runs headless tests and the director checks submission hashes and compilation. The verifier reviews the change scope and regression risk.
- **To pass.** Only commits that pass required checks and independent verification are merged to main by the director.
- **Hold and rework.** Product defects go back through fix → reintegrate → recheck. If one survives two fixes, the user decides.
- **Records kept.** Owner results · test logs · integration commit
- **Example · save and continue.** Even if both owners report success, the merged build is what gets checked. If the verifier records the player appearing in the starting village instead of at A, with the save file, the director sends the fix to that card's owner.

</details>

<details>
<summary>03 Branch · Branch cut</summary>

- **Starts when.** A milestone starts.
- **Who checks what.** The director cuts ms/version from main and fixes the test scope. Development of the next version continues on main.
- **To pass.** For the first milestone, prepare a per-game smoke test list, a local bug ledger and a pass-rate sheet.
- **Hold and rework.** Missing tests or tools become separate cards and are filled in before verification.
- **Records kept.** Branch commit · smoke test list · local bug ledger
- **Example · save and continue.** The director cuts the release branch from the commit that includes the continue feature, hands the verifier both old and new save files, and leaves next-version changes on main.

</details>

<details>
<summary>04 Branch · Feature QA</summary>

- **Starts when.** Every time a change lands on the milestone branch.
- **Who checks what.** The verifier checks the update items and the Critical to Normal fixes. After the smoke test passes from source, the game is built and the smoke test runs again on the executable.
- **To pass.** The build smoke test must pass at 100%, counting passes among applicable items (N/A excluded). Tables, numbers and text are checked after that.
- **Hold and rework.** Not run is not a pass. Fix on main, cherry-pick only that commit into ms/version, then check again.
- **Records kept.** Per-criterion verdicts · run evidence · smoke test pass rate
- **Example · save and continue.** If only old save files lose their position, the owner fixes it on main. The director moves just that commit to the release branch, and the verifier rechecks both save types and every basic feature.

</details>

<details>
<summary>05 Branch · Release candidate</summary>

- **Starts when.** Feature and design-data checks are done.
- **Who checks what.** The director builds the release candidate. The verifier checks full regression, installation, first launch, save-and-continue and auto-update.
- **To pass.** The same candidate, with remaining issues fixed, goes to the Mirror with its hash.
- **Hold and rework.** If a fix is needed, repeat from feature QA and make a new candidate.
- **Records kept.** Candidate hash · full regression results
- **Example · save and continue.** The verifier saves at A on the previous version, then updates to the release candidate, compares position and inventory, and records the installer hash with the result. If the candidate is rebuilt, the new file is tested.

</details>

<details>
<summary>06 Mirror · Mirror check</summary>

- **Starts when.** The release candidate goes onto the Mirror.
- **Who checks what.** The verifier runs the release checklist on isolated data. The director reports the evidence and the open risks.
- **To pass.** Only a candidate the user approved is submitted for store review. Local exploratory testing continues while waiting.
- **Hold and rework.** Blocking defects before submission go back to Stg. Ordinary improvements during review are logged for the next batch.
- **Records kept.** Release checklist · submission approval record
- **Example · save and continue.** Continue is checked on a copy isolated from real player data. The director bundles the candidate version, the relaunch scene and the open risks into one report. Nothing is submitted before the user approves.

</details>

<details>
<summary>07 Mirror · Pre-launch check</summary>

- **Starts when.** The real store build can be downloaded.
- **Who checks what.** The director prepares the checklist. The verifier rechecks the downloaded file's version and hash, the new features and the smoke test.
- **To pass.** It goes Live only if it matches the approved version and passes the pre-launch check.
- **Hold and rework.** If the file differs or has a defect, launch is held and the problem is reproduced on the Mirror.
- **Records kept.** Store build hash · check results
- **Example · save and continue.** The verifier opens the same save file with the build downloaded from the store. If it differs from the approved build or does not start at A, the director holds the launch and investigates on the Mirror.

</details>

<details>
<summary>08 Live · Live follow-up</summary>

- **Starts when.** Right after launch and whenever an error report arrives.
- **Who checks what.** The director and verifier read errors and reviews. Reproduced defects are linked to the integration commit and the work card.
- **To pass.** Ordinary defects become regression tests in the next milestone's card design.
- **Hold and rework.** Urgent defects are reproduced on the Mirror. Nothing is tested or fixed directly on Live.
- **Records kept.** Defect ID · regression test · quality history
- **Example · save and continue.** When a report says the position resets only on one map, the version and map are recorded. After reproducing it on the Mirror, the cause commit is linked to the card and the next card design adds a continue test for that map.

</details>

**Hotfix.** Live report (director) → Mirror repro (verifier) → Trunk fix (Codex owner) → Mirror recheck (verifier) → recheck passed and user approval → Live deploy (director). A failed recheck goes back to the Trunk fix, and nothing is fixed directly on Live.
