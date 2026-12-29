"""Local release model: real Git and bytes; simulated registry and deployment."""
import argparse
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from common import ROOT, commit, git, require
from reader import INTERVAL, verdict

START = datetime(2030, 1, 1, 9, tzinfo=timezone.utc)
SOURCE = 'inventory'
GOOD = (ROOT / 'labs/fixtures/good.txt').read_bytes()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')


def digest(data):
    return 'sha256:' + sha256(data).hexdigest()


@dataclass(frozen=True)
class Change:
    commit: str
    label: str
    group: str = ''


@dataclass(frozen=True)
class Release:
    base: str
    source: str
    selected: tuple[str, ...]
    digest: str
    config: str
    tag: str


@dataclass(frozen=True)
class Sample:
    interval: datetime
    observed_interval: datetime
    visible: datetime
    body: bytes
    source: str = SOURCE
    attempt: int = 1


def check_sample(sample):
    return verdict(SOURCE, sample.interval, sample.source, sample.observed_interval,
                   sample.visible, sample.body)


def canary(samples):
    if any(check_sample(s) != 'GOOD' for s in samples):
        return 'ABORT'
    return 'PASS' if len({s.interval for s in samples}) >= 3 else 'HOLD'


def rejected(reason, operation):
    try:
        operation()
    except ValueError as exc:
        require(str(exc) == reason, f'expected {reason}, got {exc}')
        print('REJECT', reason)
    else:
        raise ValueError('negative control passed: ' + reason)


