"""Focused local exercises. Exit nonzero when an expected observation fails."""
import argparse
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from common import ROOT, commit, git, require, run
from reader import INTERVAL, valid_body
from release import (GOOD, START, Lab, Sample, canary, check_sample, digest,
                     encoded, rejected)


def ci():
    def schedule(event, check_ok, reviewed):
        require(event in {'pull_request', 'push-main', 'reviewed-release'}, 'unknown event')
        check, build = 'PASS' if check_ok else 'FAIL', 'SKIP'
        if check_ok:
            build = 'PASS'
        dev = 'RUN' if event == 'push-main' and build == 'PASS' else 'SKIP'
        promote = 'RUN' if event == 'reviewed-release' and build == 'PASS' and reviewed else 'SKIP'
        return check, build, dev, promote

    require(schedule('push-main', False, True) == ('FAIL', 'SKIP', 'SKIP', 'SKIP'), 'failed dependency shipped')
    require(schedule('pull_request', True, True)[2:] == ('SKIP', 'SKIP'), 'PR deployed')
    require(schedule('reviewed-release', True, False)[3] == 'SKIP', 'review bypass')
    require(schedule('push-main', True, False)[2] == 'RUN', 'DEV skipped')
    require(schedule('reviewed-release', True, True)[3] == 'RUN', 'promotion skipped')
    print('FAIL fixture → downstream SKIP; repaired main → DEV RUN; reviewed release → prod-sim RUN')
    # Short object names make the local trace readable; these are not hosted receipts.
    for event, ref, event_sha, checkout, ok in (
            ('pull_request', 'refs/pull/11/merge', 'M', 'A', True),
            ('pull_request', 'refs/pull/11/merge', 'M', 'M', True),
            ('push-main', 'refs/heads/main', 'U', 'U', False),
            ('push-main', 'refs/heads/main', 'U', 'U', True),
            ('reviewed-release', 'refs/heads/main', 'U', 'R', True)):
        expected = 'R' if event == 'reviewed-release' else event_sha
        bound = checkout == expected
        print(event, ref, f'event={event_sha} checkout={checkout} expected={expected}',
              *schedule(event, ok and bound, reviewed=event == 'reviewed-release'))
        require(bound == (checkout != 'A'), 'wrong checkout binding')


def reproducible(root):
    def build(work, stamp):
        work.mkdir()
        dependency = GOOD
        require(digest(dependency) == (ROOT / 'labs/fixtures/body.sha256').read_text().strip(),
                'input pin mismatch')
        out = work / 'delivery.zip'
        with ZipFile(out, 'w') as archive:
            entry = ZipInfo('delivery.txt', stamp)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, dependency)
        return out.read_bytes()

    epoch = (1980, 1, 1, 0, 0, 0)
    a = build(root / 'a', epoch)
    b = build(root / 'b', (2020, 1, 1, 0, 0, 0))
    c = build(root / 'c', epoch)
    require(digest(a) != digest(b) and a == c, 'negative or repaired build failed')
    print('DIFFERENT with variable timestamps; IDENTICAL after pinning', digest(a))


def gitlab():
    def trace(source, *, protected=False, omit_web_producer=False, checks_pass=True):
        require(source in {'merge_request_event', 'push', 'web'}, 'workflow rejects source')
        jobs = ['checks']
        if source == 'push' or source == 'web' and not omit_web_producer:
            jobs.append('evidence')
        deploy = 'dev' if source == 'push' else 'prod-sim' if source == 'web' and protected else None
        if deploy:
            require('evidence' in jobs, 'deployment requires excluded evidence producer')
            jobs.append(deploy if checks_pass else deploy + ':SKIP')
        return jobs

    rejected('deployment requires excluded evidence producer',
             lambda: trace('web', protected=True, omit_web_producer=True))
    for source, protected, passed, expected in (
            ('merge_request_event', False, True, ['checks']),
            ('push', True, False, ['checks', 'evidence', 'dev:SKIP']),
            ('web', False, True, ['checks', 'evidence']),
            ('web', True, True, ['checks', 'evidence', 'prod-sim'])):
        jobs = trace(source, protected=protected, checks_pass=passed)
        require(jobs == expected, 'translated job graph differs')
        print(source, 'protected' if protected else 'unprotected', *jobs)


