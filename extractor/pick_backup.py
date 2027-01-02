"""Choose the most recently uploaded backup in entrada/, whatever its file name."""
import subprocess
from pathlib import Path


def uploaded(path: Path) -> int:
    out = subprocess.run(['git', 'log', '-1', '--format=%ct', '--', path.as_posix()],
                         capture_output=True, text=True, check=True).stdout.strip()
    return int(out or 0)


def pick(folder: Path = Path('entrada')) -> Path:
    found = [p for p in folder.iterdir()
             if p.is_file() and (p.suffix.lower() in ('.gz', '.zip', '.fdb') or p.name == 'manifest.json')]
    if not found:
        raise SystemExit('No backup found in entrada/')
    # newest commit wins; on the same commit a whole file beats the split manifest
    return max(found, key=lambda p: (uploaded(p), p.name != 'manifest.json', p.name))


if __name__ == '__main__':
    print(pick().as_posix())
