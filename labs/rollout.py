"""Opt-in Helm and Kubernetes rehearsal on a fresh local Minikube profile."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import signal
from tarfile import open as tar_open
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from common import ROOT, commit, git, require, run
from integration import build_image, docker_base
from reader import INTERVAL, exchange, verdict
from release import digest
from serve import scheduled

PROBE = """
import json, urllib.request
def get(path):
    return urllib.request.urlopen('http://127.0.0.1:8080/' + path, timeout=3)
with get('health') as health, get('report') as report:
    print(json.dumps([health.status, report.status, report.headers['X-Inventory-Source'],
                      report.headers['X-Scheduled-UTC'], report.read(13).hex()]))
"""


def checked_report(response, expected, observed, attempt):
    health, status, source, window, raw = response
    require(health == status == 200, 'fixture did not return healthy HTTP')
    body = bytes.fromhex(raw)
    delivery = verdict('inventory', expected, source, datetime.fromisoformat(window), observed, body)
    return exchange('inventory', expected, attempt, observed, body, delivery)


def utc():
    return datetime.now(timezone.utc)


def rollout(root, log):
    for command in ('docker', 'minikube', 'helm', 'git'):
        require(shutil.which(command), f'missing local prerequisite: {command}')
    docker_base(root)
    name = 'cicd-rollout-' + uuid4().hex[:12]
    image = f'{name}:fixture'
    kubeconfig = root / 'kubeconfig'
    kubeconfig.touch(mode=0o600)
    env = {key: os.environ[key] for key in ('PATH', 'HOME', 'TMPDIR') if key in os.environ}
    env.update(KUBECONFIG=str(kubeconfig), MINIKUBE_WANTUPDATENOTIFICATION='false')
    mk = lambda *args, timeout=60: run('minikube', '-p', name, *args, cwd=root, env=env, timeout=timeout)
    kube = lambda *args: mk('kubectl', '--', '--context', name, '-n', name,
                            '--request-timeout=100s', *args, timeout=110)
    helm = lambda *args: run('helm', '--kube-context', name, '-n', name,
                            *args, cwd=root, env=env, timeout=110)

    def record(**entry):
        print(json.dumps(entry), file=log, flush=True)
        print(entry['step'], flush=True)

    repo = root / 'desired'
    repo.mkdir()
    git(repo, 'init', '-q', '-b', 'main', '--template=')
    baseline = {'image': image, 'configuration': 'cfg-1'}
    commit(repo, 'Declare baseline', **{'values.json': json.dumps(baseline)})
    chart = str(ROOT / 'examples/rollout-chart')

    def snapshot(step):
        kube('rollout', 'status', 'deployment/inventory', '--timeout=90s')
        pods = json.loads(kube('get', 'pods', '-l', 'app=inventory', '-o', 'json'))['items']
        [pod] = [p for p in pods if not p['metadata'].get('deletionTimestamp')
                 and any(s['ready'] for s in p.get('status', {}).get('containerStatuses', []))]
        [container] = pod['status']['containerStatuses']
        [workload] = pod['spec']['containers']
        [configuration] = workload['env']
        values = json.loads(git(repo, 'show', 'HEAD:values.json'))
        require(configuration['value'] == values['configuration']
                and workload['image'] == values['image'], 'Pod differs from declared pair')
        identity = container['imageID']
        runtime, container_id = container['containerID'].split('://', 1)
        require(runtime == 'docker' and len(container_id) == 64
                and all(c in '0123456789abcdef' for c in container_id), 'unexpected container ID')
        config_id = mk('ssh', '--', "docker", "inspect", "--format", "'{{.Image}}'",
                       container_id).decode().strip()
        require(identity and config_id == built_id, f'runtime config ID differs: {config_id}')
        record(step=step, git_revision=git(repo, 'rev-parse', 'HEAD'),
               values=json.loads(helm('get', 'values', 'inventory', '--all', '-o', 'json')),
               manifest=helm('get', 'manifest', 'inventory').decode(),
               history=json.loads(helm('history', 'inventory', '-o', 'json')),
               pod=pod['metadata']['name'], image_id=identity,
               runtime_config_id=config_id, built_config_id=built_id)

    def reconcile(step, *policy):
        path = root / 'values.json'
        path.write_text(git(repo, 'show', 'HEAD:values.json'))
        helm('upgrade', '--install', 'inventory', chart, '-f', str(path),
             '--create-namespace', '--wait', '--timeout=90s', *policy)
        snapshot(step)

    def read(step, result):
        expected = scheduled(utc())
        response = json.loads(kube('exec', 'deployment/inventory', '--', 'python', '-c', PROBE))
        receipt = checked_report(response, expected, utc(), step)
        record(step=step, http_status=response[:2], receipt=receipt)
        require(receipt['delivery_verdict'] == result, f'{step}: {receipt["delivery_verdict"]}')
        return expected

    with ExitStack() as cleanup:
        build_image(root, image)
        cleanup.callback(run, 'docker', 'image', 'rm', image, cwd=root)
        archive = root / 'image.tar'
        run('docker', 'image', 'save', '-o', str(archive), image, cwd=root, timeout=120)
        with tar_open(archive) as saved:
            [manifest] = json.load(saved.extractfile('manifest.json'))
            built_id = digest(saved.extractfile(manifest['Config']).read())
        record(step='profile', profile=name)
        cleanup.callback(mk, 'delete', timeout=120)
        mk('start', '--driver=docker', '--container-runtime=docker', '--cpus=2', '--memory=3072',
           '--kubernetes-version=v1.35.1', '--auto-update-drivers=false',
           '--keep-context=false', '--wait-timeout=240s', timeout=360)
        mk('image', 'load', str(archive), timeout=120)
        reconcile('baseline')
        read('baseline-reader', 'GOOD')
        bad = commit(repo, 'Declare bad configuration',
                     **{'values.json': json.dumps({**baseline, 'configuration': 'cfg-bad'})})
        reconcile('bad-config')
        detected = time.monotonic()
        read('detected', 'INVALID BODY')
        kube('rollout', 'undo', 'deployment/inventory')
        kube('rollout', 'status', 'deployment/inventory', '--timeout=90s')
        read('manual-undo', 'GOOD')
        helm4 = helm('version', '--template', '{{.Version}}').startswith(b'v4.')
        if helm4:
            try:
                reconcile('unexpected-uncontested-write')
            except RuntimeError as exc:
                require('conflict' in str(exc) and 'CONFIG_REVISION' in str(exc), str(exc))
                record(step='field-ownership-conflict', field='CONFIG_REVISION')
            else:
                raise ValueError('expected a field ownership conflict after Deployment undo')
        reconcile('controller-reapplies-bad-declaration', *(['--force-conflicts'] if helm4 else []))
        read('drift-returned', 'INVALID BODY')
        git(repo, 'revert', '--no-edit', bad)
        reconcile('reverted-declaration')
        previous = read('first-verified', 'GOOD')
        elapsed = time.monotonic() - detected
        record(step='mitigation', elapsed_seconds=elapsed, objective_seconds=1200)
        require(elapsed < 1200, 'first verified recovery missed 20 minutes')
        for i in (1, 2):
            following = previous + INTERVAL
            # Wait for distinct real UTC windows, not additional reads of the same key.
            delay = (following - utc()).total_seconds()
            require(-30 <= delay <= 600, 'clock changed or confirmation window missed')
            time.sleep(max(0, delay) + 2)
            previous = read(f'confirmation-{i}', 'GOOD')
            require(previous == following, 'confirmation did not cover the next opportunity')
    record(step='complete', observed_kubernetes=True, observed_argo=False)


if __name__ == '__main__':
    def terminate(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True, help='new JSONL file (never overwritten)')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='cicd-rollout-') as directory, args.evidence.open('x') as output:
        rollout(Path(directory), output)
