"""Assemble a dependency-free, offline reader from the curriculum and fragments."""
import argparse
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def modules():
    return re.findall(r'^\| (CI\d\d) \| (.*?) \| (.*?) \| (.*?) \|$',
                      (ROOT / 'CURRICULUM.md').read_text(), re.M)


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
<section><h2>Study in dependency order</h2><p>Choose a <a href="#progress">study path in Progress</a> to change Contents, Previous, Next and Resume together. Week 7 builds the candidate and its checks; week 8 promotes and recovers it. <a href="#CI08">CI08</a> is full-route further study, not a prerequisite.</p>
{weeks}</section><section><h2>Prepare your lab</h2><p>Bring Git, shell, container, Kubernetes rollout and basic Terraform experience. Use Python 3.10+, Git 2.28+, a C17 compiler and Make for local verification. Helm and Terraform add offline integration; container integration is explicit opt-in. Start each command in the checkout root.</p>
<p>Everything is synthetic: no pushes, provider credentials, real approvals, shared clusters or alerts. <a href="README.md">Setup and verification</a> · <a href="plan.md">Authoring and acceptance ledger</a>.</p></section></article>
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
