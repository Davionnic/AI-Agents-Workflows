import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

MAIN_PATH = Path(__file__).resolve().parent.parent / "main.py"


def _load_main():
    fake_pkg = types.ModuleType("stock_analyst")
    fake_team = types.ModuleType("stock_analyst.team")
    fake_team.CODING_DIR = Path(".")
    fake_team.run_analysis = mock.MagicMock(return_value="ok")
    with mock.patch.dict(sys.modules, {"stock_analyst": fake_pkg, "stock_analyst.team": fake_team}):
        spec = importlib.util.spec_from_file_location("autogen_stock_main_test", MAIN_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class StockAnalystCliTests(unittest.TestCase):
    def test_parse_args_rejects_non_positive_max_rounds_and_blank_inputs(self):
        mod = _load_main()
        for argv in (
            ["prog", "--max-rounds", "0"],
            ["prog", "--max-rounds", "-2"],
            ["prog", "   "],
            ["prog", "--ticker", "   "],
            ["prog", "--period", "   "],
        ):
            with self.subTest(argv=argv), mock.patch.object(sys, "argv", argv):
                with self.assertRaises(SystemExit) as ctx:
                    mod.parse_args()
                self.assertEqual(ctx.exception.code, 2)

    def test_build_task_strips_valid_ticker_and_period(self):
        mod = _load_main()
        with mock.patch.object(sys, "argv", ["prog", "--ticker", " aapl ", "--period", " 6mo "]):
            args = mod.parse_args()
        task = mod.build_task(args)
        self.assertIn("Analyze AAPL stock", task)
        self.assertIn("'6mo'", task)


if __name__ == "__main__":
    unittest.main()
