"""CI01: observe the actual object graph and a wrong target."""
from tempfile import TemporaryDirectory
from pathlib import Path
from common import commit, git, require


def observe(repo):
    repo.mkdir()
    git(repo, 'init', '-q', '-b', 'main', '--template=')
    base = commit(repo, 'Baseline', **{'delivery.txt': '101\n102\n103\n'})
    reviewed = commit(repo, 'Improve operator notes', **{'notes.txt': 'Check the reader\n'})
    tip = commit(repo, 'Unrelated change', **{'unselected.txt': 'not reviewed\n'})
    git(repo, 'tag', '-a', 'wrong', '-m', 'Wrong snapshot')
    git(repo, 'switch', '--detach', reviewed)
    git(repo, 'tag', '-a', 'v1.0.0', '-m', 'Reviewed snapshot')
    require(git(repo, 'rev-parse', 'HEAD') == reviewed, 'HEAD did not detach at candidate')
    git(repo, 'symbolic-ref', '-q', 'HEAD', status=1)
    require(git(repo, 'cat-file', '-t', 'v1.0.0') == 'tag', 'missing annotated tag')
    require(git(repo, 'rev-parse', 'v1.0.0^{}') == reviewed, 'wrong release target')
    require(git(repo, 'rev-parse', 'v1.0.0^') == base, 'wrong parent')
    require(git(repo, 'ls-tree', '--name-only', 'wrong').splitlines() ==
            ['delivery.txt', 'notes.txt', 'unselected.txt'], 'negative control missing')
    require(git(repo, 'ls-tree', '--name-only', 'v1.0.0').splitlines() ==
            ['delivery.txt', 'notes.txt'], 'unselected file reached candidate')
    print('main:', tip, '\ndetached HEAD:', reviewed, '\nrelease tree:\n' +
          git(repo, 'ls-tree', 'v1.0.0'))
    print('REJECT wrong: contains unselected.txt\nPASS v1.0.0: reviewed snapshot only')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='cicd-git-') as tmp:
        observe(Path(tmp) / 'repo')