class Lab:
    def __init__(self, root, *, extended=False):
        self.repo = root / 'git'
        self.repo.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main', '--template=')
        self.registry = {}
        self.build_count = 0
        self.samples = {}
        self.canary_receipts = set()
        self.configs = {'cfg-1': 'ordered', 'cfg-2': 'reverse', 'cfg-bad': 'duplicate'}
        self.base = commit(self.repo, 'v1 baseline', **{'body.txt': GOOD.decode()})
        self.prod = Release(self.base, self.base, (), self.build(self.base), 'cfg-1', 'v1.0.0')
        git(self.repo, 'tag', '-a', self.prod.tag, '-m', 'Known good', self.base)
        self.main_first = commit(self.repo, 'PR-11 approved', **{'sort.txt': 'lexical\n'})
        self.main_extra = commit(self.repo, 'PR-12 unselected', **{'extra.txt': 'preview\n'})
        self.changes = {
            'PR-11': Change(self.main_first, 'eligible'),
            'PR-12': Change(self.main_extra, ''),
        }
        if extended:
            dep = commit(self.repo, 'PR-13 dependency', **{'schema.txt': 'v2\n'})
            hotfix = commit(self.repo, 'PR-14 hotfix', **{'fix.txt': 'bound retries\n'})
            feature = commit(self.repo, 'PR-15 grouped', **{'feature.txt': 'requires v2\n'})
            self.changes.update({
                'PR-13': Change(dep, 'eligible', 'schema-v2'),
                'PR-14': Change(hotfix, 'eligible'),
                'PR-15': Change(feature, 'eligible', 'schema-v2'),
            })
        self.dev = self.build(git(self.repo, 'rev-parse', 'main'))

    def snapshot(self, source):
        # The lab repository contains only flat, small ASCII text fixtures.
        paths = git(self.repo, 'ls-tree', '--name-only', source).splitlines()
        return {name: git(self.repo, 'show', f'{source}:{name}', raw=True).decode('ascii') for name in paths}

    def build(self, source):
        artifact = encoded({'source': source, 'files': self.snapshot(source)})
        key = digest(artifact)
        self.registry[key] = artifact
        self.build_count += 1
        return key

    def artifact(self, key):
        artifact = self.registry.get(key)
        require(artifact is not None and digest(artifact) == key, 'artifact missing or changed')
        return json.loads(artifact)

    def selection(self, selected):
        require(bool(selected) and len(set(selected)) == len(selected), 'empty or duplicate selection')
        require(all(i in self.changes and self.changes[i].label == 'eligible' for i in selected),
                'missing eligibility')
        for i in selected:
            group = self.changes[i].group
            require(not group or all(j in selected for j, c in self.changes.items() if c.group == group),
                    'partial group')
        require(tuple(i for i in self.changes if i in selected) == selected, 'not in integration order')

    def materialize(self, base, selected):
        self.selection(selected)
        git(self.repo, 'switch', '--detach', base)
        for i in selected:
            git(self.repo, 'cherry-pick', self.changes[i].commit)
        return git(self.repo, 'rev-parse', 'HEAD')

    def candidate(self, selected, config='cfg-2'):
        source = self.materialize(self.prod.source, selected)
        return Release(self.prod.source, source, selected, self.build(source), config, 'v1.1.0')

    def reader(self, release, interval=START, delay=1):
        files = self.artifact(release.digest)['files']
        rows = files['body.txt'].splitlines()
        mode = self.configs[release.config]
        if mode == 'reverse':
            rows.reverse()
        if mode == 'duplicate':
            rows = ['101', '102', '102']
        return Sample(interval, interval, interval + timedelta(minutes=delay),
                      ('\n'.join(rows) + '\n').encode())

    def stage(self, release):
        self.samples[release] = self.reader(release)

    def gate(self, release, reviewed):
        require(release == reviewed, 'manifest differs from reviewed bytes')
        require(release.base == self.prod.source, 'stale baseline')
        self.selection(release.selected)
        expected = self.materialize(release.base, release.selected)
        require(git(self.repo, 'rev-parse', f'{expected}^{{tree}}') ==
                git(self.repo, 'rev-parse', f'{release.source}^{{tree}}'), 'candidate tree differs')
        actual = git(self.repo, 'rev-list', f'{release.base}..{release.source}').splitlines()
        wanted = git(self.repo, 'rev-list', f'{release.base}..{expected}').splitlines()
        require(len(actual) == len(wanted) == len(release.selected), 'candidate ancestry differs')
        for observed, reconstructed in zip(actual, wanted):
            require(len(git(self.repo, 'show', '-s', '--format=%P', observed).split()) == 1
                    and git(self.repo, 'rev-parse', f'{observed}^{{tree}}')
                    == git(self.repo, 'rev-parse', f'{reconstructed}^{{tree}}'),
                    'candidate ancestry differs')
        base = git(self.repo, 'rev-parse', f'{release.source}~{len(actual)}')
        require(base == release.base, 'candidate ancestry differs')
        require(self.artifact(release.digest) == {'source': release.source,
                'files': self.snapshot(release.source)}, 'artifact source differs')
        receipt = self.samples.get(release)
        require(receipt is not None and receipt.interval == START and check_sample(receipt) == 'GOOD',
                'staging receipt absent or failed')

    def observe_canary(self, release, interval):
        receipt = self.reader(release, interval)
        self.canary_receipts.add((release, receipt))
        return receipt

    def promote(self, release, reviewed, samples):
        self.gate(release, reviewed)
        require(all((release, receipt) in self.canary_receipts for receipt in samples),
                'canary evidence not bound to candidate')
        decision = canary(samples)
        if decision == 'PASS':
            git(self.repo, 'tag', '-a', release.tag, '-m', 'Reviewed candidate', release.source)
            self.prod = release
        return decision


