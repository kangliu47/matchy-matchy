# Build the first private review round

```text
Work in our approved private repository. Use the Matchy Matchy README and
walkthrough as interaction references. Build one keyboard-accessible round
over an imported, versioned synthetic pair queue. Let a reviewer compare
evidence, choose same, different or insufficient evidence, and submit a
short reason with evidence IDs. Persist each judgment once, route conflicting
or uncertain cases to a steward, and export proposals and their audit trail.
Keep candidate generation, judgments and authoritative records separate.
Never merge automatically. Run the six acceptance tests below through the
reviewer and steward entry points. Report what passed and what remains open.
```

## Try the reference

From the repository root, open `docs/index.html` in a browser. The [README walkthrough link](../README.md#try-the-public-walkthrough) opens the hosted tour. Compare the two columns, select with **1 / 2 / 3**, then use **Enter** to reveal the discussion and continue. The three fictional cases reset on reload.

For the local practice step and ten-card round, use Python 3.10+ and Node.js 22.12+ from the repository root. Open the address printed by the last command. This app persists local play.

```sh
npm ci --prefix desktop
npm run build --prefix desktop
python3 -m same_firm.contacts
```

The tour demonstrates how a reviewer weighs evidence. The local app also highlights normalized field agreements. This checkout has no license file. Use the interactions and behavior as references. Copying code requires owner or license clearance and approval under internal policy.

## Private v1 contract

Import immutable pair snapshots and retain their versions for replay. Keep the candidate generator's provenance with the pair. Show both records side by side and keep all three choices reachable by keyboard. Require a short reason and references to the evidence the reviewer saw, including an explicitly missing field when absence matters.

| Item | Minimum information and behavior |
| --- | --- |
| Queue and case | Queue ID and version, case ID and version, left and right snapshot references, generator or fixture revision. Reimporting the same version preserves its contents. |
| Evidence | Case version, evidence ID and revision, displayed value or explicit absence, origin within the synthetic fixture, reviewer visibility. Preserve the evidence visible at decision time. |
| Judgment | Event ID, format version, stable submission key, case and evidence versions, actor reference and kind (human, steward or rehearsal agent), decision, reason, cited evidence IDs and timestamp with time zone. Append corrections as new events referencing the prior event. |
| Steward and export | Route disagreement on the same case version or any insufficient-evidence judgment to a steward. Append the steward's disposition and rationale. Export proposals with review status, originating judgments and ordered event history. Authoritative master data has no write path in this slice. |
| Verified anchor | Store independently adjudicated reference decisions separately, with case version, verification provenance and restricted visibility. Blind reviewers and rehearsal agents to anchors and prior votes. Join anchors for evaluation after submission. |

For example, synthetic case C1 revision 2 shows a similar name (E1 revision 1) and conflicting values for a verified immutable discriminator (E2 revision 1). A human submits **different**, citing E2 with the reason “The verified discriminators disagree.” Retrying that submission returns its original event ID. A later **same** judgment by another reviewer opens steward review.

## Acceptance tests for the private implementation

1. Import the C1 fixture above. Compare both sides and submit **different** by keyboard. Reopen the proposal and verify its reason, E2 reference and exact snapshot version.
2. Import a pair with only a shared name and an explicitly missing discriminator. Submit **insufficient evidence** with the missing-field evidence ID. Verify that the steward sees the reason and the case remains unresolved.
3. Submit twice with the same submission key, including concurrent retries. Both responses identify one event and the export counts one vote. Reusing that key with a changed decision yields a conflict.
4. Append a correction and import a newer case version. Replay the original events against their pinned snapshots. The original display, reasons, correction order and derived status must be reproducible.
5. Submit competing decisions on one version. Verify the steward can resolve the conflict and export the proposal with its history. Compare master records before submission, after submission and after export. All three snapshots must match.
6. Seed an independently verified anchor and an unverified live case. Inspect reviewer-visible payloads for both. Neither exposes a reference label. Change live votes and verify the anchor stays fixed and the unverified case stays outside accuracy reporting.

## Decide whether the round helps

Compare with a plain review queue on the same case mix and evidence. Counterbalance which reviewers use each interface first and avoid showing someone the same pair twice. Report coverage (definitive decisions divided by eligible cases). At comparable coverage, count adjudicated false merges (incorrect **same** proposals among verified **same** proposals) and useful decisions per steward minute (verified correct, actionable dispositions divided by measured steward review time). Report counts, denominators, anchor selection and elapsed steward time. Score only independently verified anchors. Small samples warrant raw counts and an inconclusive result when appropriate.

An optional rehearsal can run model and prompt variants on the same synthetic cases with blind reference labels. Record case, model and prompt versions. Group same-model variants as correlated observations. Rehearsal votes carry no authority to set truth. Validate the interaction separately with human reviewers.

Rank & Pick comes later. For that mode measure retrieval recall@k on verified matchable cases, then assess the reviewer's choice from the displayed candidates, including none or uncertain. Keep real connectors, access controls (SSO and RBAC), retention, provider approvals and rollout decisions in the employer's private repository and approval process.
