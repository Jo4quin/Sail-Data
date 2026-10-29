"""Descriptive GPS analysis. Wind output is an unvalidated, ambiguous axis."""

import bisect
import math
from collections import defaultdict
from statistics import median

VERSION = "gps-descriptive-1"
GRID_S = 5
WINDOW_S = 60
MIN_PEERS = 3
MARK_MAX_AGE_S = 30
MARK_MAX_DRIFT_M = 30


def finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def angle_delta(a, b):
    return (a - b + 180) % 360 - 180


def circular_mean(values):
    x = sum(math.cos(math.radians(v)) for v in values)
    y = sum(math.sin(math.radians(v)) for v in values)
    return math.degrees(math.atan2(y, x)) % 360, math.hypot(x, y) / len(values)


def previous(points, times, t, age=10):
    index = bisect.bisect_right(times, t) - 1
    return (
        (index, points[index])
        if index >= 0 and t - times[index] <= age
        else (None, None)
    )


def window(boat, start, end):
    """Reject gaps, unknown legs and segment/leg changes anywhere in the window."""
    points, times = boat["points"], boat["_times"]
    a, first = previous(points, times, start, 5)
    b, last = previous(points, times, end, 5)
    if not first or not last or not finite(first.get("leg")):
        return None
    if any(
        p.get("leg") != first["leg"] or p.get("segmentId") != first.get("segmentId")
        for p in points[a : b + 1]
    ):
        return None
    if any(
        p.get("breakBefore") or p["t"] - q["t"] > 10
        for q, p in zip(points[a:b], points[a + 1 : b + 1])
    ):
        return None
    return first, last


def estimate_axis(samples):
    """Circular two-cluster bisector, modulo 180; dispersion is not confidence."""
    empty = {
        "axisDeg": None,
        "status": "insufficient",
        "directionValidated": False,
        "sampleCount": len(samples),
        "boatCount": len({s[1] for s in samples}),
    }
    if len(samples) < 20 or empty["boatCount"] < 4:
        return {**empty, "reason": "Pocos barcos o rumbos utilizables"}
    centers = [
        samples[0][0],
        max(samples, key=lambda s: abs(angle_delta(s[0], samples[0][0])))[0],
    ]
    groups = []
    for _ in range(12):
        groups = [[], []]
        for sample in samples:
            k = (
                0
                if abs(angle_delta(sample[0], centers[0]))
                <= abs(angle_delta(sample[0], centers[1]))
                else 1
            )
            groups[k].append(sample)
        if not all(groups):
            return {**empty, "reason": "No hay dos grupos de rumbos"}
        centers = [circular_mean([s[0] for s in g])[0] for g in groups]
    separation = abs(angle_delta(*centers))
    balance = min(len(g) for g in groups) / len(samples)
    spread = max(
        math.sqrt(sum(angle_delta(s[0], c) ** 2 for s in g) / len(g))
        for c, g in zip(centers, groups)
    )
    if (
        not 45 <= separation <= 135
        or balance < 0.2
        or spread > 18
        or any(len({s[1] for s in g}) < 2 for g in groups)
    ):
        return {**empty, "reason": "Rumbos sin dos grupos suficientemente estables"}
    axis = circular_mean(centers)[0] % 180
    return {
        **empty,
        "axisDeg": round(axis, 1) % 180,
        "status": "experimental",
        "spreadDeg": round(spread, 1),
        "clusterSeparationDeg": round(separation, 1),
        "reason": "Eje entre dos grupos GPS; sentido del viento sin resolver",
    }


