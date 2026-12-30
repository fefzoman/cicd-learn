"""Local release model: real Git and bytes; simulated registry and deployment."""
import argparse
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import time

from common import ROOT, commit, git, require
from reader import INTERVAL, exchange, verdict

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
    build_id: int
    selection_revision: str = ''


@dataclass(frozen=True)
class Sample:
    interval: datetime
    observed_interval: datetime
    visible: datetime
    body: bytes
    source: str = SOURCE
    attempt: int = 1


@dataclass(frozen=True)
class Round:
    release: Release
    cohort: str
    opening: datetime

    @property
    def windows(self):
        return tuple(self.opening + i * INTERVAL for i in range(3))

    @property
    def cutoff(self):
        return self.opening + 3 * INTERVAL


def check_sample(sample):
    if (not isinstance(sample, Sample) or type(sample.attempt) is not int
            or sample.attempt < 1):
        return 'MALFORMED'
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
        self.builds = {}
        self.build_count = 0
        self.samples = {}
        self._rounds = {}
        self._receipts = {}
        self._decisions = {}
        self._canary_lock = Lock()
        self.configs = {'cfg-1': 'ordered', 'cfg-2': 'reverse', 'cfg-bad': 'duplicate'}
        self.base = commit(self.repo, 'v1 baseline', **{'body.txt': GOOD.decode()})
        baseline = self.build(self.base)
        self.prod = Release(self.base, self.base, (), baseline, 'cfg-1', 'v1.0.0', self.build_count)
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
        self.builds[self.build_count] = (source, key)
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

    def selection_revision(self, selected):
        return digest(encoded({i: self.changes[i].__dict__ for i in selected}))

    def candidate(self, selected, config='cfg-2'):
        source = self.materialize(self.prod.source, selected)
        artifact = self.build(source)
        return Release(self.prod.source, source, selected, artifact, config, 'v1.1.0',
                       self.build_count, self.selection_revision(selected))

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
        require(release.selection_revision == self.selection_revision(release.selected),
                'selection metadata differs')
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
        require(self.builds.get(release.build_id) == (release.source, release.digest),
                'build identity differs')
        receipt = self.samples.get(release)
        require(receipt is not None and receipt.interval == START and check_sample(receipt) == 'GOOD',
                'staging receipt absent or failed')

    def open_canary(self, release, opening):
        with self._canary_lock:
            require(check_sample(Sample(opening, opening, opening, GOOD)) == 'GOOD',
                    'opening must be a scheduled UTC boundary')
            prior = [key for key, spec in self._rounds.items() if spec.release == release]
            if prior:
                last = prior[-1]
                require(self._decisions.get(last, (None,))[0] == 'ABORT'
                        and opening >= max(self._rounds[last].cutoff, self._decisions[last][1]),
                        'retest requires a closed abort and a new window')
            key = object()
            self._rounds[key] = Round(release, 'inventory-canary', opening)
            self._receipts[key] = []
            return key

    def observe_canary(self, round_id, interval):
        with self._canary_lock:
            require(round_id in self._rounds, 'unknown canary round')
            require(round_id not in self._decisions, 'canary round closed')
            receipt = (self.reader(self._rounds[round_id].release, interval)
                       if isinstance(interval, datetime) else None)
            if isinstance(receipt, Sample):
                receipt = replace(receipt, attempt=len(self._receipts[round_id]) + 1)
            self._receipts[round_id].append(receipt)
            return receipt

    def promote(self, release, reviewed, round_id, *, now, samples=()):
        with self._canary_lock:
            spec = self._rounds.get(round_id)
            require(spec is not None and release == spec.release == reviewed,
                    'canary round not bound to reviewed candidate')
            receipts = self._receipts[round_id]
            require(all(isinstance(receipt, Sample) and any(receipt is recorded for recorded in receipts)
                        for receipt in samples),
                    'canary evidence not bound to round')
            require(isinstance(now, datetime) and now.utcoffset() == timedelta(0)
                    and now >= spec.opening, 'invalid decision clock')
            if round_id in self._decisions:
                return self._decisions[round_id][0]
            bad = any(check_sample(s) != 'GOOD' or s.interval not in spec.windows
                      or s.visible >= spec.cutoff or s.visible > now for s in receipts)
            if not bad and now < spec.cutoff:
                return 'HOLD'
            decision = 'PASS' if not bad and {s.interval for s in receipts} == set(spec.windows) else 'ABORT'
            if decision == 'PASS':
                self.gate(release, reviewed)
                git(self.repo, 'tag', '-a', release.tag, '-m', 'Reviewed candidate', release.source)
                self.prod = release
            self._decisions[round_id] = (decision, now)
            return decision

    def canary_evidence(self, round_id):
        with self._canary_lock:
            spec = self._rounds[round_id]
            decision, now = self._decisions[round_id]
            return {'candidate': spec.release.source, 'digest': spec.release.digest,
                    'config': spec.release.config, 'cohort': spec.cohort,
                    'opening': spec.opening.isoformat(), 'cutoff': spec.cutoff.isoformat(),
                    'expected_windows': [window.isoformat() for window in spec.windows],
                    'decision': decision, 'decided_utc': now.isoformat(),
                    'receipts': [sample_evidence(s) for s in self._receipts[round_id]]}


def sample_evidence(sample):
    result = check_sample(sample)
    if result in {'MALFORMED', 'WRONG UTC'}:
        return {'error': result}
    return exchange(SOURCE, sample.interval, str(sample.attempt), sample.visible,
                    sample.body, result)


