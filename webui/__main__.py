"""python -m webui [--backend fake|reachy] [--port 8765] [--k 2.5] [--pitch 26]"""

import argparse
import sys
from pathlib import Path

import uvicorn

from . import backends, config
from .log import LogBus
from .server import create_app
from .state import AppState

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(prog="python -m webui")
    p.add_argument("--backend", choices=("fake", "reachy"), default="fake")
    p.add_argument("--port", type=int, default=config.DEFAULT_PORT)
    p.add_argument("--k", type=float, default=config.CELL_IN_SPHEROS,
                   help=f"cell size in sphero diameters (study: {config.STUDY_CELL_IN_SPHEROS})")
    p.add_argument("--pitch", type=float, default=config.PITCH)
    args = p.parse_args()

    if args.backend == "reachy":
        if not backends.daemon_running():
            sys.exit("The Reachy daemon is not running. Start it in another tab with ./start_daemon.sh")
        frames, head = backends.make_reachy_backends(PROJECT_ROOT)
    else:
        frames, head = backends.make_fake_backends()

    log = LogBus()
    state = AppState(frames.size(), head, log, backend=args.backend, pitch=args.pitch, k=args.k)
    app = create_app(state, frames, log, out_dir=PROJECT_ROOT)
    print(f"Open http://localhost:{args.port}  (Ctrl+C to stop)")
    state.start()
    uvicorn.run(app, port=args.port, log_level="warning")


main()
