import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analytics import analyse_race, estimate_axis, geometry


def straight_race(speeds=(1, 2, 3)):
    return {
        "boats": [
            {
                "id": str(i),
                "points": [
                    {
                        "t": t,
                        "x": 0,
                        "y": speed * t,
                        "leg": 0,
                        "speedKnots": speed * 2,
                        "courseDeg": 0,
                        "segmentId": 0,
                        "breakBefore": False,
                    }
                    for t in range(0, 121, 5)
                ],
            }
            for i, speed in enumerate(speeds)
        ],
        "controls": [
            {
                "id": "mark",
                "positions": [{"t": t, "x": 0, "y": 1000} for t in range(0, 121, 5)],
            }
        ],
        "route": [{"sequence": 1, "controlId": "mark"}],
    }


class AnalyticsTests(unittest.TestCase):
    def test_known_relative_progress_and_zero_gain(self):
        r = straight_race()
        analyse_race(r)
        at60 = [next(p for p in b["points"] if p["t"] == 60) for b in r["boats"]]
        self.assertEqual([p["gainM"] for p in at60], [-60, 0, 60])
        self.assertTrue(all(p["gainPeers"] == 3 and p["gainAt"] == 60 for p in at60))
        self.assertTrue(all("gainM" not in b["points"][0] for b in r["boats"]))

    def test_gaps_leg_changes_and_small_cohorts_abstain(self):
        for change in ["gap", "leg", "segment", "small_cohort"]:
            r = straight_race()
            if change == "small_cohort":
                r["boats"] = r["boats"][:2]
            else:
                for b in r["boats"]:
                    p = b["points"][6]
                    if change == "gap":
                        p["breakBefore"] = True
                    if change == "leg":
                        p["leg"] = 1
                    if change == "segment":
                        p["segmentId"] = 1
            analyse_race(r)
            self.assertTrue(
                all(
                    "gainM" not in next(p for p in b["points"] if p["t"] == 60)
                    for b in r["boats"]
                ),
                change,
            )

    def test_mark_motion_cannot_create_progress_and_large_drift_abstains(self):
        for drift in [0.2, 2]:
            r = straight_race((0, 0, 0))
            for p in r["controls"][0]["positions"]:
                p["y"] -= p["t"] * drift
            analyse_race(r)
            vals = [
                next(p for p in b["points"] if p["t"] == 60).get("gainM")
                for b in r["boats"]
            ]
            self.assertEqual(vals, [0, 0, 0] if drift == 0.2 else [None, None, None])

    def test_future_samples_do_not_change_a_gain_already_observed(self):
        r = straight_race()
        altered = copy.deepcopy(r)
        for b in altered["boats"]:
            for p in b["points"]:
                if p["t"] > 60:
                    p["y"] += 5000
        analyse_race(r)
        analyse_race(altered)
        self.assertEqual(
            [b["points"][12]["gainM"] for b in r["boats"]],
            [b["points"][12]["gainM"] for b in altered["boats"]],
        )

    def test_wind_wraparound_and_abstention_are_explicit(self):
        samples = [
            (heading, str(i))
            for i in range(4)
            for heading in ([315] * 5 if i < 2 else [45] * 5)
        ]
        w = estimate_axis(samples)
        self.assertEqual(w["axisDeg"], 0)
        self.assertFalse(w["directionValidated"])
        self.assertEqual(w["status"], "experimental")
        self.assertIsNone(
            estimate_axis([(20, str(i % 4)) for i in range(40)])["axisDeg"]
        )
        self.assertIsNone(estimate_axis(samples[:10])["axisDeg"])

    def test_turns_are_candidates_and_do_not_cross_legs(self):
        r = straight_race()
        for b in r["boats"]:
            for p in b["points"]:
                p["courseDeg"] = 350 if p["t"] <= 10 else 80
        altered = copy.deepcopy(r)
        for b in altered["boats"]:
            for p in b["points"]:
                if p["t"] >= 15:
                    p["leg"] = 1
        analyse_race(r)
        analyse_race(altered)
        self.assertTrue(r["boats"][0]["points"][4]["turnCandidate"])
        self.assertAlmostEqual(r["boats"][0]["points"][4]["turnAngleDeg"], 90)
        self.assertFalse(
            any(p.get("turnCandidate") for p in altered["boats"][0]["points"])
        )

    def test_geometry_joins_items_even_when_control_id_was_overwritten(self):
        data = {
            "races.csv": [{"race_id": "r", "route_id": "route"}],
            "routes.csv": [
                {
                    "race_id": "r",
                    "route_id": "route",
                    "sequence": "0",
                    "control_id": "start",
                    "control_short_name": "St",
                    "control_name": "Start",
                    "positioned_item_ids": "a | b",
                },
                {
                    "race_id": "r",
                    "route_id": "route",
                    "sequence": "1",
                    "control_id": "finish",
                    "control_short_name": "Fi",
                    "control_name": "Finish",
                    "positioned_item_ids": "a | c",
                },
            ],
            "control_positions.csv.gz": [
                {
                    "race_id": "r",
                    "positioned_item_id": item,
                    "control_id": "finish",
                    "timestamp_unix_ms": "1005000",
                    "latitude": "0",
                    "longitude": str(lon),
                }
                for item, lon in [("a", 0), ("b", 10), ("c", 20)]
            ],
        }
        session = {
            "races": [
                {
                    "id": "r",
                    "origin": {"latitude": 0, "longitude": 0},
                    "boats": [
                        {"points": [{"t": 0, "timestampMs": 1000000}, {"t": 10}]}
                    ],
                }
            ]
        }
        geometry(
            session,
            Path("/unused"),
            lambda p: iter(data[p.name]),
            lambda lat, lon, origin: (lon, lat),
        )
        start, finish = session["races"][0]["controls"]
        self.assertEqual(start["positions"][0]["t"], 5)  # no future mark at t=0
        self.assertEqual(start["positions"][0]["x"], 5)
        self.assertEqual(finish["positions"][0]["x"], 10)
        self.assertEqual(start["positions"][0]["sourceRecords"], [2, 3])


if __name__ == "__main__":
    unittest.main()