def geometry(session, dataset, read_csv, project):
    """Join by positioned item ID, not the lossy control_id in the position file."""
    wanted = {r["id"]: r for r in session["races"]}
    race_metadata = {r["race_id"]: r for r in read_csv(dataset / "races.csv")}
    routes = defaultdict(list)
    items = set()
    for row in read_csv(dataset / "routes.csv"):
        rid = row["race_id"]
        if rid not in wanted or row["route_id"] != race_metadata[rid].get("route_id"):
            continue
        row["_items"] = [
            i.strip() for i in row["positioned_item_ids"].split("|") if i.strip()
        ]
        routes[rid].append(row)
        items.update((rid, i) for i in row["_items"])
    positions = defaultdict(dict)
    for record, row in enumerate(read_csv(dataset / "control_positions.csv.gz"), 2):
        key = row["race_id"], row["positioned_item_id"]
        if key not in items:
            continue
        try:
            stamp, lat, lon = (
                int(row["timestamp_unix_ms"]),
                float(row["latitude"]),
                float(row["longitude"]),
            )
        except (ValueError, TypeError):
            continue
        if not all(map(math.isfinite, [lat, lon])) or abs(lat) > 90 or abs(lon) > 180:
            continue
        race = wanted[key[0]]
        origin = race["origin"]
        x, y = project(lat, lon, (origin["latitude"], origin["longitude"]))
        zero = (
            race["boats"][0]["points"][0]["timestampMs"]
            - race["boats"][0]["points"][0]["t"] * 1000
        )
        positions[key][stamp] = {
            "t": (stamp - zero) / 1000,
            "x": x,
            "y": y,
            "record": record,
        }
    indexed = {}
    for key, by_time in positions.items():
        pts = [v for _, v in sorted(by_time.items())]
        indexed[key] = pts, [p["t"] for p in pts]
    for rid, race in wanted.items():
        route = sorted(routes[rid], key=lambda r: int(r["sequence"]))
        race["route"] = [
            {"sequence": int(r["sequence"]), "controlId": r["control_id"]}
            for r in route
        ]
        controls = {}
        duration = max(b["points"][-1]["t"] for b in race["boats"])
        for entry in route:
            cid = entry["control_id"]
            if cid in controls:
                continue
            sequence = int(entry["sequence"])
            control = {
                "id": cid,
                "label": entry["control_short_name"] or entry["control_name"],
                "type": "start"
                if sequence == 0
                else "finish"
                if sequence == len(route) - 1
                else "mark",
                "itemIds": entry["_items"],
                "positions": [],
            }
            for t in range(0, int(duration) + 1, GRID_S):
                endpoints = []
                for item in entry["_items"]:
                    pts, times = indexed.get((rid, item), ([], []))
                    i, p = previous(pts, times, t, MARK_MAX_AGE_S)
                    if p is None:
                        break
                    if (
                        i
                        and p["t"] > pts[i - 1]["t"]
                        and math.hypot(
                            p["x"] - pts[i - 1]["x"], p["y"] - pts[i - 1]["y"]
                        )
                        / (p["t"] - pts[i - 1]["t"])
                        > 6
                    ):
                        break
                    endpoints.append(p)
                if not endpoints or len(endpoints) != len(entry["_items"]):
                    continue
                control["positions"].append(
                    {
                        "t": t,
                        "x": round(sum(p["x"] for p in endpoints) / len(endpoints), 3),
                        "y": round(sum(p["y"] for p in endpoints) / len(endpoints), 3),
                        "endpoints": [{"x": p["x"], "y": p["y"]} for p in endpoints],
                        "sourceRecords": [p["record"] for p in endpoints],
                    }
                )
            controls[cid] = control
        race["controls"] = list(controls.values())


