"""Run the portable assessment engine from the QGIS plugin process.

The engine already reuses an existing QgsApplication. This adapter keeps that
behaviour: it imports run.py in the current interpreter and redirects stdout
and stderr into the plugin log panel.
"""

import importlib.util
import os
import sys
import traceback


class EngineRunnerError(RuntimeError):
    """Raised when the portable engine cannot complete a run."""


class StreamToCallback:
    """Minimal stdout/stderr replacement that emits complete lines."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, callback):
        self._callback = callback
        self._buffer = ""

    def write(self, text):
        text = str(text)
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._callback(line.rstrip("\r"))
        return len(text)

    def flush(self):
        if self._buffer:
            self._callback(self._buffer.rstrip("\r"))
            self._buffer = ""

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def isatty(self):
        return False

    def fileno(self):
        return -1


def find_engine_root(start_dir=None):
    """Find the portable kit folder that contains run.py, engine.py and templates.

    A future standalone plugin repository can set PSA_ENGINE_ROOT, or place a
    copy of the portable kit next to the plugin folder.
    """
    here = os.path.abspath(start_dir or os.path.dirname(__file__))
    pointer = ""
    pointer_path = os.path.join(here, "engine_root.txt")
    if os.path.isfile(pointer_path):
        with open(pointer_path, encoding="utf-8") as handle:
            pointer = handle.readline().strip()
    candidates = [
        os.environ.get("PSA_ENGINE_ROOT"),
        pointer,
        os.path.abspath(os.path.join(here, "..", "..")),
        os.path.abspath(os.path.join(here, "..", "..", "..")),
        os.path.abspath(os.path.join(here, "..", "10_engine")),
        os.path.abspath(os.path.join(here, "engine")),
        os.path.abspath(os.path.join(here, "..", "engine")),
    ]
    seen = set()
    for candidate in candidates:
        if not candidate:
            continue
        candidate = os.path.abspath(candidate)
        if candidate in seen:
            continue
        seen.add(candidate)
        if (
            os.path.isfile(os.path.join(candidate, "run.py"))
            and os.path.isfile(os.path.join(candidate, "engine.py"))
            and os.path.isdir(os.path.join(candidate, "templates"))
        ):
            return candidate
    return None


def run_engine(config_path, engine_root, log_callback=None):
    """Run run.py in-process and return the reported output root.

    The log callback receives one line at a time. No second QgsApplication is
    created and no child Python process is launched.
    """
    config_path = os.path.abspath(str(config_path or ""))
    engine_root = os.path.abspath(str(engine_root or ""))
    run_path = os.path.join(engine_root, "run.py")
    if not config_path or not os.path.isfile(config_path):
        raise EngineRunnerError("site.yml was not found: " + config_path)
    if not os.path.isfile(run_path):
        raise EngineRunnerError("Portable engine run.py was not found: " + run_path)

    original_stdout = sys.stdout
    original_stderr = sys.stderr
    collected = []

    def emit(line):
        text = str(line)
        collected.append(text)
        if log_callback:
            active_stdout = sys.stdout
            active_stderr = sys.stderr
            try:
                sys.stdout = original_stdout
                sys.stderr = original_stderr
                log_callback(text)
            finally:
                sys.stdout = active_stdout
                sys.stderr = active_stderr

    writer = StreamToCallback(emit)
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    old_argv = list(sys.argv)
    old_path = list(sys.path)
    module_name = "_psa_portable_engine_run"

    try:
        if engine_root not in sys.path:
            sys.path.insert(0, engine_root)
        sys.modules.pop("engine", None)
        sys.modules.pop(module_name, None)
        sys.stdout = writer
        sys.stderr = writer
        sys.argv = [run_path, config_path]

        spec = importlib.util.spec_from_file_location(module_name, run_path)
        if spec is None or spec.loader is None:
            raise EngineRunnerError("Could not load the portable engine.")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        module.main()
    except Exception:
        for line in traceback.format_exc().splitlines():
            emit(line)
        raise EngineRunnerError("Assessment failed; see the panel log for details.")
    finally:
        writer.flush()
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        sys.argv = old_argv
        sys.path[:] = old_path
        sys.modules.pop(module_name, None)
        sys.modules.pop("engine", None)

    output_root = None
    for line in collected:
        if line.startswith("OUTPUT ROOT:"):
            output_root = line.split(":", 1)[1].strip()
    return output_root
