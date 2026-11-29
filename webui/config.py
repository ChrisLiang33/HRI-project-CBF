# head (Reachy only)
PITCH = 26
PITCH_STEP = 2
PITCH_LIMIT = 35
HEAD_X_MM = -3

# maze sizing
SPHERO_MM = 73                 # BOLT diameter
CELL_IN_SPHEROS = 2.5
STUDY_CELL_IN_SPHEROS = 1.5
K_MIN = 1.5
K_MAX = 4.0
K_STEP = 0.25
WALL_FRAC = 0.06               # wall thickness as a fraction of the cell width

# floor rectangle you click during calibration (mm). Bigger is more accurate.
REF_W_MM = 600                 # left-right, as the camera sees it
REF_D_MM = 400                 # away from the camera
REF_MIN_MM = 100
REF_MAX_MM = 5000
REF_PRESETS = {                # offered as buttons in the page: name -> (left-right, away)
    "Poster 600 × 400": (600, 400),
    "US Letter": (279.4, 215.9),
    "A4": (297, 210),
}

# Sphero test roll
SPHERO_TEST_SPEED = 100
SPHERO_TEST_SECONDS = 1.0

# I/O
DEFAULT_PORT = 8765
DAEMON_STATUS_URL = "http://localhost:8000/api/daemon/status"
SCREENSHOT_DIR = "screenshots"
SNAPSHOT_PATH = "snapshot.png"
STREAM_FPS = 20
JPEG_QUALITY = 80
LOG_HISTORY = 200
