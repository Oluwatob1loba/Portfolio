import os

import yaml
from qgis.PyQt.QtCore import QCoreApplication, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QAction, QApplication, QFileDialog, QMessageBox
from qgis.core import QgsProject

from .core.config_writer import write_config
from .core.engine_runner import EngineRunnerError, find_engine_root, run_engine
from .core.validator import validate_fields
from .ui.dock_widget import AssessmentDockWidget


class SiteAssessmentPlugin:
    MENU = "&Preliminary Site Assessment"

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dock = None
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.engine_root = find_engine_root(plugin_dir)
        if self.engine_root is None:
            self.engine_root = os.path.dirname(os.path.dirname(plugin_dir))
        self._running = False
        self._last_config_path = None

    def initGui(self):
        self.action = QAction("Preliminary Site Assessment", self.iface.mainWindow())
        self.action.setObjectName("psaOpenAssessmentPanel")
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu(self.MENU, self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock = None
        if self.action is not None:
            self.iface.removePluginVectorMenu(self.MENU, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self):
        if self.dock is None:
            self.dock = AssessmentDockWidget(self.iface, self.iface.mainWindow())
            self.dock.validation_requested.connect(self.check_inputs)
            self.dock.config_requested.connect(self.write_site_config)
            self.dock.run_requested.connect(self.run_assessment)
            self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        self.dock.show()
        self.dock.raise_()

    def check_inputs(self):
        if self.dock is None:
            return
        ok, errors, warnings = validate_fields(self.dock.collect_fields())
        if errors:
            QMessageBox.critical(self.iface.mainWindow(), "Inputs need attention", "\n".join(errors))
            return
        QMessageBox.information(
            self.iface.mainWindow(),
            "Inputs checked",
            "\n".join(warnings) if warnings else "Inputs look complete for a draft config.",
        )

    def _config_path_from_fields(self, fields):
        output_dir = str(fields.get("output_dir") or "").strip()
        if not output_dir:
            output_dir = os.path.join(self.engine_root or os.getcwd(), "outputs", "example_site")
        if not os.path.isabs(output_dir):
            output_dir = os.path.join(self.engine_root or os.getcwd(), output_dir)
        return os.path.join(output_dir, "site.yml")

    def write_site_config(self):
        if self.dock is None:
            return
        fields = self.dock.collect_fields()
        ok, errors, _ = validate_fields(fields)
        if not ok:
            QMessageBox.critical(self.iface.mainWindow(), "Inputs need attention", "\n".join(errors))
            return

        default = os.path.join(self.engine_root or os.getcwd(), "site.yml")
        target, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(),
            "Write site.yml",
            default,
            "YAML files (*.yml *.yaml)",
        )
        if not target:
            return
        if not target.lower().endswith((".yml", ".yaml")):
            target += ".yml"

        write_config(fields, target, engine_root=self.engine_root)
        QMessageBox.information(
            self.iface.mainWindow(),
            "Configuration written",
            "site.yml was written.\n\nUse Run assessment to execute it in this QGIS session.",
        )

    def run_assessment(self):
        if self.dock is None or self._running:
            return
        fields = self.dock.collect_fields()
        ok, errors, _ = validate_fields(fields)
        if not ok:
            QMessageBox.critical(self.iface.mainWindow(), "Inputs need attention", "\n".join(errors))
            return
        if not os.path.isfile(os.path.join(self.engine_root or "", "run.py")):
            QMessageBox.critical(
                self.iface.mainWindow(),
                "Portable kit not found",
                "The plugin could not find the portable engine.\n\n"
                "Put the kit next to the plugin or set PSA_ENGINE_ROOT to the kit folder.",
            )
            return

        config_path = self._config_path_from_fields(fields)
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        write_config(fields, config_path, engine_root=self.engine_root)
        self._last_config_path = config_path

        self.dock.clear_log()
        self._append_log("Configuration: " + config_path)
        self._append_log("Starting assessment...")
        self._set_running(True)
        QTimer.singleShot(0, self._execute_engine)

    def _set_running(self, running):
        self._running = bool(running)
        if self.dock is not None:
            self.dock.set_run_enabled(not self._running)

    def _append_log(self, text):
        if self.dock is not None:
            self.dock.append_log(text)
        QCoreApplication.processEvents()

    def _execute_engine(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            output_root = run_engine(
                self._last_config_path,
                self.engine_root,
                log_callback=self._append_log,
            )
            self._append_log("Assessment complete.")
            if output_root:
                self._append_log("Output root: " + output_root)
                self._offer_results(output_root)
        except EngineRunnerError as error:
            self._append_log("ERROR: " + str(error))
            QMessageBox.critical(self.iface.mainWindow(), "Assessment failed", str(error))
        except Exception as error:
            self._append_log("ERROR: " + str(error))
            QMessageBox.critical(self.iface.mainWindow(), "Assessment failed", str(error))
        finally:
            QApplication.restoreOverrideCursor()
            self._set_running(False)

    def _offer_results(self, output_root):
        prefix = "PSA"
        try:
            with open(self._last_config_path, encoding="utf-8") as handle:
                config = yaml.safe_load(handle)
            prefix = str(config.get("project", {}).get("drawing_prefix") or "PSA")
        except Exception:
            pass

        pdf_path = os.path.join(output_root, "08_layouts", f"{prefix}_sheets_01-12.pdf")
        project_path = os.path.join(output_root, "05_survey", "placement_check.qgz")

        if os.path.isfile(pdf_path):
            answer = QMessageBox.question(
                self.iface.mainWindow(),
                "Open the drawings",
                "The merged PDF is ready. Open it now?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl.fromLocalFile(pdf_path))

        if os.path.isfile(project_path):
            answer = QMessageBox.question(
                self.iface.mainWindow(),
                "Open the QGIS project",
                "Open the generated QGIS project? This replaces the current project.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                QgsProject.instance().read(project_path)
                self._append_log("QGIS project opened: " + project_path)
