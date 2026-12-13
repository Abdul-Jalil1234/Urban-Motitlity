"""Well-known NYC places used to give grid zones a human-readable label.

A zone is labelled with the nearest landmark within LANDMARK_RADIUS_KM, else
left NULL. Coordinates are approximate (good to ~100 m), which is plenty for a
1 km grid.
"""
from backend.pipeline.features import haversine_km

LANDMARK_RADIUS_KM = 1.2

LANDMARKS = [
    ("JFK Airport", 40.6413, -73.7781),
    ("LaGuardia Airport", 40.7769, -73.8740),
    ("Penn Station / Madison Sq Garden", 40.7506, -73.9935),
    ("Grand Central Terminal", 40.7527, -73.9772),
    ("Times Square", 40.7580, -73.9855),
    ("Port Authority Bus Terminal", 40.7570, -73.9903),
    ("Columbus Circle / Central Park South", 40.7681, -73.9819),
    ("Lincoln Center", 40.7725, -73.9835),
    ("Union Square", 40.7359, -73.9911),
    ("Greenwich Village", 40.7336, -74.0027),
    ("Chelsea Market / Meatpacking", 40.7424, -74.0061),
    ("Financial District / Wall St", 40.7074, -74.0113),
    ("Downtown Brooklyn", 40.6928, -73.9903),
    ("Williamsburg", 40.7081, -73.9571),
    ("Long Island City", 40.7447, -73.9485),
    ("Upper East Side (the Met)", 40.7794, -73.9632),
    ("Upper West Side (Natural History)", 40.7813, -73.9740),
    ("Harlem (125th St)", 40.8075, -73.9465),
    ("Midtown East / UN", 40.7489, -73.9680),
    ("Flatiron / Madison Sq Park", 40.7410, -73.9897),
    ("SoHo", 40.7233, -74.0030),
    ("East Village", 40.7265, -73.9815),
]


def nearest_landmark(lat, lon):
    best, best_d = None, LANDMARK_RADIUS_KM
    for name, llat, llon in LANDMARKS:
        d = haversine_km(lat, lon, llat, llon)
        if d <= best_d:
            best, best_d = name, d
    return best