def integrated(root):
    extended = root / 'extended'
    extended.mkdir()
    selection = Lab(extended, extended=True)
    rejected('partial group', lambda: selection.candidate(('PR-15',)))
    group = selection.candidate(('PR-11', 'PR-13', 'PR-15'))
    selection.stage(group)
    selection.gate(group, group)
    print('PASS complete group from last release, without unrelated changes')
    hotfix = replace(selection.candidate(('PR-14',)), tag='v1.0.1')
    require('fix.txt' in selection.artifact(hotfix.digest)['files'] and
            'extra.txt' not in selection.artifact(hotfix.digest)['files'], 'hotfix picked up main')
    selection.stage(hotfix)
    hotfix_round = selection.open_canary(hotfix, START)
    for i in range(3):
        selection.observe_canary(hotfix_round, START + i * INTERVAL)
    require(selection.promote(hotfix, hotfix, hotfix_round, now=START + 3 * INTERVAL) == 'PASS',
            'hotfix did not promote')
    rejected('stale baseline', lambda: selection.gate(group, group))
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
    first = lab.open_canary(candidate, START)
    decide = lambda key, now, **kw: lab.promote(candidate, candidate, key, now=now, **kw)
    require(decide(first, START) == 'HOLD' and lab.prod == previous,
            'empty canary passed')
    samples = [lab.observe_canary(first, START + i * INTERVAL) for i in range(2)]
    require(decide(first, START + 2 * INTERVAL) == 'HOLD', 'small canary passed')
    samples.append(lab.observe_canary(first, START + 2 * INTERVAL))
    lab.observe_canary(first, START + 3 * INTERVAL + timedelta(minutes=1))
    aborted_at = START + 3 * INTERVAL + timedelta(minutes=2)
    require(decide(first, aborted_at) == decide(first, aborted_at, samples=samples) == 'ABORT'
            and lab.prod == previous, 'omitted failure changed decision')
    git(lab.repo, 'show-ref', '--verify', '--quiet', f'refs/tags/{candidate.tag}', status=1)
    opening = START + 4 * INTERVAL
    second = lab.open_canary(candidate, opening)
    rejected('canary evidence not bound to round',
             lambda: decide(second, opening, samples=samples))
    for i in range(3):
        lab.observe_canary(second, opening + i * INTERVAL)
    require(decide(second, opening + 3 * INTERVAL) == 'PASS', 'valid canary did not promote')
    require(lab.prod.digest == candidate.digest and lab.build_count == builds, 'promotion rebuilt')
    require(git(lab.repo, 'rev-parse', f'{candidate.tag}^{{}}') == candidate.source, 'tagged wrong commit')
    print('HOLD 0/2 opportunities; ABORT with 09:31 evidence; new round PASS; promoted staged digest')

    # Simulate out-of-band drift after deployment, not an authorized release.
    lab.prod = replace(lab.prod, config='cfg-bad')
    incident_start = time.monotonic()
    incident_window = opening + 3 * INTERVAL
    broken = check_sample(lab.reader(lab.prod, incident_window))
    require(broken == 'INVALID BODY', 'incident invisible to reader')
    lab.artifact(previous.digest)
    lab.prod = previous
    recovered = lab.reader(lab.prod, incident_window + INTERVAL)
    elapsed = time.monotonic() - incident_start
    confirmations = [lab.reader(lab.prod, incident_window + i * INTERVAL) for i in (2, 3)]
    checks = [check_sample(s) for s in confirmations]
    require(check_sample(recovered) == 'GOOD' and checks == ['GOOD', 'GOOD']
            and elapsed < 1200 and lab.prod == previous,
            'rollback did not restore delivery within threshold')
    print(f'RECOVERED prior image and config in {elapsed:.3f}s local wall time; two simulated windows GOOD')
    manifest = {**candidate.__dict__, 'changes': {i: lab.changes[i].__dict__ for i in candidate.selected}}
    return {'simulation': True, 'manifest': manifest,
            'group_rehearsal': {'selected': group.selected,
                'changes': {i: selection.changes[i].__dict__ for i in group.selected},
                'old_baseline': group.base, 'stale_after_hotfix': group.base != selection.prod.source},
            'hotfix_rehearsal': {'selected': hotfix.selected, 'tag': hotfix.tag,
                'tag_target': git(selection.repo, 'rev-parse', f'{hotfix.tag}^{{}}'),
                'files': sorted(selection.snapshot(hotfix.source))},
            'stage': {'digest': candidate.digest, 'config': candidate.config,
                      'build_id': candidate.build_id,
                      'reader': check_sample(lab.samples[candidate]), 'source': candidate.source,
                      'visible': lab.samples[candidate].visible.isoformat()},
            'dev_digest': lab.dev, 'prod_sim_digest_before_rollback': candidate.digest,
            'prod_sim_build_before_rollback': candidate.build_id,
            'prod_sim_config_before_rollback': candidate.config,
            'manifest_revision': digest(encoded(manifest)),
            'canary_rounds': [lab.canary_evidence(key) for key in (first, second)],
            'negative_controls': {'bad_body': broken, 'no_samples': 'HOLD', 'two_samples': 'HOLD'},
            'tag_target': candidate.source, 'selected_files': sorted(lab.snapshot(candidate.source)),
            'rollback': {'release': previous.__dict__, 'reader': checks, 'local_seconds': elapsed,
                         'first_verified': sample_evidence(recovered),
                         'confirmations': [sample_evidence(s) for s in confirmations]}}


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
