from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.fields import CONTOUR_MODES, DEFAULTS, FIELDS


class AssessmentDockWidget(QDockWidget):
    validation_requested = pyqtSignal()
    config_requested = pyqtSignal()
    run_requested = pyqtSignal()

    def __init__(self, iface, parent=None):
        super().__init__("Preliminary Site Assessment", parent)
        self.iface = iface
        self.setObjectName("PreliminarySiteAssessmentDock")
        self._line_edits = {}
        self._contour_combo = None
        self._log = None
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("PreliminarySiteAssessmentRoot")
        outer = QVBoxLayout(root)

        intro = QLabel(
            "Collect the measured inputs for a preliminary site assessment. "
            "This version writes a site.yml file and can run the portable assessment in this QGIS session."
        )
        intro.setWordWrap(True)
        outer.addWidget(intro)

        form = QFormLayout()

        for key in (
            "project_id",
            "project_name",
            "location",
            "site_line",
            "epsg",
            "anchor_e",
            "anchor_n",
            "local_origin_x",
            "local_origin_y",
        ):
            self._add_line(form, key)

        for key, pattern in (
            ("boundary_dxf", "DXF files (*.dxf)"),
            ("context_cell", "CSV.GZ files (*.csv.gz);;CSV files (*.csv)"),
            ("contour_dxf", "DXF files (*.dxf)"),
            ("dem_tif", "GeoTIFF files (*.tif *.tiff)"),
        ):
            self._add_file_row(form, key, pattern)

        for key in (
            "boundary_layer",
            "footprint_layer",
            "units_per_m",
            "contour_radius",
            "output_dir",
            "anchor_display",
            "wind_grid_display",
        ):
            if key == "output_dir":
                self._add_directory_row(form, key)
            else:
                self._add_line(form, key)

        self._contour_combo = QComboBox()
        for value, label in CONTOUR_MODES:
            self._contour_combo.addItem(label, value)
        form.insertRow(0, FIELDS["contour_mode"], self._contour_combo)
        outer.addLayout(form)

        buttons = QHBoxLayout()
        validate_button = QPushButton("Check inputs")
        validate_button.setObjectName("psaValidateButton")
        validate_button.clicked.connect(self.validation_requested.emit)
        write_button = QPushButton("Write site.yml")
        write_button.setObjectName("psaWriteButton")
        write_button.clicked.connect(self.config_requested.emit)
        run_button = QPushButton("Run assessment")
        run_button.setObjectName("psaRunButton")
        run_button.setEnabled(True)
        run_button.setToolTip("Write site.yml and run the assessment in this QGIS session.")
        run_button.clicked.connect(self.run_requested.emit)
        buttons.addWidget(validate_button)
        buttons.addWidget(write_button)
        buttons.addWidget(run_button)
        outer.addLayout(buttons)

        limits = QLabel(
            "Limitations: preliminary only. Not a survey, not a statutory approval, and not a design proposal. "
            "Missing field evidence stays written as a survey gap. Do not publish client geometry without permission."
        )
        limits.setWordWrap(True)
        limits.setObjectName("PreliminarySiteAssessmentLimits")
        outer.addWidget(limits)

        log_label = QLabel("Assessment log")
        log_label.setObjectName("PreliminarySiteAssessmentLogLabel")
        outer.addWidget(log_label)
        self._log = QTextEdit()
        self._log.setObjectName("PreliminarySiteAssessmentLog")
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(500)
        self._log.setPlaceholderText("Engine messages will appear here when you run the assessment.")
        outer.addWidget(self._log)

        self.setWidget(root)

    def _add_line(self, layout, key):
        edit = QLineEdit()
        edit.setText(str(DEFAULTS.get(key, "")))
        edit.setObjectName(f"psa_{key}")
        self._line_edits[key] = edit
        layout.addRow(FIELDS[key], edit)

    def _add_file_row(self, layout, key, pattern):
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit()
        edit.setText(str(DEFAULTS.get(key, "")))
        edit.setObjectName(f"psa_{key}")
        button = QPushButton("Browse")
        button.clicked.connect(lambda: self._browse_file(key, pattern))
        box.addWidget(edit)
        box.addWidget(button)
        self._line_edits[key] = edit
        layout.addRow(FIELDS[key], row)

    def _add_directory_row(self, layout, key):
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit()
        edit.setText(str(DEFAULTS.get(key, "")))
        edit.setObjectName(f"psa_{key}")
        button = QPushButton("Browse")
        button.clicked.connect(lambda: self._browse_directory(key))
        box.addWidget(edit)
        box.addWidget(button)
        self._line_edits[key] = edit
        layout.addRow(FIELDS[key], row)

    def _browse_file(self, key, pattern):
        current = self._line_edits[key].text()
        path, _ = QFileDialog.getOpenFileName(self, FIELDS[key], current, pattern)
        if path:
            self._line_edits[key].setText(path)

    def _browse_directory(self, key):
        current = self._line_edits[key].text()
        path = QFileDialog.getExistingDirectory(self, FIELDS[key], current)
        if path:
            self._line_edits[key].setText(path)

    def collect_fields(self):
        fields = {key: edit.text().strip() for key, edit in self._line_edits.items()}
        fields["contour_mode"] = self._contour_combo.currentData()
        return fields

    def append_log(self, text):
        if self._log is not None:
            self._log.append(str(text).rstrip("\n"))

    def clear_log(self):
        if self._log is not None:
            self._log.clear()

    def set_run_enabled(self, enabled):
        button = self.findChild(QPushButton, "psaRunButton")
        if button is not None:
            button.setEnabled(bool(enabled))