def integrated(root):
    extended = root / 'extended'
    extended.mkdir()
    selection = Lab(extended, extended=True)
    rejected('partial group', lambda: selection.candidate(('PR-15',)))
    group = selection.candidate(('PR-11', 'PR-13', 'PR-15'))
    selection.stage(group)
    selection.gate(group, group)
    print('PASS complete group from last release, without unrelated changes')
    hotfix = selection.candidate(('PR-14',))
    require('fix.txt' in selection.artifact(hotfix.digest)['files'] and
            'extra.txt' not in selection.artifact(hotfix.digest)['files'], 'hotfix picked up main')
    selection.stage(hotfix)
    selection.gate(hotfix, hotfix)
    print('PASS hotfix from last release, not main')

    lab = Lab(root)
    previous = lab.prod
    require('extra.txt' in lab.artifact(lab.dev)['files'], 'DEV did not deploy main')
    rejected('missing eligibility', lambda: lab.candidate(('PR-12',)))
    candidate = lab.candidate(('PR-11',))
    rejected('staging receipt absent or failed', lambda: lab.gate(candidate, candidate))
    wrong = replace(candidate, source=git(lab.repo, 'rev-parse', 'main'), digest=lab.dev)
    rejected('candidate tree differs', lambda: lab.gate(wrong, wrong))
    bad = replace(candidate, config='cfg-bad')
    lab.stage(bad)
    require(check_sample(lab.samples[bad]) == 'INVALID BODY', 'duplicate control not detected')
    rejected('staging receipt absent or failed', lambda: lab.gate(bad, bad))
    lab.stage(candidate)
    rejected('manifest differs from reviewed bytes', lambda: lab.gate(candidate, bad))
    builds = lab.build_count
    require(lab.promote(candidate, candidate, []) == 'HOLD' and lab.prod == previous,
            'empty canary passed')
    samples = [lab.observe_canary(candidate, START + i * INTERVAL) for i in range(3)]
    require(lab.promote(candidate, candidate, samples[:2]) == 'HOLD', 'small canary passed')
    git(lab.repo, 'show-ref', '--verify', '--quiet', f'refs/tags/{candidate.tag}', status=1)
    rejected('canary evidence not bound to candidate',
             lambda: lab.promote(candidate, candidate, [replace(samples[0], body=b'invalid')]))
    require(lab.promote(candidate, candidate, samples) == 'PASS', 'valid canary did not promote')
    require(lab.prod.digest == candidate.digest and lab.build_count == builds, 'promotion rebuilt')
    require(git(lab.repo, 'rev-parse', f'{candidate.tag}^{{}}') == candidate.source, 'tagged wrong commit')
    print('HOLD 0/2 opportunities; PASS 3 distinct good opportunities; promoted staged digest')

    # Simulate out-of-band drift after deployment, not an authorized release.
    lab.prod = replace(lab.prod, config='cfg-bad')
    incident_start = time.monotonic()
    broken = check_sample(lab.reader(lab.prod, START + 3 * INTERVAL))
    require(broken == 'INVALID BODY', 'incident invisible to reader')
    lab.artifact(previous.digest)
    lab.prod = previous
    checks = [check_sample(lab.reader(lab.prod, START + i * INTERVAL)) for i in (4, 5)]
    elapsed = time.monotonic() - incident_start
    require(checks == ['GOOD', 'GOOD'] and elapsed < 1200 and lab.prod == previous,
            'rollback did not restore delivery within threshold')
    print(f'RECOVERED prior image and config in {elapsed:.3f}s local wall time; two simulated windows GOOD')
    return {'simulation': True, 'manifest': {**candidate.__dict__,
                'changes': {i: lab.changes[i].__dict__ for i in candidate.selected}},
            'group_rehearsal': {'selected': group.selected,
                'changes': {i: selection.changes[i].__dict__ for i in group.selected}},
            'stage': {'digest': candidate.digest, 'config': candidate.config,
                      'reader': check_sample(lab.samples[candidate]), 'source': candidate.source,
                      'visible': lab.samples[candidate].visible.isoformat()},
            'dev_digest': lab.dev, 'prod_sim_digest_before_rollback': candidate.digest,
            'prod_sim_config_before_rollback': candidate.config,
            'canary': [{'interval': s.interval.isoformat(), 'visible': s.visible.isoformat(),
                        'attempt': s.attempt, 'reader': check_sample(s)} for s in samples],
            'negative_controls': {'bad_body': broken, 'no_samples': 'HOLD', 'two_samples': 'HOLD'},
            'tag_target': candidate.source, 'selected_files': sorted(lab.snapshot(candidate.source)),
            'rollback': {'release': previous.__dict__, 'reader': checks, 'local_seconds': elapsed}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, help='write a new JSON file; never overwrite')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='cicd-release-') as tmp:
        evidence = integrated(Path(tmp))
    if args.evidence:
        with args.evidence.open('x', encoding='utf-8') as output:
            json.dump(evidence, output, indent=2)
            output.write('\n')
