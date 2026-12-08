import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from site_assessment.core.config_writer import build_config, write_config
from site_assessment.core.validator import validate_fields


class ConfigWriterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dxf = os.path.join(self.temp.name, "boundary.dxf")
        self.cell = os.path.join(self.temp.name, "cell.csv.gz")
        for path in (self.dxf, self.cell):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("placeholder")

    def fields(self):
        return {
            "project_id": "EXAMPLE-SITE",
            "project_name": "EXAMPLE RESIDENTIAL SITE",
            "location": "LOCATION WITHHELD",
            "epsg": "32631",
            "anchor_e": "100.0",
            "anchor_n": "200.0",
            "local_origin_x": "0.0",
            "local_origin_y": "0.0",
            "boundary_dxf": self.dxf,
            "boundary_layer": "A-SITE-BNDY",
            "footprint_layer": "A-SITE-BLDG",
            "units_per_m": "100",
            "context_cell": self.cell,
            "contour_mode": "none",
            "contour_dxf": "",
            "dem_tif": "",
            "contour_radius": "1000",
            "output_dir": os.path.join(self.temp.name, "output"),
            "anchor_display": "COORDINATE WITHHELD",
            "wind_grid_display": "GRID POINT WITHHELD",
        }

    def test_build_config_uses_display_overrides(self):
        config = build_config(self.fields())
        self.assertEqual(config["project"]["anchor_display"], "COORDINATE WITHHELD")
        self.assertEqual(config["analysis"]["contour_source"], "none")
        self.assertIsNone(config["analysis"]["contour_dxf"])

    def test_write_config_creates_yaml(self):
        target = os.path.join(self.temp.name, "site.yml")
        write_config(self.fields(), target)
        self.assertTrue(os.path.isfile(target))
        with open(target, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("anchor_display: COORDINATE WITHHELD", text)

    def test_validator_blocks_missing_files(self):
        fields = self.fields()
        fields["boundary_dxf"] = os.path.join(self.temp.name, "missing.dxf")
        ok, errors, _ = validate_fields(fields)
        self.assertFalse(ok)
        self.assertTrue(any("Boundary DXF" in message for message in errors))


if __name__ == "__main__":
    unittest.main()
