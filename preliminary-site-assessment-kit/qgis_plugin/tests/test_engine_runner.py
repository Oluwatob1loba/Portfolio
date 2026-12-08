import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from site_assessment.core.engine_runner import StreamToCallback, find_engine_root


class StreamToCallbackTests(unittest.TestCase):
    def test_emits_complete_lines_and_flushes_remainder(self):
        lines = []
        writer = StreamToCallback(lines.append)
        writer.write("first\nsecond")
        writer.write(" line\nthird")
        writer.flush()
        self.assertEqual(lines, ["first", "second line", "third"])

    def test_partial_writes_do_not_split_lines(self):
        lines = []
        writer = StreamToCallback(lines.append)
        writer.write("hel")
        writer.write("lo\n")
        self.assertEqual(lines, ["hello"])


class FindEngineRootTests(unittest.TestCase):
    def test_finds_kit_above_plugin_folder(self):
        previous = os.environ.pop("PSA_ENGINE_ROOT", None)
        try:
            with tempfile.TemporaryDirectory() as temp:
                kit = os.path.join(temp, "10_engine")
                plugin = os.path.join(kit, "qgis_plugin", "site_assessment")
                os.makedirs(os.path.join(kit, "templates"))
                os.makedirs(plugin)
                for name in ("run.py", "engine.py"):
                    with open(os.path.join(kit, name), "w", encoding="utf-8") as handle:
                        handle.write("# test\n")
                self.assertEqual(find_engine_root(plugin), kit)
        finally:
            if previous is not None:
                os.environ["PSA_ENGINE_ROOT"] = previous

    def test_pointer_file_is_used(self):
        previous = os.environ.pop("PSA_ENGINE_ROOT", None)
        try:
            with tempfile.TemporaryDirectory() as temp:
                kit = os.path.join(temp, "kit")
                plugin = os.path.join(temp, "installed_plugin")
                os.makedirs(os.path.join(kit, "templates"))
                os.makedirs(plugin)
                for name in ("run.py", "engine.py"):
                    with open(os.path.join(kit, name), "w", encoding="utf-8") as handle:
                        handle.write("# test\n")
                with open(os.path.join(plugin, "engine_root.txt"), "w", encoding="utf-8") as handle:
                    handle.write(kit + "\n")
                self.assertEqual(find_engine_root(plugin), kit)
        finally:
            if previous is not None:
                os.environ["PSA_ENGINE_ROOT"] = previous

    def test_environment_override_wins(self):
        with tempfile.TemporaryDirectory() as temp:
            kit = os.path.join(temp, "kit")
            os.makedirs(os.path.join(kit, "templates"))
            for name in ("run.py", "engine.py"):
                with open(os.path.join(kit, name), "w", encoding="utf-8") as handle:
                    handle.write("# test\n")
            previous = os.environ.get("PSA_ENGINE_ROOT")
            os.environ["PSA_ENGINE_ROOT"] = kit
            try:
                self.assertEqual(find_engine_root(os.path.join(temp, "elsewhere")), kit)
            finally:
                if previous is None:
                    os.environ.pop("PSA_ENGINE_ROOT", None)
                else:
                    os.environ["PSA_ENGINE_ROOT"] = previous


if __name__ == "__main__":
    unittest.main()
