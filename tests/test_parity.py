# -*- coding: utf-8 -*-
"""oced_clean.clean_yield against OCED's own command line (the copied engine's engine.run.main) on the same synthetic
inputs: the clean and the flagged shapefiles must be the same files, byte for byte. This is what keeps the API from
drifting away from OCED's route when either changes."""
from __future__ import annotations

import glob
import json
import os

import pytest

import oced_clean
from oced_clean._engine import run as oced_cli
from tests import helpers
from tests.conftest import quiet
from tests.oced_synthetic import synthetic_cn1

SHAPE_PARTS = (".shp", ".shx", ".dbf", ".prj", ".cpg")


def _bytes(shp):
    out = {}
    for ext in SHAPE_PARTS:
        with open(os.path.splitext(shp)[0] + ext, "rb") as f:
            out[ext] = f.read()
    return out


def _same_as_oceds_command_line(inputs, boundary, tmp_path, cli_extra=(), **api_options):
    r = oced_clean.clean_yield(inputs, boundary, str(tmp_path / "api"), log=quiet, **api_options)
    work = str(tmp_path / "cli")
    argv = [*inputs, "--out", work, *(["--aoi", boundary] if boundary else []), *cli_extra]
    assert oced_cli.main(argv) == 0
    for kind, mine in (("clean", r.clean_shp), ("flagged", r.flagged_shp)):
        theirs = glob.glob(os.path.join(work, "output", f"*_{kind}.shp"))
        assert len(theirs) == 1, theirs
        assert os.path.basename(theirs[0]) == os.path.basename(mine)
        a, b = _bytes(mine), _bytes(theirs[0])
        for ext in SHAPE_PARTS:
            assert a[ext] == b[ext], f"{kind}{ext} differs from OCED's command line"
    return r


def test_point_export(field, tmp_path, capsys):
    _same_as_oceds_command_line([field["shp"]], field["boundary"], tmp_path)


def test_two_combines(combines, tmp_path, capsys):
    _same_as_oceds_command_line([combines["shp"]], combines["boundary"], tmp_path)


def test_two_combines_by_task(combines, tmp_path, capsys):
    _same_as_oceds_command_line([combines["shp"]], combines["boundary"], tmp_path, cli_extra=["--sms-group", "task"],
                                group_by="task")


def test_no_boundary(field, tmp_path, capsys):
    _same_as_oceds_command_line([field["shp"]], None, tmp_path)


def test_import_settings(field, tmp_path, capsys):
    _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path,
        cli_extra=["--product", "barley", "--dry-moisture", "14", "--min-yield", "10", "--max-yield", "150"],
        product="barley", dry_moisture=14.0, min_yield=10.0, max_yield=150.0)


def test_grower_weight(field, tmp_path, capsys):
    """A made-up weight in lb on the wet basis with its moisture: the clean file gets the same leveled column."""
    r = _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path,
        cli_extra=["--scale-ticket", "110000", "--ticket-unit", "lb", "--ticket-basis", "wet", "--ticket-moisture",
                   "14.5"],
        grower_weight=110000.0, weight_unit="lb", weight_basis="wet", weight_moisture=14.5, difm_yield="monitor")
    assert r.yield_column == "Yld_Level"


def test_grower_weight_without_its_basis(field, tmp_path, capsys):
    """No basis given: OCED's default (0.4.0 and later), dry without the ticket's moisture, wet with it."""
    r = _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path, cli_extra=["--scale-ticket", "110000", "--ticket-unit", "lb"],
        grower_weight=110000.0, weight_unit="lb", difm_yield="monitor")
    assert r.summary["adjustment"]["grower_weight"]["basis"] == "dry"
    r = _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path / "wet",
        cli_extra=["--scale-ticket", "110000", "--ticket-unit", "lb", "--ticket-moisture", "14.5"],
        grower_weight=110000.0, weight_unit="lb", weight_moisture=14.5, difm_yield="monitor")
    assert r.summary["adjustment"]["grower_weight"]["basis"] == "wet"


def test_growers_bushel_weight(field, tmp_path, capsys):
    """The grower's own bushel weight travels in the ticket, where the OCED app puts it; OCED's command line takes
    the same ticket from its settings file. Made-up bushels of a made-up weight, at a made-up moisture."""
    ticket = tmp_path / "ticket.json"
    ticket.write_text(json.dumps({"scale_ticket": {"value": 1900.0, "unit": "bu", "basis": "wet", "moisture_pct": 15.0,
                                                   "note": None, "area_ac": None, "test_weight_lb_bu": 63.0}}),
                      encoding="utf-8")
    r = _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path, cli_extra=["--settings", str(ticket)],
        grower_weight=1900.0, weight_unit="bu", weight_moisture=15.0, grower_bushel_weight=63.0, difm_yield="monitor")
    W = r.summary["adjustment"]["grower_weight"]
    assert r.yield_column == "Yld_Level" and W["growers_bushels_converted"] is True and W["basis"] == "wet"


