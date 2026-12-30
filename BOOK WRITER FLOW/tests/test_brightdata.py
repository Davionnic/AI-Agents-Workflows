import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

TOOL_PATH = (
    Path(__file__).resolve().parent.parent
    / "src"
    / "book_writer_flow"
    / "tools"
    / "brightdata.py"
)


def _load_tool_cls():
    fake_crewai_tools = types.ModuleType("crewai.tools")
    fake_crewai_tools.BaseTool = object
    fake_requests = types.ModuleType("requests")
    fake_requests.RequestException = Exception
    fake_requests.get = mock.MagicMock()
    modules = {
        "crewai": types.ModuleType("crewai"),
        "crewai.tools": fake_crewai_tools,
        "requests": fake_requests,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("bd_tool_test", TOOL_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, mod.BrightDataWebSearchTool


class BrightDataToolTests(unittest.TestCase):
    def test_encodes_proxy_credentials_and_handles_request_error(self):
        mod, cls = _load_tool_cls()
        tool = cls()
        tool.timeout = 10
        env = {
            "BRIGHTDATA_USERNAME": "u@name:1",
            "BRIGHTDATA_PASSWORD": "p/w#d%x",
            "BRIGHTDATA_PROXY_HOST": "proxy.local",
            "BRIGHTDATA_PROXY_PORT": "9999",
        }
        fake_resp = mock.Mock(text="ok")
        fake_resp.raise_for_status = mock.Mock()
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
            mod.requests, "get", return_value=fake_resp
        ) as get_mock:
            out = tool._run("hello")
        self.assertEqual(out, "ok")
        proxy = get_mock.call_args.kwargs["proxies"]["http"]
        self.assertEqual(proxy, "http://u%40name%3A1:p%2Fw%23d%25x@proxy.local:9999")

        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
            mod.requests, "get", side_effect=mod.requests.RequestException("boom")
        ):
            err_out = tool._run("hello")
        self.assertIn("Web search failed: boom", err_out)

        proxy_err = "ProxyError http://u%40name%3A1:p%2Fw%23d%25x@proxy.local:9999 failed"
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
            mod.requests, "get", side_effect=mod.requests.RequestException(proxy_err)
        ):
            redacted = tool._run("hello")
        self.assertIn("Web search failed:", redacted)
        for leaked in ("u@name:1", "p/w#d%x", "u%40name%3A1", "p%2Fw%23d%25x"):
            self.assertNotIn(leaked, redacted)

        for bad_port in ("abc", "0", "70000", "²"):
            bad_env = {**env, "BRIGHTDATA_PROXY_PORT": bad_port}
            with mock.patch.dict(os.environ, bad_env, clear=False), mock.patch.object(
                mod.requests, "get"
            ) as get_mock2:
                port_out = tool._run("hello")
            self.assertIn("Invalid Bright Data proxy port", port_out)
            get_mock2.assert_not_called()

    def test_rejects_blank_query_and_strips_blank_credentials(self):
        mod, cls = _load_tool_cls()
        tool = cls()
        tool.timeout = 10
        with mock.patch.object(mod.requests, "get") as get_mock:
            self.assertIn("blank", tool._run("   "))
            self.assertIn("blank", tool._run(123))
            with mock.patch.dict(
                os.environ,
                {"BRIGHTDATA_USERNAME": "   ", "BRIGHTDATA_PASSWORD": "pw"},
                clear=False,
            ):
                self.assertIn("No live search credentials", tool._run("hello"))
        get_mock.assert_not_called()

        fake_resp = mock.Mock(text="ok")
        fake_resp.raise_for_status = mock.Mock()
        with mock.patch.dict(
            os.environ,
            {
                "BRIGHTDATA_USERNAME": " u ",
                "BRIGHTDATA_PASSWORD": " p ",
                "BRIGHTDATA_PROXY_HOST": "   ",
                "BRIGHTDATA_PROXY_PORT": " ",
            },
            clear=False,
        ), mock.patch.object(mod.requests, "get", return_value=fake_resp) as get_mock:
            self.assertEqual(tool._run("  hi  "), "ok")
        self.assertEqual(
            get_mock.call_args.kwargs["proxies"]["http"],
            "http://u:p@brd.superproxy.io:33335",
        )
        self.assertEqual(get_mock.call_args.kwargs["params"], {"q": "hi"})


if __name__ == "__main__":
    unittest.main()
