"""Central configuration: paths and every cleaning threshold in one place.

Each threshold is justified in docs/report.md (section 1) and can be tuned here
without touching the pipeline code.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- paths ---------------------------------------------------------------
DEFAULT_INPUT = ROOT / "data" / "sample" / "train_sample.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "urban_mobility.db"
EXCLUDED_LOG = PROCESSED_DIR / "excluded_records.csv"
CLEANING_REPORT = PROCESSED_DIR / "cleaning_report.json"
SCHEMA_SQL = ROOT / "database" / "schema.sql"
INDEXES_SQL = ROOT / "database" / "indexes.sql"

# ---- cleaning thresholds -------------------------------------------------
# NYC bounding box (generous: covers all five boroughs plus the airports).
LAT_MIN, LAT_MAX = 40.45, 40.95
LON_MIN, LON_MAX = -74.30, -73.65

MIN_DURATION_S = 30            # shorter = cancelled / meter glitch
MAX_DURATION_S = 3 * 60 * 60   # longer than 3 h in NYC = meter left running
MIN_PASSENGERS, MAX_PASSENGERS = 1, 6
MIN_DISTANCE_KM = 0.05         # < 50 m straight line = no real movement
MAX_SPEED_KMH = 100.0          # faster than any legal NYC road speed
MIN_SPEED_KMH = 1.0            # slower than walking pace = stationary meter

# ---- spatial grid (zones) ------------------------------------------------
ZONE_SIZE_DEG = 0.01           # ~1.1 km north-south, ~0.84 km east-west
ZONE_ID_STRIDE = 100           # zone_id = lat_bin * 100 + lon_bin

# ---- derived-feature definitions ----------------------------------------
RUSH_HOURS = (range(7, 10), range(16, 20))   # weekdays 07-09h and 16-19h
BATCH_SIZE = 20_000
