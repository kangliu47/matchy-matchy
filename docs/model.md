# Decision Lab model, policy and evaluation

## Data boundaries

```mermaid
flowchart TD
  P[Candidate pairs] --> E[Versioned visible evidence]
  E --> B[Rule baseline]
  E --> M[Reviewer adapters]
  E --> H[Optional human proposal]
  B --> R[Routing policy]
  M --> R
  H --> R
  R --> S[Steward proposal or review queue]
  S --> A[Offline analysis]
  L[Blinded frozen anchors] --> A
```

All reviewers see the same pair independently. The interactive choice stays in page memory and is excluded from replay. Routers emit proposals only. The source of record is read-only. The analysis joins anchors after routing. Public fixture answers are inspectable in source, so this deck cannot serve as an independent blind test.

Rules compare two verified identifiers from the same synthetic registry first. Otherwise they accept a matching mailbox with a compatible name or documented alias. The strict simulation requires a verified identifier. The permissive simulation also accepts an exact name alone. Agreement on a decisive result can produce a proposal. Any abstention or disagreement queues the pair under the comparison policy. Even unanimous proposals require steward authority.

## Adapter contract for a later trial

Pin immutable provider, model revision, prompt, configuration and capability versions per profile. An approved endpoint or a provider-neutral gateway such as OpenRouter could implement the same interface. A native typed decision model scores predefined choices. A general LLM can generate a schema-constrained reply. Accept only same, different or abstain, with citations chosen from visible evidence IDs. For a typed-only model, use constrained citation choices or clearly label a policy-generated explanation. Reject invalid schema, unknown citations and extra properties. Route timeout, invalid output or missing required evidence to review. Validate confidence on the intended population before setting thresholds. Variants of the same model or prompt have correlated errors and cannot count as independent votes.

Entity-matching experiments found promising typed models and selective cascades on eight benchmarks spanning products, bibliography and books. Contact linkage needs separate evidence. Work on official statistics motivates testing a hybrid on ambiguous pairs. [Steiner et al.](https://arxiv.org/abs/2610.34626) · [Ather](https://journals.sagepub.com/doi/10.1177/18747655261422068)

## Learning loop

```mermaid
flowchart TD
  F[Freeze independent anchors and evidence] --> C[Compare pinned policies and outputs]
  C --> U[Steward adjudicates unresolved cases]
  U --> V{Independent verification?}
  V -->|Yes| N[New cases in a later version]
  V -->|No| Q[Keep unresolved]
  N --> F
```

Keep current anchors fixed. A reviewer majority cannot create truth. Preserve unresolved cases until independent verification supports promotion in a later set.

Coverage counts decisive proposals over all pairs. Queue and reviewer abstention counts include sparse cases. False-same counts use answerable different-person anchors as the denominator. Missed matches count explicit different proposals on answerable same-person anchors. Deferred true matches are visible separately. Evidence sufficiency is labeled independently of underlying identity. Agent-only rehearsal checks routing, brittleness and agreement. Human usability, review time, generalization and actual model uplift require a separate experiment.
