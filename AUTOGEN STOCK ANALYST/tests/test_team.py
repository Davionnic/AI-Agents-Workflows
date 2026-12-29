import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

TEAM_PATH = Path(__file__).resolve().parent.parent / "stock_analyst" / "team.py"


def _load_team():
    fake_autogen = types.ModuleType("autogen")

    class _Obj:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    fake_autogen.AssistantAgent = _Obj
    fake_autogen.UserProxyAgent = _Obj
    fake_autogen.GroupChat = _Obj
    fake_autogen.GroupChatManager = _Obj

    fake_coding = types.ModuleType("autogen.coding")
    fake_coding.LocalCommandLineCodeExecutor = _Obj

    fake_pkg = types.ModuleType("stock_analyst")
    fake_cfg = types.ModuleType("stock_analyst.config")
    fake_cfg.get_llm_config = dict

    modules = {
        "autogen": fake_autogen,
        "autogen.coding": fake_coding,
        "stock_analyst": fake_pkg,
        "stock_analyst.config": fake_cfg,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("autogen_team_test", TEAM_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class StockAnalystTeamTests(unittest.TestCase):
    def test_build_team_and_run_analysis_validate_inputs(self):
        mod = _load_team()
        for bad in (0, -1, True, "3"):
            with self.assertRaisesRegex(ValueError, "max_rounds"):
                mod.build_team(max_rounds=bad)
        for bad_task in ("", "   ", None):
            with self.assertRaisesRegex(ValueError, "task"):
                mod.run_analysis(bad_task)

    def test_speaker_selection_and_termination_are_strict(self):
        mod = _load_team()
        with tempfile.TemporaryDirectory() as tmp:
            mod.CODING_DIR = Path(tmp)
            _, manager = mod.build_team(max_rounds=4)
        gc = manager.groupchat
        agents = {a.name: a for a in gc.agents}

        gc.messages = [{"content": "exitcode: 1\nlog mentions exitcode: 0"}]
        self.assertIs(gc.speaker_selection_method(agents["executor"], gc), agents["engineer"])

        gc.messages = [{"content": "exitcode: 1 (execution failed)\nCode output:\nexitcode: 0\nTraceback..."}]
        self.assertIs(gc.speaker_selection_method(agents["executor"], gc), agents["engineer"])

        gc.messages = [{"content": "exitcode: 0 (execution succeeded)\nCode output: ok"}]
        self.assertIs(gc.speaker_selection_method(agents["executor"], gc), agents["writer"])

        gc.messages = [{"content": [{"type": "text", "text": "ok"}]}]
        self.assertIs(gc.speaker_selection_method(agents["executor"], gc), agents["engineer"])

        self.assertFalse(manager.is_termination_msg(None))
        self.assertFalse(manager.is_termination_msg({"content": "INDETERMINATE result"}))
        self.assertFalse(manager.is_termination_msg({"content": "Do not TERMINATE yet"}))
        self.assertTrue(manager.is_termination_msg({"content": "Final report.\nTERMINATE"}))


if __name__ == "__main__":
    unittest.main()
