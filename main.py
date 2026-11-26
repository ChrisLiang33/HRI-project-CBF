"""Starts one of the project's programs.

    python main.py reachy     # AR maze using the Reachy Mini camera (needs its daemon running)
    python main.py iphone     # AR maze using an iPhone plugged in by USB cable (no Reachy needed)
    python main.py sphero     # Sphero BOLT diagnostic

Each program is src/<folder>/main.py, run as its own process (exactly as if you ran that file).
`iphone` is the AR maze program with `--camera iphone` already set. Anything after the name is
passed along to the program, e.g. `python main.py reachy --camera 1`.
"""
import argparse
import subprocess
import sys
from pathlib import Path


class Launcher:
    def __init__(self, root):
        reachy, sphero = root / "src" / "reachy" / "main.py", root / "src" / "sphero" / "main.py"
        # name -> (script, arguments always passed to it)
        self.programs = {
            "reachy": (reachy, []),
            "iphone": (reachy, ["--camera", "iphone"]),
            "sphero": (sphero, []),
        }

    def run(self, name, args=()):
        """Run the program and return its exit code."""
        script, preset = self.programs[name]
        try:
            return subprocess.call([sys.executable, str(script), *preset, *args])
        except KeyboardInterrupt:
            return 130


def main():
    launcher = Launcher(Path(__file__).resolve().parent)
    parser = argparse.ArgumentParser(description="Start a project program.")
    parser.add_argument("program", choices=sorted(launcher.programs))
    parser.add_argument("args", nargs=argparse.REMAINDER, help="passed to the program")
    opts = parser.parse_args()
    sys.exit(launcher.run(opts.program, opts.args))


if __name__ == "__main__":
    main()