def test_manual_import_values(field, tmp_path, capsys):
    """SMS's Processing Settings typed by hand: manual swath and moisture, start / stop delay, flow shift."""
    r = _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path,
        cli_extra=["--manual-swath", "35", "--manual-moisture", "14.255", "--start-delay", "2", "--stop-delay", "1",
                   "--flow-shift", "3"],
        manual_swath=35.0, manual_moisture=14.255, start_delay=2.0, stop_delay=1.0, flow_shift=3.0)
    M = r.summary["import"]["manual"]
    assert M["use_manual_swath"] is True and M["manual_swath_ft"] == 35.0
    assert M["use_manual_moisture"] is True and M["manual_moisture_pct"] == 14.26       # 2 decimals, half up
    assert (M["start_delay_s"], M["stop_delay_s"], M["flow_shift_s"]) == (2.0, 1.0, 3.0)


def test_manual_import_values_on_a_raw_card(jdl_card, tmp_path, capsys):
    _same_as_oceds_command_line([jdl_card["root"]], jdl_card["boundary"], tmp_path,
                                cli_extra=["--manual-swath", "30", "--start-delay", "1", "--flow-shift", "-2"],
                                manual_swath=30.0, start_delay=1.0, flow_shift=-2.0)


def test_unit_with_a_few_readings_inside_is_left_out_and_said(tmp_path, capsys):
    """A Case IH card whose second task has under 20 % of its readings inside the boundary + 50 m: OCED leaves it out
    of the run and says so (0.4.x); the package does the same and the warning reaches the summary."""
    C = synthetic_cn1.make_card(str(tmp_path / "upload"))
    # the first task's passes (y 200 to 209 m) inside; a narrow strip north whose 50 m buffer reaches the west end
    # of the second task's first pass (y 400 m)
    bnd = helpers.write_polygon(str(tmp_path / "boundary.geojson"), synthetic_cn1.LON0, synthetic_cn1.LAT0,
                                [(-10, 190), (310, 190), (310, 220), (15, 220), (15, 355), (-10, 355)])
    r = _same_as_oceds_command_line([C["root"]], bnd, tmp_path / "runs")
    units = r.summary["input"]["units"]
    assert len(units) == 1 and "SYNTSK01" in units[0]["id"], units
    left = [w for w in r.summary["warnings"] if "left out" in w and "SYNTSK02" in w]
    assert len(left) == 1 and "of its readings" in left[0], r.summary["warnings"]
    share = float(left[0].split("left out: ")[1].split(" %")[0])
    assert 0.0 < share < 20.0, left[0]


def test_grower_yield_per_acre(field, tmp_path, capsys):
    _same_as_oceds_command_line(
        [field["shp"]], field["boundary"], tmp_path,
        cli_extra=["--scale-ticket", "70", "--ticket-unit", "bu/ac", "--ticket-basis", "dry", "--ticket-area-ac", "25"],
        grower_weight=70.0, weight_unit="bu/ac", weight_basis="dry", weight_area_ac=25.0, difm_yield="monitor")


def test_combine_factor(combines, tmp_path, capsys):
    """OCED's command line switches the factor on through its settings file."""
    on = tmp_path / "factor_on.json"
    on.write_text(json.dumps({"machines": {"harmonise": True}}), encoding="utf-8")
    r = _same_as_oceds_command_line(
        [combines["shp"]], combines["boundary"], tmp_path,
        cli_extra=["--settings", str(on), "--factor-method", "machine", "--reference-machine", "COMBINE-B"],
        combine_factor="machine", reference_combine="COMBINE-B", difm_yield="monitor")
    F = r.summary["adjustment"]["combine_factor"]
    assert r.yield_column == "Yld_Harm" and F["reference"] == "COMBINE-B" and F["factors"]["COMBINE-B"] == 1.0


def test_combine_factor_and_grower_weight(combines, tmp_path, capsys):
    on = tmp_path / "factor_on.json"
    on.write_text(json.dumps({"machines": {"harmonise": True}}), encoding="utf-8")
    r = _same_as_oceds_command_line(
        [combines["shp"]], combines["boundary"], tmp_path,
        cli_extra=["--settings", str(on), "--factor-method", "auto", "--scale-ticket", "1900", "--ticket-unit", "bu",
                   "--ticket-basis", "dry"],
        combine_factor=True, grower_weight=1900.0, weight_unit="bu", weight_basis="dry", difm_yield="monitor")
    assert r.yield_column == "Yld_Level"


@pytest.mark.parametrize("card", ["cn1_card", "jdl_card", "gs3", "isoxml_set"])
def test_raw_cards(card, request, tmp_path, capsys):
    C = request.getfixturevalue(card)
    _same_as_oceds_command_line([C["root"]], C["boundary"], tmp_path)


def test_operations_center_sections(ops_sections, tmp_path, capsys):
    _same_as_oceds_command_line([ops_sections["root"]], ops_sections["boundary"], tmp_path)