def analyse_race(race):
    boats = race["boats"]
    for b in boats:
        b["_times"] = [p["t"] for p in b["points"]]
    controls = {
        c["id"]: (c["positions"], [p["t"] for p in c["positions"]])
        for c in race.get("controls", [])
    }
    targets = {
        entry["sequence"] - 1: controls.get(entry["controlId"])
        for entry in race.get("route", [])
        if entry["sequence"] > 0
    }
    duration = max(b["points"][-1]["t"] for b in boats)
    gains = defaultdict(list)
    wind = []
    counts = {
        "gainWindows": 0,
        "turnCandidates": 0,
        "windFrames": 0,
        "windFramesAccepted": 0,
    }
    for t in range(0, int(duration) + 1, GRID_S):
        cohorts = defaultdict(list)
        if t >= WINDOW_S:
            for b in boats:
                ends = window(b, t - WINDOW_S, t)
                if not ends:
                    continue
                first, last = ends
                leg = first["leg"]
                target = targets.get(leg)
                if not target:
                    continue
                _, a = previous(*target, t - WINDOW_S, GRID_S)
                _, z = previous(*target, t, GRID_S)
                if (
                    not a
                    or not z
                    or math.hypot(a["x"] - z["x"], a["y"] - z["y"]) > MARK_MAX_DRIFT_M
                ):
                    continue
                # Fix the target at the start: moving a mark must not create progress.
                progress = math.hypot(
                    a["x"] - first["x"], a["y"] - first["y"]
                ) - math.hypot(a["x"] - last["x"], a["y"] - last["y"])
                cohorts[leg].append((b["id"], progress, last.get("segmentId")))
            for leg, group in cohorts.items():
                if len(group) < MIN_PEERS:
                    continue
                baseline = median(p for _, p, _ in group)
                for bid, progress, segment in group:
                    gains[bid].append(
                        {
                            "t": t,
                            "leg": leg,
                            "gainM": round(progress - baseline, 2),
                            "peers": len(group),
                            "segmentId": segment,
                        }
                    )
                    counts["gainWindows"] += 1
        if t % 30 == 0:
            samples = defaultdict(list)
            for b in boats:
                lo, hi = (
                    bisect.bisect_left(b["_times"], t - 120),
                    bisect.bisect_right(b["_times"], t),
                )
                for p in b["points"][lo:hi]:
                    if (
                        finite(p.get("leg"))
                        and finite(p.get("courseDeg"))
                        and finite(p.get("speedKnots"))
                        and p["speedKnots"] >= 1
                        and not p.get("breakBefore")
                    ):
                        samples[p["leg"]].append((p["courseDeg"], b["id"]))
            for leg, rows in samples.items():
                frame = {"t": t, "leg": leg, **estimate_axis(rows)}
                wind.append(frame)
                counts["windFrames"] += 1
                counts["windFramesAccepted"] += frame["axisDeg"] is not None
    for b in boats:
        frames = gains[b["id"]]
        times = [f["t"] for f in frames]
        last_turn = -100
        for p in b["points"]:
            _, g = previous(frames, times, p["t"], GRID_S)
            if g and p.get("leg") == g["leg"] and p.get("segmentId") == g["segmentId"]:
                p.update(gainM=g["gainM"], gainPeers=g["peers"], gainAt=g["t"])
            ends = window(b, p["t"] - 20, p["t"])
            if not ends or p["t"] - last_turn < 45:
                continue
            before = [
                q["courseDeg"]
                for q in b["points"][
                    bisect.bisect_left(b["_times"], p["t"] - 20) : bisect.bisect_right(
                        b["_times"], p["t"] - 10
                    )
                ]
                if finite(q.get("courseDeg")) and (q.get("speedKnots") or 0) >= 1
            ]
            after = [
                q["courseDeg"]
                for q in b["points"][
                    bisect.bisect_left(b["_times"], p["t"] - 5) : bisect.bisect_right(
                        b["_times"], p["t"]
                    )
                ]
                if finite(q.get("courseDeg")) and (q.get("speedKnots") or 0) >= 1
            ]
            if len(before) < 2 or len(after) < 2:
                continue
            a, ra = circular_mean(before)
            z, rz = circular_mean(after)
            change = abs(angle_delta(z, a))
            if min(ra, rz) >= 0.95 and 40 <= change <= 150:
                p.update(turnCandidate=True, turnAngleDeg=round(change, 1))
                last_turn = p["t"]
                counts["turnCandidates"] += 1
        del b["_times"]
    race["windEstimates"] = wind
    race["analysis"] = {
        "version": VERSION,
        "gainWindowSeconds": WINDOW_S,
        "gainDirection": "trailing",
        "gainReference": "median_same_leg_cohort",
        "minPeers": MIN_PEERS,
        "description": "Acercamiento a la próxima marca en los últimos 60 s, menos la mediana de barcos comparables.",
        "windDirectionValidated": False,
        "counts": counts,
    }
    return counts


def enrich(session, dataset, read_csv, project):
    if (
        not (dataset / "routes.csv").exists()
        or not (dataset / "control_positions.csv.gz").exists()
    ):
        return {"status": "missing_geometry", "version": VERSION}
    geometry(session, dataset, read_csv, project)
    return {
        "status": "descriptive",
        "version": VERSION,
        "races": {r["id"]: analyse_race(r) for r in session["races"]},
    }
