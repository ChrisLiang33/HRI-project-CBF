# Tests

No Reachy, camera, Bluetooth or network needed.

```bash
source reachy-env/bin/activate
pip install -r webui/requirements.txt   # once
pytest -q
node --test tests/js/*.test.mjs
```

- `test_maze.py`: sizing (incl. clamping to 3 and 30), k limits, perfect-maze checks, seeds, centering
- `test_state.py`: calibration state machine and every state command, with `FakeHeadDriver`
- `test_log.py`: terminal output, subscribers, history cap/replay, exact calibration line
- `test_server.py`: FastAPI `TestClient` with the fake backend: page, `/ws`, MJPEG, screenshot/save files
- `js/`: pure frontend helpers (coordinate mapping, head pose, maze → line segments); Node's built-in
  runner, no npm packages. `webui/static/package.json` only marks those files as ES modules for Node.

Node 21 does not accept a bare directory (`node --test tests/js` fails with "Cannot find module"),
so the command uses the glob, which works on all versions.
