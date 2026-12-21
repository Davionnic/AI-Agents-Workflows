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


if __name__ == "__main__":
    unittest.main()
