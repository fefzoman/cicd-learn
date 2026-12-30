"""Build the offline HTML reader from the ordered lesson metadata and HTML fragments."""
import argparse
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def modules():
    # Stable ID, intensive week (+ for optional study), title, practical outcome.
    return [
        ('CI01', '7', 'Git internals',
         'Trace commits, trees, refs, tags and detached HEAD through a release.'),
        ('CI02', '7', 'Integration strategies',
         'Model a single main branch, selective promotion, grouped changes and a hotfix.'),
        ('CI03', '7', 'Continuous integration',
         'Define triggers, dependencies, failure handling and required checks.'),
        ('CI04', '7', 'Reproducible builds',
         'Pin dependencies and compare outputs from two clean builds.'),
        ('CI05', '7', 'Container images',
         'Use a multi-stage build, inspect layers and run as a non-root user.'),
        ('CI06', '7', 'Artifact identity',
         'Record immutable digests, build provenance, registry retention and rollback availability.'),
        ('CI07', '7', 'GitHub Actions',
         'Build a workflow with jobs, runners, permissions, artifacts and environment approval.'),
        ('CI08', '+', 'GitLab CI/CD',
         'Translate the workflow into stages, rules, protected environments and runner policies.'),
        ('CI09', '7', 'Quality gates',
         'Exercise C fixtures, Python tests, Helm rendering and Terraform validation. Block a bad candidate.'),
        ('CI10', '8', 'Environment promotion',
         'Deploy main automatically to DEV and promote reviewed artifacts to prod-sim.'),
        ('CI11', '8', 'Release manifest and versioning',
         'Record eligible PRs, dependencies, source revisions, tested digest, configuration and release tag.'),
        ('CI12', '8', 'Deployment patterns',
         'Compare rolling, blue-green and canary exposure, sample sufficiency and rollback triggers.'),
        ('CI13', '8', 'Helm delivery',
         'Review resolved values, rendered resources, rollout status and rollback history.'),
        ('CI14', '8', 'GitOps and Argo CD',
         'Reconcile desired state, detect drift and rehearse reverting the declared version.'),
        ('CI15', '8', 'Infrastructure delivery',
         'Separate infrastructure planning and approval from application promotion.'),
        ('CI16', '8', 'Supply chain controls',
         'Use scoped short-lived identities, dependency checks, an SBOM and artifact verification.'),
        ('CI17', '8', 'Rollback and schema changes',
         'Plan compatible expansion, backfill, migration, rollback and later cleanup.'),
        ('CI18', '8', 'Release incident',
         'Time recovery from a bad image or configuration. Verify data as well as readiness.'),
    ]


def render():
    rows = [row for row in modules() if (ROOT / f'chapters/{row[0]}.html').is_file()]
    links = {i: f'<a href="#{i}">{i} · {html.escape(topic)}</a>' for i, _, topic, _ in rows}
    intensive = sorted((row for row in rows if row[1].isdigit()), key=lambda row: int(row[1]))
    sections = [('Integration and checks', rows[:9]), ('Promotion and recovery', rows[9:])]
    nav = ''.join(f'<h3>{label}</h3><ul>' + ''.join(
        f'<li>{links[i]}</li>' for i, *_ in group) + '</ul>' for label, group in sections if group)
    weeks = ''.join(f'<section><h3>Week {key}</h3><ol>' + ''.join(
        f'<li>{links[i]}</li>' for i, week, _, _ in intensive if week == key) + '</ol></section>'
        for key in dict.fromkeys(row[1] for row in intensive))
    pages = []
    for i, week, topic, outcome in rows:
        pagers = []
        for mode, order in [('full', rows), ('intensive', intensive)]:
            if i not in [row[0] for row in order]:
                following = next((links[row[0]] for row in order if row[0] > i),
                                 '<a href="#progress">Progress</a>')
                pagers.append(f'<nav class="pager" data-route="{mode}" hidden aria-label="{i} intensive lesson navigation"><span>Optional bookmark</span><span>Next: {following}</span></nav>')
                continue
            idx = next(k for k, row in enumerate(order) if row[0] == i)
            prev = links[order[idx - 1][0]] if idx else '<a href="#home">Overview</a>'
            nxt = links[order[idx + 1][0]] if idx + 1 < len(order) else '<a href="#progress">Progress</a>'
            hidden = ' hidden' if mode == 'intensive' else ''
            pagers.append(f'<nav class="pager" data-route="{mode}"{hidden} aria-label="{i} {mode} lesson navigation"><span>Previous: {prev}</span><span>Next: {nxt}</span></nav>')
        pages.append(f'''<article id="{i}" tabindex="-1" data-week="{week}">
<header class="hero"><p class="eyebrow">Fieldnotes / {i} / {'Further study' if week == '+' else 'Week ' + week}</p>
<h1 tabindex="-1">{html.escape(topic)}</h1><p class="outcome">{html.escape(outcome)}</p></header>
{(ROOT / f'chapters/{i}.html').read_text()}
<p><a href="#progress" data-record="{i}">Record {i} evidence</a></p>
{''.join(pagers)}
</article>''')
    options = ''.join(f'<option value="{i}">{i} · {html.escape(t)}</option>' for i, _, t, _ in rows)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delivery and release engineering · Fieldnotes</title><link rel="stylesheet" href="assets/course.css">
