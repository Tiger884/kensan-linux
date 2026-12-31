#!/usr/bin/python3
"""Direct non-symlink Polkit helper for uchigumo (avoids Gentoo bug #961117 pkexec + python-exec2)."""

import os
import sys

os.environ["KENSAN_POLKIT_ESCALATED"] = "1"
os.execv(sys.executable, [sys.executable, "/usr/bin/uchigumo", *sys.argv[1:]])
