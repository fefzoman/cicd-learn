"""CI01: observe the actual object graph and a wrong target."""
from tempfile import TemporaryDirectory
from pathlib import Path
from common import git, require
from release import Lab


def observe(root):
    lab = Lab(root)
    repo, base, reviewed, tip = lab.repo, lab.base, lab.main_first, lab.main_extra
    tag = 'v1.1.0'
    git(repo, 'tag', '-a', 'wrong', '-m', 'Wrong snapshot')
    git(repo, 'switch', '--detach', reviewed)
    git(repo, 'tag', '-a', tag, '-m', 'Reviewed snapshot')
    require(git(repo, 'rev-parse', 'HEAD') == reviewed, 'HEAD did not detach at candidate')
    git(repo, 'symbolic-ref', '-q', 'HEAD', status=1)
    require(git(repo, 'cat-file', '-t', tag) == 'tag', 'missing annotated tag')
    require(git(repo, 'rev-parse', tag + '^{}') == reviewed, 'wrong release target')
    require(git(repo, 'rev-parse', tag + '^') == base, 'wrong parent')
    require(git(repo, 'ls-tree', '--name-only', 'wrong').splitlines() ==
            ['body.txt', 'extra.txt', 'sort.txt'], 'negative control missing')
    require(git(repo, 'ls-tree', '--name-only', tag).splitlines() ==
            ['body.txt', 'sort.txt'], 'unselected file reached candidate')
    tree = git(repo, 'rev-parse', f'{reviewed}^{{tree}}')
    twin = git(repo, 'commit-tree', tree, '-p', tip, '-m', 'Same files, different ancestry')
    require(git(repo, 'rev-parse', f'{twin}^{{tree}}') == tree and twin != reviewed
            and git(repo, 'rev-parse', f'{twin}^') == tip, 'tree and commit identities conflated')
    print(f'SAME TREE {tree}; reviewed parent {base}, twin parent {tip}')
    print('main:', tip, '\ndetached HEAD:', reviewed, '\nrelease tree:\n' +
          git(repo, 'ls-tree', tag))
    print(f'REJECT wrong: contains extra.txt\nPASS {tag}: reviewed snapshot only')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='cicd-git-') as tmp:
        observe(Path(tmp))
