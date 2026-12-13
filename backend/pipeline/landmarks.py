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
    ("Lexington Ave / 59th St", 40.7626, -73.9679),
    ("Rockefeller Center", 40.7587, -73.9787),
    ("Hell's Kitchen", 40.7638, -73.9918),
    ("Murray Hill", 40.7479, -73.9757),
    ("Gramercy / Stuyvesant Town", 40.7340, -73.9780),
    ("Tribeca", 40.7163, -74.0086),
    ("Lower East Side", 40.7150, -73.9843),
    ("Park Slope", 40.6710, -73.9777),
]


def nearest_landmark(lat, lon):
    """(name, lat, lon, distance_km) of the closest landmark within the radius, else None."""
    best, best_d = None, LANDMARK_RADIUS_KM
    for name, llat, llon in LANDMARKS:
        d = haversine_km(lat, lon, llat, llon)
        if d <= best_d:
            best, best_d = (name, llat, llon, d), d
    return best


def compass(lat0, lon0, lat, lon):
    """8-way compass direction of (lat, lon) as seen from (lat0, lon0)."""
    import math
    dy = lat - lat0
    dx = (lon - lon0) * math.cos(math.radians(lat0))
    angle = (math.degrees(math.atan2(dx, dy)) + 360) % 360       # 0 = north, clockwise
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((angle + 22.5) // 45) % 8]


def label_zones(centers):
    """Give every zone a unique, readable label.

    `centers` maps zone_id -> (lat, lon). Each landmark's closest zone gets the
    plain landmark name; other cells near that landmark get "<name> (N)" etc.,
    so two different cells never share a label.
    """
    nearest = {zid: nearest_landmark(*c) for zid, c in centers.items()}
    primary = {}                                   # landmark -> (distance, zone)
    for zid, hit in nearest.items():
        if hit and (hit[0] not in primary or hit[3] < primary[hit[0]][0]):
            primary[hit[0]] = (hit[3], zid)
    labels = {}
    for zid, hit in nearest.items():
        if not hit:
            labels[zid] = None
        elif primary[hit[0]][1] == zid:
            labels[zid] = hit[0]
        else:
            labels[zid] = f"{hit[0]} ({compass(hit[1], hit[2], *centers[zid])})"
    return labels
