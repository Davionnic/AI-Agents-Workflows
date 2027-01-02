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
        self.assertEqual(bs.normalize_videos([None, [None, {"url": "x"}], "bad"]), [{"url": "x"}])

    def test_get_output_filters_null_and_non_dict_items(self):
        with mock.patch.object(bs, "_get", return_value="null"):
            self.assertEqual(bs.get_output("key", "snap-1"), [])
        with mock.patch.object(bs, "_get", return_value='[{"id": 1}, null, "bad"]'):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 1}])
        with mock.patch.object(bs, "_get", return_value=[None, "bad", {"id": 1}]):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 1}])
        with mock.patch.object(bs, "_get", return_value=[[None, {"id": 2}], "bad", [None]]):
            self.assertEqual(bs.get_output("key", "snap-1"), [[{"id": 2}]])

    def test_get_output_wraps_malformed_ndjson(self):
        with mock.patch.object(bs, "_get", return_value='{"id": 1}\n{bad json'):
            with self.assertRaisesRegex(bs.BrightDataError, "Malformed NDJSON"):
                bs.get_output("key", "snap-1")

    def test_get_output_parses_pretty_printed_json_and_arrays(self):
        pretty_arr = '[\n  {"id": 1},\n  {"id": 2}\n]'
        with mock.patch.object(bs, "_get", return_value=pretty_arr):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 1}, {"id": 2}])
        pretty_obj = '{\n  "id": 3\n}'
        with mock.patch.object(bs, "_get", return_value=pretty_obj):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 3}])
        single_arr = '[{"id": 4}, {"id": 5}]'
        with mock.patch.object(bs, "_get", return_value=single_arr):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 4}, {"id": 5}])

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
                "unexpected-string",
                {"status": "ready"},
            ],
        ) as gp:
            with mock.patch.object(bs.time, "sleep"):
                res = bs.wait_for_snapshot("key", "snap-1", poll_seconds=0, timeout_seconds=10)
        self.assertEqual(res, {"status": "ready"})
        self.assertEqual(gp.call_count, 3)

    def test_request_handles_case_insensitive_json_content_type(self):
        resp = mock.Mock(status_code=200, ok=True, text='{"ok": true}')
        resp.headers = {"content-type": " Application/JSON; charset=utf-8"}
        resp.json.return_value = {"ok": True}
        with mock.patch.object(bs.requests, "request", return_value=resp):
            self.assertEqual(bs._request("GET", "https://example.com", "k", 5, 1), {"ok": True})

    def test_get_output_parses_ndjson_with_json_content_type_without_retrying(self):
        ndjson = '{"id": 1}\n{"id": 2}\n'
        resp = mock.Mock(status_code=200, ok=True, text=ndjson)
        resp.headers = {"content-type": "application/json"}
        resp.json.side_effect = bs.requests.exceptions.JSONDecodeError("Extra data", ndjson, 9)
        with (
            mock.patch.object(bs.requests, "request", return_value=resp) as req_mock,
            mock.patch.object(bs.time, "sleep") as sleep_mock,
        ):
            self.assertEqual(bs.get_output("key", "snap-1"), [{"id": 1}, {"id": 2}])
        self.assertEqual(req_mock.call_count, 1)
        sleep_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
