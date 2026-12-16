"""Fetch pinned public source only. The Leica image must be supplied separately."""
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
SRC = ROOT / 'src'
LOCAL = ROOT / '.local'
PINS = {
    'gasdevmco/leica-m8-firmware': '8e936322b887aa4c4e8eff505f54ee43b5feb1ad',
    'lukebaze/LeicaM8-mod': '19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351',
    'LiJianle/leica-m9': '4274f669073edb98d98b84fd0258bdc3cdcef837',
}


def prepare(fetch=False):
    for repo, pin in PINS.items():
        folder = LOCAL / repo.split('/')[1]
        cmd = ['git', '-C', str(folder)]
        if not folder.exists() and fetch:
            folder.mkdir(parents=True)
            subprocess.run(cmd + ['init', '-q'], check=True)
            subprocess.run(cmd + ['fetch', '--depth=1', 'https://github.com/' + repo + '.git', pin], check=True)
            subprocess.run(cmd + ['checkout', '-q', '--detach', pin], check=True)
        if not (folder / '.git').is_dir():
            raise SystemExit(f'Missing {repo}. Run python scripts/sources.py')
        head = subprocess.check_output(cmd + ['rev-parse', 'HEAD'], text=True).strip()
        dirty = subprocess.check_output(cmd + ['status', '--porcelain'])
        if head != pin or dirty:
            raise SystemExit(f'Expected a clean {repo} at {pin}. Inspect {folder}')
    sys.path[:0] = [str(LOCAL / x) for x in ('leica-m8-firmware', 'LeicaM8-mod/tools', 'leica-m9/tools')]


if __name__ == '__main__':
    prepare(fetch=True)
    print('All three source revisions verified.')
