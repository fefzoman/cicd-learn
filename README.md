# Delivery and release engineering

Open [CI01: Git internals](index.html#CI01) directly in a browser. No web
server, CDN or sibling checkout is required. From the checkout root, run:

```bash
python3 labs/git_objects.py
```

Bring working knowledge of Git, shell, containers, Kubernetes rollouts and
basic Terraform. Start with Python 3.10+, Git 2.28+ and a Bash-compatible
shell. For the core suite add Make, Node.js and a C17 compiler. For the browser
suite use Node.js 22+ and installed Chrome or Chromium (`CHROME_BIN` can select
the executable). The [full course](index.html#home) follows CI01–CI18; the
intensive path uses weeks 7 and 8 and skips the fully authored CI08.

## Capstone

From the same directory, after CI18:

```bash
scratch=$(mktemp -d) &&
python3 labs/release.py --evidence "$scratch/capstone.json" &&
cat "$scratch/capstone.json"
```

The lab uses a real disposable Git history and byte-addressed artifacts,
but its registry, approvals, delivery windows, staging and prod-sim are
simulated. The result is **not** a live deployment or a measured production
recovery time. Compare your result with the [recorded local rehearsal](evidence/capstone-simulated.json). Keep a copy of the manifest and receipts or remove just
`"$scratch/capstone.json"` and then the empty `"$scratch"` directory. Use the
[progress tracker](index.html#progress) for study completion, lab status and
notes. Export a backup before moving the checkout or closing a tab where
browser storage is blocked. Never paste credentials into notes.

## Verify

| Command | Scope |
|---|---|
| `make verify` | Generated HTML freshness; JS syntax; curriculum, links, navigation, C/Python fixtures, disposable Git, SQLite, release and simulation controls |
| `make integration` | Explicit opt-in: local Helm lint/renders and provider-free Terraform validate/plan; no cluster, remote backend or apply |
| `make docker` | Explicit opt-in: isolated build/run on an owned local daemon with the exact base already cached; no pushes, runtime network or host prune |
| `make browser` | Explicit opt-in: local Chrome desktop/mobile, both themes, keyboard, direct links, resume, backups and storage fallback |

Examples under [examples/](examples/) are inert. Do not apply the
Kubernetes or Argo specimens: their registry/repository are deliberately
invalid. No hosted workflows, actual approvals, external releases, live cloud
infrastructure or real alerts are needed. For authoring, edit one chapter
fragment under `chapters/`, run `make site`, then run the verification suite.
[plan.md](plan.md) records acceptance evidence and limits for every module.