def identity(lab):
    prior = lab.prod
    saved = lab.registry.pop(prior.digest)
    rejected('artifact missing or changed', lambda: lab.artifact(prior.digest))
    lab.registry[prior.digest] = saved + b'\n'
    rejected('artifact missing or changed', lambda: lab.artifact(prior.digest))
    lab.registry[prior.digest] = saved
    require(lab.artifact(prior.digest)['source'] == prior.source, 'wrong provenance')
    print('PASS retained digest resolves to baseline source')


def oci():
    manifests = {}
    for arch in ('arm64', 'amd64'):
        config = digest(encoded({'architecture': arch, 'os': 'linux'}))
        manifest = digest(encoded({'config': config, 'layers': [digest(GOOD)]}))
        manifests[arch] = manifest
        print(f'linux/{arch}: manifest={manifest} config={config}')
    index = digest(encoded(manifests))
    require(len({index, *manifests.values()}) == 3, 'descriptors not distinguished')
    reviewed = (index, manifests['amd64'])

    def verify(subject):
        require(subject == reviewed, 'platform subject differs')

    rejected('platform subject differs', lambda: verify((index, manifests['arm64'])))
    verify((index, manifests['amd64']))
    print(f'PASS index={index} and reviewed platform; illustrative descriptor bytes, not a registry')


def plan_approval():
    def approve(plan, state, now):
        return digest(plan), state, now + timedelta(minutes=15)

    def verify(ticket, plan, state, now):
        subject, reviewed_state, expiry = ticket
        require(now < expiry and reviewed_state == state and subject == digest(plan), 're-review plan')

    original = b'{"retention_days":30}'
    replacement = b'{"retention_days":31}'
    old = approve(original, 'state-41', START)
    rejected('re-review plan', lambda: verify(old, original, 'state-42', START))
    rejected('re-review plan', lambda: verify(old, original, 'state-41', old[-1]))
    rejected('re-review plan', lambda: verify(old, replacement, 'state-41', START))
    new = approve(replacement, 'state-42', START + INTERVAL)
    verify(new, replacement, 'state-42', START + INTERVAL)
    print('PASS replacement bytes, state and new approval; no apply')


def quality(root):
    exe = root / 'records'
    run('cc', '-std=c17', '-Wall', '-Wextra', '-Werror', '-pedantic',
        str(ROOT / 'labs/records.c'), '-o', str(exe), cwd=root)
    cases = {'good': GOOD, 'duplicate': (ROOT / 'labs/fixtures/duplicate.txt').read_bytes(),
             'reordered': (ROOT / 'labs/fixtures/reordered.txt').read_bytes(),
             'nul': (ROOT / 'labs/fixtures/nul.txt').read_bytes(),
             'no-terminal-lf': GOOD.removesuffix(b'\n'), 'crlf': GOOD.replace(b'\n', b'\r\n'),
             'extra-line': GOOD + b'\n', 'missing': b'101\n102\n'}
    for name, body in cases.items():
        ok = name in {'good', 'reordered', 'no-terminal-lf'}
        file = root / 'body.txt'
        file.write_bytes(body)
        result = run('sh', '-c', '"$1" < "$2"', 'fixture', str(exe), str(file),
                     cwd=root, status=0 if ok else 1)
        require(valid_body(body) == ok and (result == b'VALID BODY\n') == ok,
                f'{name}: fixture verdict differs')
        print(name, 'PASS' if ok else 'REJECT')


def rollout():
    sample = Sample(START, START, START + timedelta(minutes=1), GOOD)
    windows = [replace(sample, interval=START + i * timedelta(minutes=10),
                       observed_interval=START + i * timedelta(minutes=10),
                       visible=sample.visible + i * timedelta(minutes=10)) for i in range(3)]
    retries = [replace(sample, attempt=i) for i in range(1, 4)]
    require(canary([]) == 'HOLD' and canary(retries) == 'HOLD'
            and canary(windows) == 'PASS', 'sample counting failed')
    require(canary([replace(sample, visible=START + timedelta(minutes=10))]) == 'ABORT',
            'deadline should exclude equality')
    require(check_sample(replace(sample, observed_interval=START - timedelta(minutes=10))) ==
            'STALE OR WRONG KEY', 'valid bytes accepted for stale interval')
    require(21 * 200 <= 4320 < 22 * 200, 'objective boundary incorrect')
    print('HOLD zero / three retries; PASS three keys; ABORT at deadline; 21 allowed, 22 breach')


