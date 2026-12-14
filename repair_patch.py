"""Export a parser-only patch after an agent run, without publishing credentials."""
from pathlib import Path
import re
import subprocess


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def allowed(path):
    if '..' in Path(path).parts or Path(path).is_absolute():
        return False
    if path in ('release_jobs.py', 'release-policy.json', 'repair_patch.py'):
        return False
    return path in ('adapters.json', 'README.md') or re.fullmatch(r'[^/]+\.(?:py|mjs)', path) is not None or path.startswith('tests/')


def main():
    paths = set(run('git','diff','--name-only','HEAD').splitlines()) | set(run('git','ls-files','--others','--exclude-standard').splitlines())
    paths.discard('')
    rejected = sorted(p for p in paths if not allowed(p))
    if rejected:
        raise SystemExit('Agent modified files outside parser scope: ' + ', '.join(rejected))
    if not paths:
        raise SystemExit('Agent produced no parser changes')
    subprocess.run(['git','add','-N','--',*sorted(paths)],check=True)
    patch = subprocess.check_output(['git','diff','--binary','HEAD','--',*sorted(paths)])
    Path('work/repair.patch').write_bytes(patch)

if __name__ == '__main__':
    main()
