# Implementation and acceptance

Baseline: senior data/platform engineer; Git, shell, containers, Kubernetes
rollouts and basic Terraform. The brief and curriculum were the only initial
files; their 18 IDs, topics, outcomes and week markers map directly to
`chapters/CIxx.html` and `index.html#CIxx`. CI08 is further study, not a
prerequisite for the intensive path. The first slice ran real Git before any
other chapter was authored: the wrong tag contained the preview; the corrected
tag resolved to the reviewed snapshot.

**Status:** Local means exercised with real local tools; simulated means the
decision or environment was modeled. Both require editorial re-read and tested
negative/recovery cases. Neither implies a hosted deployment or learner pass.

| Module | Prerequisite → concept introduced | Acceptance evidence | Status | Next learner action |
|---|---|---|---|---|
| CI01 | Working Git → identity, tree, ref, detached HEAD | Wrong tag contains extra file; peeled correct tag excludes it | Local | Construct a selective candidate |
| CI02 | CI01 → selection, dependency groups, hotfix baseline | Missing label and partial group rejected; complete group and hotfix accepted without preview | Local Git + simulated review | Trace failed CI dependencies |
| CI03 | CI02 → events, graph, required check | Failed fixture skips deployment, repaired main runs DEV | Simulated | Compare two clean builds |
| CI04 | CI03 → pinned inputs, reproducibility | Changed timestamp differs; normalized copies match; edited input breaks lock | Local | Inspect a runtime image |
| CI05 | CI04 → layers, filesystem and runtime identity | Multi-stage image ran as UID 65532, six filesystem layers; mounted duplicate rejected | Local Docker | Test retained digest retrieval |
| CI06 | CI04–05 → digest, provenance, retention | Missing/changed object rejected, exact bytes restored | Simulated registry | Put receipts in dependent jobs |
| CI07 | CI03, CI06 → runners, artifacts, environment boundaries | Read-only checks and same-run handoff reviewed; branch decision model run | Simulated / YAML syntax | CI08 in full path; otherwise CI09 |
| CI08 | CI07 → GitLab rules, stages, approvals and runner policy | Traced required producer on each deployment route; local decision model and YAML syntax | Simulated / YAML syntax | Exercise data and resource checks |
| CI09 | CI03, CI06 → gate inputs, independent reader | C/Python byte controls; rejected staging; Helm render and Terraform validation | Local + simulated stage | Inspect promotion receipt |
| CI10 | CI02, CI09 → DEV/stage/prod-sim contract | DEV differs, stage and prod-sim match, no promotion rebuild | Simulated promotion | Bind exact source and review |
| CI11 | CI06, CI10 → reviewed selection manifest, version/tag | Wrong tree, changed review and stale staging rejected; exact tag peeled | Local Git + simulated approval | Calculate canary sufficiency |
| CI12 | CI09–11 → exposure, unique opportunities, strict time | HOLD for zero/retries, ABORT at deadline, PASS three keys, 21/22 boundary | Simulated windows | Review resolved chart state |
| CI13 | CI05, CI11 → rendering and Helm release boundaries | Lint and render verified pair; invalid digest rejected; reverted rendering byte-identical | Local Helm; no history install | Revert a Git declaration |
| CI14 | CI11, CI13 → ownership, feedback, drift, revert | Actual Git revert; simulated reconciliation restores digest/config; reader good | Local Git + simulated controller | Review infrastructure plan |
| CI15 | CI03, Terraform basics → plan/apply separation | fmt/validate; rejects six days; provider-free 30-day plan, no state created | Local Terraform; no apply | Check provenance subject |
| CI16 | CI06–07, CI11 → identity scope, SBOM and provenance | Expired identity, wrong inventory and subject rejected; pinned file and bytes verified | Simulated identity and attestation | Replay transactions across expansion |
| CI17 | CI10, SQL → compatible expansion and idempotent replay | 10 keys, 55 total; three retries and one conflict; 5,500 cents; old writer can leave NULL | Local SQLite | Run and assess incident |
| CI18 | CI10–17 → incident recovery criteria | Same staged digest/config, exact tag, HOLD at zero/two, duplicate rejected, restored prior pair under 1,200 s local time | Simulated deployment/windows; local Git/counter | Export evidence and review limits |

## Review and evidence boundaries

- Learner re-read followed source selection → CI → immutable bytes → reviewed
  promotion → desired state → compatible recovery. Key counterexamples:
  a correct Git ref can name the wrong tree (CI01–02); a required job that did
  not run is not success (CI03); valid bytes can be stale (CI09/CI12); a
  synced declaration can have unhealthy outputs (CI14); a previous binary
  cannot undo destructive data changes (CI17). Transfer answers and evidence
  lists stay beside their experiments. This is an editorial simulation, not
  observation of a human learner.
- Visual inventory: CI01 uses reference/ancestry topology and CI14 a separate
  feedback topology. CI08/CI12 use tables for comparisons. CI02–07, CI09–11,
  CI13, CI15–18 use state examples, executable traces and worked disclosures
  rather than duplicating timelines in diagrams. CI12’s fixed objective and
  sample boundary are worked explicitly and executed in its lab; no live
  calculator is needed for these fixed fixtures. The tracker, themes and
  disclosures are keyboard-operable interactions.
- References inspected: `linux` process lesson and visual tokens
  (`551fb65622644b5a888488e3d5cab3757e185a85`), `C-lern` records lesson
  (`e65ac7f3aaef21a32b3e601b19d7d76113848fab`), `k8s-learn` container
  process/first cluster lab (`ca536db95bbcd011d5d1ea53d417cf435885128c`), and
  `sre-learn/assets/shell.html` and `course.js` for navigation/progress.
  The three point-of-use local links and anchors were checked; pinned GitHub
  URLs could not be verified remotely and are not emitted. All prerequisite
  explanations and fixtures are local. No sibling assets or code were copied.
- Tooling observed here: Python 3.13.18, Git 2.56.1, Apple clang 21, SQLite
  3.55.0, Node 22.24.0, Docker Engine 29.1.3, Helm 4.1.1, Terraform 1.17.3,
  Chrome 159. Browser checks cover 1440px and 390px, light and dark,
  direct links, keyboard, resume, JSON import/export, invalid import,
  blocked storage and readable no-JS content.
- Fixture mutation in an isolated copy changed 103 to duplicate 102:
  CI09’s expected good test exited 1 and CI04’s content lock rejected it.
  No final fixture was changed. YAML syntax checked for the three hosted
  examples and three non-template chart files; chart templating exercised
  through Helm. The two SVGs and comparison tables were inspected in Chrome.
- Unexercised by design: hosted CI workflow execution/real approvals,
  live OCI registry, Argo CD and Kubernetes rollout/Helm history, OIDC
  exchange/signature enforcement, vulnerability scanning and an actual
  twenty-minute production recovery. Keep these separate from the capstone
  simulation and the locally verified Docker/Helm/Terraform/SQLite commands.