<script defer src="assets/course.js"></script></head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="site"><a href="#home">Delivery <span>/</span> Fieldnotes</a><a href="#progress">Progress</a>
<button id="theme" type="button" hidden aria-pressed="false">Dark theme</button></header>
<div class="layout"><aside><details id="contents" open><summary>Course contents</summary>
<nav aria-label="Full course order" data-route="full"><a href="#home">Overview</a>{nav}</nav>
<nav aria-label="Intensive week order" data-route="intensive" hidden><a href="#home">Overview</a>{weeks}</nav>
</details></aside><main id="main" tabindex="-1">
<article id="home" tabindex="-1"><header class="hero"><p class="eyebrow">Month 2 / Delivery and release engineering</p>
<h1 tabindex="-1">Ship only what<br>you <em>reviewed</em>.</h1>
<p class="lede">A ten-minute data delivery service says it ran successfully. Did the reader see the right records on time, from the artifact you actually tested?</p>
<div class="actions"><a class="primary" href="#CI01">Start CI01 →</a><a id="resume" href="#CI01" hidden>Resume</a></div></header>
<details><summary>What to demonstrate in the integrated lab</summary>
<p>Keep two changes on main but approve only one. Construct a candidate from the previous release plus the approved change and its dependencies. Build once, validate in staging and promote the same digest. Tag the exact reviewed candidate.</p>
<p><strong>Pass criteria</strong> · Prove the other change is absent. Demonstrate HOLD with no canary evidence, a sealed ABORT despite omitted evidence, and promotion only from a clean new round. Save the manifest, receipts and reader verdict. In simulation, separate modeled opportunities from code runtime. In the optional Minikube run, time first durable verified recovery against 20 minutes and record two later UTC confirmations separately.</p>
</details>
<section><h2>Study in dependency order</h2><p>Choose a <a href="#progress">study path in Progress</a> to change Contents, Previous, Next and Resume together. Week 7 builds the candidate and its checks; week 8 promotes and recovers it. <a href="#CI08">CI08</a> is full-route further study, not a prerequisite.</p>
{weeks}</section><section><h2>Prepare your lab</h2><p>Bring Git, shell, container, Kubernetes rollout and basic Terraform experience. Use Python 3.10+, Git 2.28+, a C17 compiler and Make for local verification. Helm and Terraform add offline integration; container integration is explicit opt-in. Start each command in the checkout root.</p>
<p>Everything is synthetic: no pushes, provider credentials, real approvals, shared clusters or alerts. Start with Git 2.28+, Python 3.10+ and Bash. For <code>make verify</code>, add Make, Node.js, a C17 compiler and SQLite 3.35+. Run commands from the repository root.</p></section></article>
{''.join(pages)}
<article id="progress" tabindex="-1"><header class="hero"><p class="eyebrow">Personal evidence</p><h1 tabindex="-1">Progress and lab notes</h1></header>
<p>Completion is a study marker, not a pass. Record simulations and tool runs separately; unsupported browser storage keeps notes in this tab only, so export before closing.</p>
<noscript><p>JavaScript is needed for the tracker. Keep a local note per chapter instead.</p></noscript>
<form id="tracker" hidden><label>Study path <select id="path"><option value="full">Full course</option><option value="intensive">Intensive weeks</option></select></label>
<label>Chapter <select id="chapter">{options}</select></label>
<label><input type="checkbox" id="done"> Study complete</label>
<label>Lab evidence <select id="lab"><option value="pending">Not recorded</option><option value="simulated">Simulation recorded</option><option value="local">Local experiment recorded</option><option value="blocked">Blocked</option></select></label>
<label>Evidence and notes <textarea id="notes" maxlength="4000" rows="5"></textarea></label>
<div class="actions"><button type="button" id="export">Export JSON</button><label for="backup">Import JSON (replaces tracker)</label><input id="backup" type="file" accept=".json,application/json"></div>
</form></article>
<p id="status" role="status"></p></main></div></body></html>
'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    target = ROOT / 'index.html'
    output = render()
    if args.check:
        if target.read_text() != output:
            raise SystemExit('index.html is stale; run make site')
    else:
        target.write_text(output)
