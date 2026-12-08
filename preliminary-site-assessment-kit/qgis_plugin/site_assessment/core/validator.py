"""Plain-language input checks for the plugin scaffold."""

import os


def _is_number(value):
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def validate_fields(fields):
    """Return (ok, errors, warnings).

    Errors stop the config from being written. Warnings are shown but do not
    block a draft config: they are usually choices the user must confirm.
    """
    errors = []
    warnings = []

    for key, label in (
        ("project_id", "Project ID"),
        ("project_name", "Project name"),
        ("anchor_e", "Measured easting"),
        ("anchor_n", "Measured northing"),
        ("boundary_dxf", "Boundary DXF"),
        ("context_cell", "Open Buildings cell"),
        ("output_dir", "Output folder"),
    ):
        if not str(fields.get(key, "")).strip():
            errors.append(f"Enter {label}.")

    for key, label in (("anchor_e", "Measured easting"), ("anchor_n", "Measured northing")):
        if str(fields.get(key, "")).strip() and not _is_number(fields[key]):
            errors.append(f"{label} must be a number.")

    if str(fields.get("epsg", "")).strip() and not str(fields["epsg"]).strip().isdigit():
        errors.append("Projected CRS must be an EPSG number, such as 32631.")

    if str(fields.get("units_per_m", "")).strip() and not _is_number(fields["units_per_m"]):
        errors.append("Drawing units per metre must be a number.")

    for key, label in (("local_origin_x", "DXF local origin X"), ("local_origin_y", "DXF local origin Y")):
        if str(fields.get(key, "")).strip() and not _is_number(fields[key]):
            errors.append(f"{label} must be a number.")

    for key, label in (
        ("boundary_dxf", "Boundary DXF"),
        ("context_cell", "Open Buildings cell"),
        ("contour_dxf", "3D contour DXF"),
        ("dem_tif", "DEM raster"),
    ):
        value = str(fields.get(key, "")).strip()
        if value and not os.path.isfile(value):
            errors.append(f"{label} was not found: {value}")

    mode = str(fields.get("contour_mode", "auto")).strip().lower()
    has_dxf = bool(str(fields.get("contour_dxf", "")).strip())
    has_dem = bool(str(fields.get("dem_tif", "")).strip())
    if mode == "dxf" and not has_dxf:
        errors.append("Contour mode 'dxf' needs a 3D contour DXF.")
    if mode == "dem" and not has_dem:
        errors.append("Contour mode 'dem' needs a DEM raster.")
    if mode == "auto" and not (has_dxf or has_dem):
        errors.append("Contour mode 'auto' needs either a contour DXF or a DEM.")
    if mode == "none":
        warnings.append("No ground levels will be produced. Drawings will say GROUND LEVELS NOT SUPPLIED.")

    output_dir = str(fields.get("output_dir", "")).strip()
    if output_dir and os.path.exists(output_dir) and not os.path.isdir(output_dir):
        errors.append("Output folder is not a folder.")

    warnings.append("The kit is preliminary: it is not a survey, a statutory approval or a design proposal.")
    if not str(fields.get("anchor_display", "")).strip():
        warnings.append("No display override is set. The measured coordinate will be printed on the sheets.")
    if not str(fields.get("wind_grid_display", "")).strip():
        warnings.append("No wind-grid display override is set. The grid coordinate will be printed on the sheets.")

    return not errors, errors, warnings
