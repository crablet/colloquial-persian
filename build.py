#!/usr/bin/env python3
"""Build one independent edition of Colloquial Persian."""
import argparse
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from tools.editions import ROOT


@contextmanager
def publication_lock(output, language):
    with (output / f'.{language}.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def publish(work, output, language, files):
    # Build and verify everything first. Keep the previous edition available
    # for rollback if replacing one of the requested outputs fails.
    with publication_lock(output, language):
        reader = output / language
        if language in files and reader.exists():
            marker = reader / '.generated-reader'
            if reader.is_symlink() or not marker.is_file() or marker.read_text().strip() != language:
                raise ValueError(f'Refusing to replace an unrelated directory: {reader}')
        backups = {}
        installed = []
        try:
            for name, source in files.items():
                target = output / name
                if target.exists():
                    backup = work / ('previous-' + name)
                    target.rename(backup)
                    backups[target] = backup
                source.rename(target)
                installed.append(target)
        except OSError:
            for target in reversed(installed):
                target.rename(work / ('unpublished-' + target.name))
            for target, backup in backups.items():
                backup.rename(target)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edition', choices=('en', 'zh'))
    parser.add_argument('--format', choices=('pdf', 'epub', 'html', 'all'), default='all')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    from tools.course import build_course

    language = args.edition
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f'.typeset-{language}-', dir=output) as temp:
        work = Path(temp)
        files = build_course(language, work, args.format)
        publish(work, output, language, files)
        for name in files:
            path = output / name
            print(path / 'index.html' if name == language else path)


if __name__ == '__main__':
    main()
