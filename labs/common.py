"""Run bounded subprocesses inside disposable lab workspaces."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd, env=None, status=0, timeout=30):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True,
                            timeout=timeout)
    if result.returncode != status:
        raise RuntimeError(f"{args[0]}: expected exit {status}, got {result.returncode}: "
                           f"{(result.stderr or result.stdout).decode(errors='replace')}")
    return result.stdout


def git(repo, *args, status=0, raw=False):
    # No inherited repository, configuration, credentials, filters or hooks.
    env = {k: os.environ[k] for k in ('PATH', 'SYSTEMROOT', 'TMPDIR') if k in os.environ}
    env.update(HOME=str(repo.parent), GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0',
               GIT_AUTHOR_NAME='Lab', GIT_COMMITTER_NAME='Lab',
               GIT_AUTHOR_EMAIL='lab@example.invalid', GIT_COMMITTER_EMAIL='lab@example.invalid')
    data = run('git', '-c', f'core.hooksPath={os.devnull}', *args, cwd=repo, env=env, status=status)
    return data if raw else data.decode().strip()


def commit(repo, message, **files):
    for name, body in files.items():
        (repo / name).write_text(body, encoding='utf-8')
    git(repo, 'add', '--all')
    git(repo, 'commit', '-qm', message)
    return git(repo, 'rev-parse', 'HEAD')


def require(condition, message):
    if not condition:
        raise ValueError(message)
