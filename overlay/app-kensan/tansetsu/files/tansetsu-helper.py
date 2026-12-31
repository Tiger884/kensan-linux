#!/usr/bin/python3
"""Direct non-symlink Polkit helper for tansetsu (avoids Gentoo bug #961117 pkexec + python-exec2)."""

import sys

from tansetsu_lib.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
