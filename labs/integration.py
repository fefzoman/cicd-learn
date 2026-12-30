"""Explicit opt-in integrations: no cluster, providers, registry push or pulls."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from common import ROOT, require, run


def helm(root):
    chart = ROOT / 'examples/chart'
    args = ('helm', 'template', 'delivery', str(chart), '--namespace', 'prod-sim')
    run('helm', 'lint', str(chart), '--strict', cwd=root)
    before = run(*args, cwd=root)
    changed = run(*args, '-f', str(chart / 'candidate.yaml'), cwd=root)
    run(*args, '--set-string', 'image.digest=latest', cwd=root, status=1)
    restored = run(*args, cwd=root)
    for rendered, digit, config in ((before, b'1', b'cfg-1'), (changed, b'2', b'cfg-2')):
        require(b'@sha256:' + digit * 64 + b'"' in rendered and
                b'delivery.example.invalid/configuration: "' + config + b'"' in rendered and
                b'namespace: prod-sim' in rendered, 'rendered deployment does not bind digest/config')
    require(before == restored and before != changed, 'render rollback mismatch')
    print('PASS Helm lint, reject tag, diff candidate and render exact prior pair')


def terraform(root):
    local = {'PATH': os.environ['PATH'], 'HOME': str(root),
             'TF_IN_AUTOMATION': '1', 'TF_CLI_CONFIG_FILE': str(root / 'empty.tfrc')}
    (root / 'empty.tfrc').touch()
    source = ROOT / 'examples/terraform/main.tf'
    (root / 'main.tf').write_bytes(source.read_bytes())
    tf = lambda *args, status=0: run('terraform', *args, cwd=root, env=local, status=status)
    tf('fmt', '-check', str(source))
    tf('init', '-backend=false', '-input=false')
    tf('validate')
    tf('plan', '-input=false', '-var=retention_days=6', status=1)
    tf('plan', '-input=false', '-detailed-exitcode', '-out=reviewed.plan', status=2)
    plan = json.loads(tf('show', '-json', 'reviewed.plan'))
    [change] = plan['resource_changes']
    require(change['address'] == 'terraform_data.registry_contract'
            and change['change']['actions'] == ['create']
            and change['change']['after']['input']['retention_days'] == 30, 'unexpected plan')
    require(not (root / 'terraform.tfstate').exists(), 'plan mutated local state')
    print('PASS Terraform fmt, validate, reject six days, show a 30-day plan; no apply')


def docker_base(root):
    require(run('docker', 'context', 'show', cwd=root).strip().decode()
            in {'desktop-linux', 'default'}, 'select a local Docker context first')
    require(not os.environ.get('DOCKER_HOST') and not os.environ.get('DOCKER_CONTEXT'),
            'unset Docker endpoint overrides')
    endpoint = run('docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}',
                   cwd=root).decode().strip()
    require(endpoint.startswith('unix://'), 'Docker endpoint is not a local Unix socket')
    base = next(line.split('=', 1)[1] for line in
                (ROOT / 'examples/Dockerfile').read_text().splitlines() if line.startswith('ARG BASE='))
    run('docker', 'image', 'inspect', base, cwd=root)
    return base


def build_image(root, tag):
    docker_base(root)
    run('docker', 'build', '--network=none', '--pull=false', '-f', 'examples/Dockerfile',
        '-t', tag, '.', cwd=ROOT, timeout=120)


def docker(root):
    tag = f'cicd-learn-{root.name}:local'
    built = False
    try:
        build_image(root, tag)
        built = True
        prefix = ('docker', 'run', '--rm', '--pull=never', '--network=none', '--memory=128m',
                  '--pids-limit=32', '--cpus=1', '--read-only', '--cap-drop=ALL',
                  '--security-opt=no-new-privileges')
        require(run(*prefix, tag, cwd=root) == b'VALID BODY\n', 'image body invalid')
        bad = ROOT / 'labs/fixtures/duplicate.txt'
        run(*prefix, '--mount', f'type=bind,source={bad},target=/app/bad.txt,readonly',
            tag, '/app/bad.txt', status=1, cwd=root)
        uid = run(*prefix, '--entrypoint', 'id', tag, '-u', cwd=root).strip()
        layers = json.loads(run('docker', 'image', 'inspect', tag, '--format',
                                '{{json .RootFS.Layers}}', cwd=root))
        require(uid == b'65532' and bool(layers), 'wrong runtime user or missing layers')
        print(f'PASS Docker: UID {uid.decode()}, {len(layers)} filesystem layers; duplicate rejected')
    finally:
        if built:
            run('docker', 'image', 'rm', tag, cwd=root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', choices=['helm', 'terraform', 'docker'])
    choice = parser.parse_args().tool
    with TemporaryDirectory(prefix='lab-') as directory:
        {'helm': helm, 'terraform': terraform, 'docker': docker}[choice](Path(directory))
