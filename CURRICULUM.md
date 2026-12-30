# Delivery and release engineering

**cicd-learn · Month 2 · 18 modules · Target depth 5/5**

Promote only approved changes and demonstrate that the tested artifact reaches the simulated production namespace.

**Prerequisites** · Git, shell, containers, Kubernetes rollouts and basic Terraform.

**Tools** · Git, GitHub Actions, GitLab CI/CD, Docker, an OCI registry, Helm, Argo CD, Kubernetes and Terraform.

Follow module order for the complete course. For the intensive path, complete the numbered weeks first. A plus sign marks further study.

| ID | Week | Topic | Practical outcome |
|---|---|---|---|
| CI01 | 7 | Git internals | Trace commits, trees, refs, tags and detached HEAD through a release. |
| CI02 | 7 | Integration strategies | Model a single main branch, selective promotion, grouped changes and a hotfix. |
| CI03 | 7 | Continuous integration | Define triggers, dependencies, failure handling and required checks. |
| CI04 | 7 | Reproducible builds | Pin dependencies and compare outputs from two clean builds. |
| CI05 | 7 | Container images | Use a multi-stage build, inspect layers and run as a non-root user. |
| CI06 | 7 | Artifact identity | Record immutable digests, build provenance, registry retention and rollback availability. |
| CI07 | 7 | GitHub Actions | Build a workflow with jobs, runners, permissions, artifacts and environment approval. |
| CI08 | + | GitLab CI/CD | Translate the workflow into stages, rules, protected environments and runner policies. |
| CI09 | 7 | Quality gates | Exercise C fixtures, Python tests, Helm rendering and Terraform validation. Block a bad candidate. |
| CI10 | 8 | Environment promotion | Deploy main automatically to DEV and promote reviewed artifacts to prod-sim. |
| CI11 | 8 | Release manifest and versioning | Record eligible PRs, dependencies, source revisions, tested digest, configuration and release tag. |
| CI12 | 8 | Deployment patterns | Compare rolling, blue-green and canary exposure, sample sufficiency and rollback triggers. |
| CI13 | 8 | Helm delivery | Review resolved values, rendered resources, rollout status and rollback history. |
| CI14 | 8 | GitOps and Argo CD | Reconcile desired state, detect drift and rehearse reverting the declared version. |
| CI15 | 8 | Infrastructure delivery | Separate infrastructure planning and approval from application promotion. |
| CI16 | 8 | Supply chain controls | Use scoped short-lived identities, dependency checks, an SBOM and artifact verification. |
| CI17 | 8 | Rollback and schema changes | Plan compatible expansion, backfill, migration, rollback and later cleanup. |
| CI18 | 8 | Release incident | Time recovery from a bad image or configuration. Verify data as well as readiness. |

## Integrated lab

Keep two changes on main but approve only one. Construct a candidate from the previous release plus the approved change and its dependencies. Build once, validate in staging and promote the same digest. Tag the exact reviewed candidate.

**Pass criteria** · Prove the other change is absent. Demonstrate HOLD with no canary evidence, a sealed ABORT despite omitted evidence, and promotion only from a clean new round. Save the manifest, receipts and reader verdict. In simulation, separate modeled opportunities from code runtime. In the optional Minikube run, time first durable verified recovery against 20 minutes and record two later UTC confirmations separately.
