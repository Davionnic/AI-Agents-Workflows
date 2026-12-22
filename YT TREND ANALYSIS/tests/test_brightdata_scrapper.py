import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import brightdata_scrapper as bs


class BrightDataScrapperTests(unittest.TestCase):
    def test_normalize_videos_flattens_multiple_channels(self):
        nested = [[{"id": 1}, {"id": 2}], [{"id": 3}]]
        self.assertEqual(bs.normalize_videos(nested), [{"id": 1}, {"id": 2}, {"id": 3}])
        self.assertEqual(bs.normalize_videos([{"id": 1}]), [{"id": 1}])
        self.assertEqual(bs.normalize_videos([]), [])

    def test_get_output_wraps_malformed_ndjson(self):
        with mock.patch.object(bs, "_get", return_value='{"id": 1}\n{bad json'):
            with self.assertRaisesRegex(bs.BrightDataError, "Malformed NDJSON"):
                bs.get_output("key", "snap-1")

    def test_wait_for_snapshot_reraises_non_retryable_brightdata_error(self):
        with mock.patch.object(
            bs, "get_progress", side_effect=bs.BrightDataError("Unauthorized", status_code=401)
        ) as gp:
            with self.assertRaises(bs.BrightDataError):
                bs.wait_for_snapshot("key", "snap-1", poll_seconds=0, timeout_seconds=10)
        self.assertEqual(gp.call_count, 1)

    def test_wait_for_snapshot_retries_transient_503(self):
        with mock.patch.object(
            bs,
            "get_progress",
            side_effect=[
                bs.BrightDataError("Service Unavailable", status_code=503),
                {"status": "ready"},
            ],
        ) as gp:
            with mock.patch.object(bs.time, "sleep"):
                res = bs.wait_for_snapshot("key", "snap-1", poll_seconds=0, timeout_seconds=10)
        self.assertEqual(res, {"status": "ready"})
        self.assertEqual(gp.call_count, 2)


if __name__ == "__main__":
    unittest.main()
