# Matchy Matchy

**Matchy Matchy** is a self-funded R&D demo. **Decision Lab** is the reusable capability it explores. Give several reviewers the same evidence, compare their proposals, and show a steward where judgment is still needed. Start with two fictional contacts and one question: are they the same person?

[Play Decision Lab](https://kangliu47.github.io/matchy-matchy/decision-lab/) · [90-second experiment](docs/experiment.md) · [Model and evaluation](docs/model.md)

For a local preview run `python3 -m http.server 8000 --directory docs` and open `http://localhost:8000/decision-lab/`. Run the deterministic checks with `node --test tests/decision-lab.mjs`.

Building a private version? Start with the [work-agent handoff](docs/work-agent-handoff.md) for a copy-ready prompt and acceptance tests.

## Try the public walkthrough

[Play the public walkthrough](https://kangliu47.github.io/matchy-matchy/).

Open `docs/index.html` locally for the separate, self-contained **three-case fictional tour**. It is practice only, not the real app or a scored evaluation. Use buttons or **1 / 2 / 3**, then **Enter** to reveal a discussion and continue. Try the uncertain option. The tour can emphasize evidence rows; the local app can highlight fields whose normalized values agree. No external assets or dependencies are used by the tour.

The tour does not log, collect, transmit, or persist choices; it keeps temporary state in page memory. Reloading resets it. Hosting providers may retain ordinary access logs. The feedback link opens GitHub, where a submitted issue is public: do not include personal or sensitive records.

## Run the local app

The real local contacts app has a practice step and a **ten-card round**, separate from the public tour. It uses local persistence; the tour’s no-logging statement does not describe the local app.

From the repository root, with Python 3.10+ and Node.js 22.12+ installed:

```sh
npm ci --prefix desktop
npm run build --prefix desktop
python3 -m same_firm.contacts
```

Use the local address printed by the app. The install command requires package-registry access.

Checks (run from the repository root; build first for bundle checks):

```sh
npm run typecheck --prefix desktop
node --test desktop/tests/keyboard.mjs desktop/tests/matching.mjs
python3 -m pip install -r requirements.txt  # includes the legacy Streamlit test dependency
python3 -m unittest discover -s tests
```

## What to look for

Shared names can describe different people. Sparse evidence can make uncertainty the most useful response. Labels can be imperfect; a discussion prompt is not proof of identity. Try all three decisions, inspect both records, and notice whether a shared name changes your judgment. This preview makes no accuracy or scoring claims.

## Future: Rank & Pick — not built

A proposed mode would present one incoming record, search candidates, show ranked scores and supporting evidence, and let a reviewer select the best match or **none / uncertain**. Guard against top-score bias: ranking is not proof, and no-match must stay available. Evaluate retrieval **recall@k** (whether the correct match appears among the top k candidates) separately from **reviewer accuracy** (whether the reviewer makes the right decision). Human proposals would still require review and never auto-merge.

[Give feedback](https://github.com/kangliu47/matchy-matchy/issues/new): mention the case, confusing evidence or wording, and keyboard usability. Use fictional examples only.
