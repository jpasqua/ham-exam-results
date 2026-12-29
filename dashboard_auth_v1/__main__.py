"""Safely create or rotate a dashboard password hash."""
import argparse
import getpass
import os
from pathlib import Path
import sys
import tempfile

from . import make_hash, verify_password


def replace_password(path, password):
    path = Path(path).expanduser()
    record = make_hash(password)
    if not verify_password(record, password):
        raise ValueError('Password hash validation failed.')
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix='.dashboard-password-',
                                         encoding='ascii', delete=False) as handle:
            temp_name = handle.name
            os.fchmod(handle.fileno(), 0o600)
            handle.write(record + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            os.unlink(temp_name)


def main():
    parser = argparse.ArgumentParser(description='Create or change a dashboard password hash.')
    parser.add_argument('path', help='hash file path outside the web root')
    args = parser.parse_args()
    try:
        password = getpass.getpass('Dashboard password: ')
        confirmation = getpass.getpass('Confirm password: ')
        if password != confirmation:
            raise ValueError('Passwords do not match.')
        replace_password(args.path, password)
    except (ValueError, OSError, EOFError, KeyboardInterrupt) as exc:
        print(f'Password not changed: {exc}', file=sys.stderr)
        return 1
    print('Dashboard password updated.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
