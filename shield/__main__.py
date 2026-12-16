"""``python -m shield`` runs the command line (see shield/cli.py)."""

import sys

from .cli import main

sys.exit(main())
