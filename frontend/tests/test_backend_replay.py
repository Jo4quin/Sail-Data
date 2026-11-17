"""Verify that UI metrics are backend results from a common time and cohort."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from backend_replay import build_replay


def rows(timestamp, positions, leg=0):
    return [
        dict(
            race_id="race",
            route_id="route",
            competitor_id=str(i),
            timestamp_ms=timestamp,
            leg_index=leg,
            leg_status="assigned",
            geometry_status="available",
            geometry_origin_points=[[0, 0]],
            geometry_destination_points=[[0.01, 0]],
            latitude_clean=lat,
            longitude_clean=0.001,
            segment_id=0,
            gps_course_deg=320 if i % 2 == 0 else 40,
            gps_speed_mps=2,
            gps_speed_knots=3.8876889849,
            interval_usable=True,
            gps_uses_reconstructed_positions=False,
            sync_position_status="interpolated",
            source_record=None,
            sync_source_records=[100 + i, 200 + i],
        )
        for i, lat in enumerate(positions)
    ]


class BackendReplayTests(unittest.TestCase):
    def build(self, records, fleet_size=3):
        evidence = []
        result, start, counts = build_replay(
            records,
            boats=[dict(competitor_id=str(i)) for i in range(fleet_size)],
            route=[dict(sequence=i, control_id=str(i)) for i in range(3)],
            comparison_group="fleet",
            reference_upwind_leg=0,
            evidence=evidence.append,
        )
        return result, evidence, counts

    def test_gains_are_published_at_end_and_match_backend_evidence(self):
        records = rows(1000, [0.003, 0.002, 0.001]) + rows(31000, [0.003, 0.002, 0.004])
        original = deepcopy(records)
        replay, evidence, counts = self.build(records)
        self.assertEqual(records, original)
        boat = next(b for b in replay["boats"] if b["id"] == "2")
        first, final = boat["points"]
        self.assertIsNone(first["gainM"])
        self.assertEqual((first["legRank"], final["legRank"]), (3, 1))
        self.assertEqual(final["positionsGained"], 2)
        self.assertEqual(final["gainStartMs"], 1000)
        self.assertEqual(final["gainEndMs"], final["timestampMs"])
        self.assertEqual(final["gainPeers"], 2)
        self.assertTrue(final["breakBefore"])
        self.assertIsNone(final["sourceRecord"])
        self.assertEqual(final["syncSourceRecords"], [102, 202])
        label = next(r for r in evidence[-1]["gains"] if r["competitor_id"] == "2")
        self.assertEqual(final["gainM"], label["relative_gain_m"])
        self.assertEqual(final["positionsGained"], label["positions_gained_in_cohort"])
        self.assertEqual(counts["gain:computed"], 3)

    def test_missing_peer_is_not_replaced_and_leg_change_does_not_get_gain(self):
        start = rows(1000, [0.003, 0.002, 0.001])
        end = rows(31000, [0.004, 0.003])
        replay, _, _ = self.build(start + end)
        final = next(b for b in replay["boats"] if b["id"] == "0")["points"][-1]
        self.assertIsNone(final["gainM"])
        self.assertIsNone(final["positionsGained"])
        self.assertEqual(final["gainStatus"], "incomplete_end_cohort")
        replay, _, _ = self.build(start + rows(31000, [0.004, 0.003, 0.002], leg=1))
        self.assertTrue(all(b["points"][-1]["gainM"] is None for b in replay["boats"]))

    def test_unsampled_second_updates_wind_but_does_not_create_display_row(self):
        middle = rows(2000, [0.003, 0.002, 0.001])
        for row in middle:
            row["gps_course_deg"] += 10
        replay, _, counts = self.build(
            rows(1000, [0.003, 0.002, 0.001])
            + middle
            + rows(6000, [0.003, 0.002, 0.001])
        )
        self.assertEqual(counts["wind:estimated_tack_bisector"], 3)
        self.assertEqual([w["t"] for w in replay["backendWind"]], [0, 5])
        self.assertGreater(replay["backendWind"][-1]["avgFromDeg"], 3)

    def test_display_interval_keeps_thirty_second_window_and_unsampled_wind(self):
        records = (
            rows(1000, [0.003, 0.002, 0.001])
            + rows(2000, [0.003, 0.002, 0.001])
            + rows(16000, [0.003, 0.002, 0.001])
            + rows(31000, [0.003, 0.002, 0.004])
        )
        replay, _, counts = build_replay(
            records,
            boats=[dict(competitor_id=str(i)) for i in range(3)],
            route=[dict(sequence=i, control_id=str(i)) for i in range(3)],
            comparison_group="fleet",
            reference_upwind_leg=0,
            display_seconds=15,
        )
        points = next(b for b in replay["boats"] if b["id"] == "2")["points"]
        self.assertEqual([p["t"] for p in points], [0, 15, 30])
        self.assertEqual(points[-1]["gainEndMs"] - points[-1]["gainStartMs"], 30000)
        self.assertFalse(points[1]["breakBefore"])
        self.assertEqual(counts["wind:estimated_tack_bisector"], 4)


if __name__ == "__main__":
    unittest.main()
