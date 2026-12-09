"""cdk: the C/C++ DevKit command line. Start it with ./cdk (macOS, Linux) or cdk.cmd (Windows),
which set up Python first if needed, or with:  python cdk.py --help"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from devkit.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
