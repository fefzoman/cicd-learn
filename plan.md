# Implementation and acceptance

Work starts at revision `59c8045facf0` without resetting the checkout. The
full route follows CI01–CI18; the intensive route groups prerequisites in
weeks 7 and 8, skips CI08 and reuses evidence instead of rerunning the
capstone for each lesson.

| ID | Mechanism | Authored path | Changed case | Evidence | Verification |
|---|---|---|---|---|---|
| CI01 | Git objects and tag peeling | chapters/CI01.html, labs/git_objects.py | Same tree under a different parent | Two parent IDs, shared tree, reviewed tag excludes preview | Local Git |
| CI02 | Selective replay and group closure | chapters/CI02.html, labs/release.py | Partial group and hotfix during review | Partial selection rejected; hotfix promoted, previous review stale | Local Git + prod-sim |
| CI03 | Event/ref vs actual checkout and dependency failure | chapters/CI03.html, labs/experiments.py | Head A checked out instead of merge M | Result bound to event and checkout, failure skips deploy | Offline model |
| CI04 | Input, encoder, metadata, cache boundaries | chapters/CI04.html, labs/experiments.py | Archive date variation with same body | Different archives, normalized output matches | Local ZIP |
| CI05 | Multi-stage build and image descriptors | chapters/CI05.html, examples/Dockerfile, labs/experiments.py | Same index but wrong platform; mounted duplicate | Platform rejected, non-root UID and layers observed | Offline model + local Docker |
| CI06 | Content identity, origin and retention | chapters/CI06.html, labs/experiments.py | Retained object disappears or changes | Re-fetch exact saved bytes and verify subject/source | Simulated registry |
| CI07 | Event, permissions, approval and serialization | chapters/CI07.html, examples/github-actions.yml | Dispatcher approves the wrong candidate | Checkout trace and simulated HOLD; inert job serialization | Model + YAML syntax, no hosted run |
| CI08 | Rules, artifacts and protected environments | chapters/CI08.html, examples/gitlab-ci.yml | Manual job without a usable producer | Rule/needs trace, same-pipeline handoff, resource group | Evidence exercise + YAML syntax, no hosted run |
| CI09 | Independent byte and delivery/resource gates | chapters/CI09.html, labs/experiments.py, labs/fixtures/case-07.json | Good run for wrong tree; duplicate/CRLF/NUL | C/Python verdicts, Helm/Terraform controls and diagnosis | Local C/Python + integration |
| CI10 | DEV/main vs staged immutable promotion | chapters/CI10.html, labs/release.py | Promoter receives untested or substituted artifact | DEV differs, exact stage pair promoted without build | Prod-sim |
| CI11 | Manifest/source/selection revision and baseline | chapters/CI11.html, labs/release.py | Wrong tree, metadata mutation and stale post-hotfix baseline | Manifest digest, selected group and peeled tag | Local Git + prod-sim |
| CI12 | Round authority, exposure and timeliness | chapters/CI12.html, labs/reader.py, tests/test_canary.py | Omit 09:31, reuse foreign receipt, race with close | Original ABORT persists; new round passes; 21/22 objective boundary | Deterministic regression + simulated UTC |
| CI13 | Resolved values, template, status, revision | chapters/CI13.html, examples/rollout-chart, labs/rollout.py | Wrong digest format; HTTP 200 with duplicate | Helm renders + live history, runtime config ID matches archive | Local Helm and opt-in Kubernetes |
| CI14 | Declared-state revert and field ownership | chapters/CI14.html, labs/experiments.py, labs/rollout.py | Manual undo conflicts/reverts without Git change | Restored Git declaration, observed Pod and valid output | Local Git + Kubernetes; Argo modeled |
| CI15 | Plan identity, state and approval TTL | chapters/CI15.html, labs/experiments.py, labs/integration.py | Old state, plan substitution or expiry at equality | Re-review passes; provider-free plan with no apply | Offline model + local Terraform |
| CI16 | Provenance, policy scope and admission | chapters/CI16.html, labs/experiments.py | Token expired and attestation names DEV | Separate scope, inventory and subject results | Simulated trust, no signature or admission enforcement |
| CI17 | Idempotency, expansion and unsafe contraction | chapters/CI17.html, labs/replay.py | Three retries, one conflict, old reader after DROP | 10 keys / 55, conflict rejected, savepoint repair restores old read | Local SQLite |
| CI18 | Incident timeline, fresh rollback and follow-up | chapters/CI18.html, labs/release.py, labs/rollout.py, labs/fixtures/case-08.json | Healthy HTTP with bad data; stale good body | Simulated selection and recovery; real mitigation and separate confirmations in opt-in rollout | Offline capstone and diagnosis; see rollout record below |

## Verification and scope

- Required checks: `make site`, `make verify`. Separate local checks:
  `make integration`, `make docker`, `make browser`, and inert YAML syntax.
  Browser coverage includes 1440px/390px, light/dark, keyboard, file URLs,
  full/intensive Next and Resume, bookmarks, older version-1 imports,
  reload and blocked storage. Standalone mode needs no sibling.
- Installed siblings checked: Docker `#DK19`/`#DK20`, Observability
  `#OBS17`, Terraform lowercase `#tf16`, Performance `#PERF20`, and C
  lesson 29 `#record-trace` in the legacy-named clone. The standard
  `c-learn` spelling is tested without renaming the installed sibling.
- The omission regression first failed against the old code: the original
  four receipts returned ABORT but the three-receipt replay returned PASS.
  The fixed round prevents that replay from mutating tags or prod-sim.
- The local rollout uses one synthetic image, not a published CI artifact.
  Helm and Kubernetes actually run; the Git-to-Helm reconciliation step
  is driven by the harness, not Argo. No hosted CI, actual approvals,
  signature enforcement, external registry, managed infrastructure, or
  production recovery were exercised.
- [Recorded Minikube rollout](evidence/minikube-rollout.jsonl): Docker 29.1.3,
  Minikube 1.38.1 / Kubernetes 1.35.1 and Helm 4.1.1. Healthy HTTP served a
  duplicate; manual undo briefly recovered the report, then Helm’s first
  reapply hit a field conflict. Reasserting the bad declaration reproduced
  the failure; reverting Git restored the prior values and verified good
  output after 9.54 seconds. The 19:50 and 20:00 UTC confirmation windows
  independently passed. The harness removed its profile and image tag.
  This checks Pod-local HTTP, not a Service, ingress, registry or Argo server.
