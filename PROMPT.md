Implement a complete, independent English course in the current cicd-learn repository. Work directly in this checkout. The curriculum below is the scope. Create the lessons, exercises, runnable supporting files, tests and learning site. A curriculum alone, a plan or a collection of links is insufficient.

## Learner and teaching model

I am a Senior Data/Platform Engineer studying SRE. Assume professional experience with Python, SQL, data pipelines and cloud operations, but teach the mechanisms of this discipline from first principles through production trade-offs. Use Python, Bash, SQL and C where suitable. Exclude Go as a learning dependency. An existing tool written in Go is fine. I prefer long, coherent explanations and mixed study. Avoid a gallery of disconnected cards, tiny lessons and unexplained command lists.

## Subject-specific requirements

Teach my release model with a disposable Git repository and runnable local workflow. Single main branch, automatic DEV, explicit eligibility per change, grouped dependencies, reviewed Release PR manifest, release tag on the actual candidate and promotion of the identical tested digest. Demonstrate why tagging current main can include an unrelated change. Model a missing label, failed gate, partial feature group, unselected change, hotfix, insufficient canary samples and rollback of image plus configuration. Make the gate validate evidence even when conventions are ignored. Include GitHub Actions, GitLab translation, Helm, Argo CD and Terraform boundaries. Keep external workflows inert or under examples. No external releases, approvals or pushes.

## Inspect before editing

1. Confirm the repository and inspect its instructions, status, existing curriculum, docs, tests, website and uncommitted work. Preserve unrelated work and existing stable links. If the directory has an unexpected name, check the project identity before writing. Work solely here. Do not push, publish, change sibling files or use paid services.
2. Read available sibling courses in the same parent directory. Inspect linux/assets/design-system.css, linux/assets/theme.js, linux/05-linux-processes.html, c-learn/lessons/29-file-records.html, k8s-learn/modules/control-loop/linux-and-containers/index.html and sre-learn/assets/shell.html plus its progress behavior. These are references for visual style, teaching depth, labs and navigation. Verify paths against the actual checkout. If unavailable, use the design description below and continue independently. Respect file licenses and attribution.
3. Preserve every module ID, subject, practical outcome and week marker below in CURRICULUM.md. If an existing curriculum differs, reconcile additively and document the mapping. Write a compact plan.md with one row per module, prerequisites, evidence, status and next action. Then begin implementation in this run.

## Reader and content

- Use a static index.html with local assets and durable chapter URLs. Follow the existing Fieldnotes look with warm paper, green links, restrained orange labels, generous spacing, readable serif headings, sans-serif body text, accessible light/dark themes and a mobile contents menu. No CDN, external font dependency or mandatory web server. Use a narrow reading column and horizontal scrolling for wide code and tables.
- Show one clear curriculum, grouped by conceptual progression. Provide Start, Resume, Previous, Next, a week filter or index, and the exact next task. Separate full-course order from the intensive path. The plus-marked topics are fully authored lessons available for later study. Keep one tracker for notes, completion and lab status, with namespaced browser storage, validated JSON import/export and a fallback if storage fails. Never award a live pass for a simulation.
- Treat each ID as a substantial chapter or a clearly anchored section of a coherent chapter. Use one authoring source for each fact and generate navigation and indexes from stable IDs. Keep theory, worked example, exercise, recovery and assessment together. No repeated filler, empty pages, unimplemented buttons or forced external reading.
- Begin with a concrete question and connect the prior result to the new problem. Define terms, explain why the mechanism exists, trace its state changes and boundaries, and show a counterexample that defeats a tempting explanation. Work a numerical or state-transition example completely. Explicitly interpret evidence and distinguish assumptions from observations. Use locally rendered, labeled SVG diagrams when they clarify structure, timing or ownership. Include accessible captions and text equivalents.
- Give each lesson an independently usable lab or focused experiment. Supply exact working directory, prerequisites, inputs, time estimate, prediction, commands, expected output with variable fields explained, one controlled failure, a falsifying observation, repair, verification and scoped cleanup. Provide the files referenced in commands. End with a short transfer problem on changed inputs, a hidden worked answer, an evidence checklist and a clear transition. Use explanatory prose for mechanisms and tables for comparisons.
- Link to the exact relevant sections of sibling repos at the point of use. Provide relative links for side-by-side clones and pinned GitHub fallbacks only when paths, anchors and commits were verified. An absent dependency must not break the local course. Give a short local explanation or fixture and record unresolved links in the authoring tracker. Cite official documentation beside version-sensitive claims. Record tested versions and distinguish illustrative output from an actual run.

## Shared project

Use one ten-minute data delivery service. One opportunity is the pair (source, scheduled UTC interval). A retry retains its key and gains an attempt ID. A good delivery is independently visible and correct strictly before the next interval. The small file contains exactly 101, 102 and 103, one per line in any order. A successful command or HTTP response can still deliver a duplicate or a stale result. File checks alone cannot prove interval freshness. For transactional replay use ten distinct keys with amounts 1 through 10 totaling 55, three identical retries, and an explicit conflicting retry. Keep this separate from the three-record file. Where relevant use a 99.5% objective over 4,320 intervals and explain the 21-versus-22 boundary. Use these conventions where they illuminate the subject. Create local synthetic fixtures so a learner can work without another repository.

## Delivery and verification

- Start with a complete vertical slice of the first substantive chapter, working navigation and one tested failure/recovery exercise. Inspect it, then continue through every module. Maintain plan.md as you work. For a hard execution limit, finish the current coherent unit, label unverified work accurately and record the next exact task. Do not require approval between modules. Never claim unfinished content is complete.
- Add README.md with the shortest path to the first lesson, prerequisites, scope, lab setup and verification. Provide make verify for local, deterministic checks and separate explicit opt-in integration tests. Test curriculum coverage, unique URLs, links and fragments, asset existence, fixtures, negative controls and navigation. Run applicable linters, tests and builds. If a browser is available, verify desktop and mobile, both themes, keyboard navigation, resume, export/import and direct links. Check that changing one answer or fixture makes the relevant test fail.
- Run live labs only against owned, isolated disposable resources. Use fake credentials and synthetic data, bound resource use and timeouts, and clean only lab-created resources. Never prune the host, use shared clusters, expose secrets, change live cloud infrastructure or send real alerts. If a dependency is unavailable, run independent checks and record precisely what was blocked. Distinguish authored, statically checked, simulated and live verified.
- Finish with the paths to open, a coverage table, commands run and outcomes, outstanding gaps and the next lesson. A chapter passes editorial review only if someone can explain the mechanism, predict a changed case, run the exercise and verify recovery without guessing a missing step.

## Authoritative curriculum for this course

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

**Pass criteria** · Prove the other change is absent. Demonstrate HOLD with no canary evidence, rejection of an invalid body and rollback within 20 minutes. Save the manifest, receipts and reader verdict.
