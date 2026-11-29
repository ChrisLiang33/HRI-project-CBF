# Tests

No Reachy, camera, Bluetooth or network needed.

```bash
source reachy-env/bin/activate
pip install -r requirements.txt -r webui/requirements.txt   # once
pytest -q tests
node --test tests/js/*.test.mjs
```

- `test_maze.py`: k limits, perfect-maze checks, entrance/exit, seeds
- `test_state.py`: the guided setup (aim, rectangle size, corners, check), the perspective maze,
  floor end, cell size, tilt; with `FakeHeadDriver` and with no head (phone / webcam)
- `test_sphero.py`: the Sphero panel with a fake BOLT: connect by name, failure, test roll, disconnect
- `test_log.py`: terminal output, subscribers, history cap/replay, setup prompts
- `test_server.py`: FastAPI `TestClient` with the fake backend: page, `/ws`, Sphero over `/ws`, MJPEG,
  screenshot/save files
- `js/`: pure frontend helpers (coordinate mapping, head pose, maze → line segments); Node's built-in
  runner, no npm packages. `webui/static/package.json` only marks those files as ES modules for Node.

Node 21 does not accept a bare directory (`node --test tests/js` fails with "Cannot find module"),
so the command uses the glob, which works on all versions.