def reconcile(lab):
    repo = lab.repo.parent / 'desired'
    repo.mkdir()
    git(repo, 'init', '-q', '-b', 'main', '--template=')
    observed = {'digest': lab.dev, 'config': 'cfg-bad'}
    declared = {'digest': lab.prod.digest, 'config': lab.prod.config}
    commit(repo, 'Declare baseline', **{'deployment.json': json.dumps(declared)})
    def sync():
        observed.clear()
        observed.update(json.loads(git(repo, 'show', 'HEAD:deployment.json')))

    require(observed != declared, 'drift not introduced')
    print('OUT OF SYNC: live image and config differ')
    sync()
    require(observed == declared, 'live-only drift not reconciled')
    candidate = lab.candidate(('PR-11',), config='cfg-bad')
    next_state = {'digest': candidate.digest, 'config': candidate.config}
    change = commit(repo, 'Declare candidate', **{'deployment.json': json.dumps(next_state)})
    sync()
    require(observed == next_state and check_sample(lab.reader(candidate)) == 'INVALID BODY',
            'expected synced candidate with invalid delivery')
    observed.update(declared)
    sync()
    require(observed == next_state, 'manual rollback unexpectedly survived reconciliation')
    print('SYNCED but INVALID BODY: a live-only rollback did not change the declaration')
    git(repo, 'revert', '--no-edit', change)
    sync()
    require(observed == declared and check_sample(lab.reader(lab.prod)) == 'GOOD', 'revert failed')
    print('SYNCED: reverted desired state restored both fields; reader GOOD')


def supply(lab):
    release = lab.prod
    provenance = {'subject': release.digest, 'builder': 'fixture-builder', 'source': release.source}
    dependency = (ROOT / 'labs/fixtures/body.sha256').read_text().strip()
    require(digest(GOOD) == dependency, 'dependency lock mismatch')
    subject = {'type': 'application', 'name': 'delivery-fixture',
               'hashes': [{'alg': 'SHA-256', 'content': release.digest.split(':')[1]}]}
    component = {'type': 'file', 'name': 'body.txt',
                 'hashes': [{'alg': 'SHA-256', 'content': dependency.split(':')[1]}]}
    sbom = {'bomFormat': 'CycloneDX', 'specVersion': '1.6', 'version': 1,
            'metadata': {'component': subject}, 'components': [component]}

    def verify(token, attestation, inventory):
        issuer, audience, scope, expires = token
        require((issuer, audience, scope) == ('lab-ci', 'lab-registry', 'delivery:publish')
                and START < expires <= START + timedelta(minutes=5), 'identity policy')
        require(attestation == provenance and inventory == sbom, 'evidence policy')
        lab.artifact(attestation['subject'])

    token = ('lab-ci', 'lab-registry', 'delivery:publish', START + timedelta(minutes=5))
    rejected('identity policy', lambda: verify((*token[:3], START), provenance, sbom))
    rejected('evidence policy', lambda: verify(token, provenance, {**sbom, 'components': ['floating']}))
    rejected('evidence policy', lambda: verify(token, {**provenance, 'subject': lab.dev}, sbom))
    verify(token, provenance, sbom)
    print('PASS simulated identity, pinned inventory, subject and artifact bytes')
    print(json.dumps(sbom, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    offline = {'ci': ci, 'gitlab': gitlab, 'oci': oci, 'plan': plan_approval, 'rollout': rollout}
    parser.add_argument('exercise', choices=[*offline, 'build', 'identity', 'quality', 'gitops', 'supply'])
    choice = parser.parse_args().exercise
    with TemporaryDirectory(prefix='cicd-experiment-') as temp:
        root = Path(temp)
        if choice in offline:
            offline[choice]()
        elif choice == 'build':
            reproducible(root)
        elif choice == 'quality':
            quality(root)
        else:
            {'identity': identity, 'gitops': reconcile, 'supply': supply}[choice](Lab(root))
