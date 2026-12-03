# -*- coding: utf-8 -*-
"""What the grower gives, every piece of it optional: the weight of the field, the moisture of the weighed grain, the
grower's bushel weight; and the bushel weight and dry moisture the map itself is computed with (the import's). Each
test says what a value does to the numbers and checks it on the files of the run. Every weight, moisture and bushel
weight here is made up."""
from __future__ import annotations

import numpy as np
import pytest

import oced_clean
from tests import helpers
from tests.conftest import quiet

FILE_BUSHEL, FILE_DRY = 60.0, 13.5        # what SMS gives the synthetic point export (its product table: wheat)
WEIGHT_LB, WEIGHT_BU = 110000.0, 1900.0   # a made-up weight of the field, in lb and in bushels
GROWER_BUSHEL = 66.0                      # a made-up bushel weight of the grower, lb/bu
WET, DRIER = 16.0, 10.0                   # made-up moistures of the weighed grain: above and below the dry moisture
MAP_BUSHEL, MAP_DRY = 62.0, 13.0          # a made-up bushel weight and dry moisture for the map (the import)


def _clean(field, tmp_path_factory, name, **options):
    return oced_clean.clean_yield([field["shp"]], field["boundary"], str(tmp_path_factory.mktemp(name)), log=quiet,
                                  **options)


@pytest.fixture(scope="module")
def weight_lb(field, tmp_path_factory):
    """The weight alone, in lb: taken as dry (at the dry moisture)."""
    return _clean(field, tmp_path_factory, "weight_lb", grower_weight=WEIGHT_LB)


@pytest.fixture(scope="module")
def weight_lb_bushel(field, tmp_path_factory):
    return _clean(field, tmp_path_factory, "weight_lb_bushel", grower_weight=WEIGHT_LB,
                  grower_bushel_weight=GROWER_BUSHEL)


@pytest.fixture(scope="module")
def weight_lb_wet(field, tmp_path_factory):
    return _clean(field, tmp_path_factory, "weight_lb_wet", grower_weight=WEIGHT_LB, weight_moisture=WET)


@pytest.fixture(scope="module")
def weight_bu(field, tmp_path_factory):
    """Trade bushels: no bushel weight with them."""
    return _clean(field, tmp_path_factory, "weight_bu", grower_weight=WEIGHT_BU, weight_unit="bu")


@pytest.fixture(scope="module")
def weight_bu_bushel(field, tmp_path_factory):
    return _clean(field, tmp_path_factory, "weight_bu_bushel", grower_weight=WEIGHT_BU, weight_unit="bu",
                  grower_bushel_weight=GROWER_BUSHEL)


@pytest.fixture(scope="module")
def map_values(field, tmp_path_factory):
    """No weight: only the bushel weight and the dry moisture of the map."""
    return _clean(field, tmp_path_factory, "map_values", weight_to_volume=MAP_BUSHEL, dry_moisture=MAP_DRY)


@pytest.fixture(scope="module")
def everything(field, tmp_path_factory):
    return _clean(field, tmp_path_factory, "everything", weight_to_volume=MAP_BUSHEL, dry_moisture=MAP_DRY,
                  grower_weight=WEIGHT_LB, weight_moisture=WET, grower_bushel_weight=GROWER_BUSHEL)


def _weight(r) -> dict:
    return r.summary["adjustment"]["grower_weight"]


def _numbers(r, key) -> np.ndarray:
    return helpers.table(r.clean_shp)[r.summary["columns"][key]["column"]].to_numpy(float)


def _acres(r) -> np.ndarray:
    """The ground of every reading of the clean file: distance x swath width."""
    return _numbers(r, "distance") * _numbers(r, "swath_width") / 43560.0


def _shrink(moisture, dry) -> float:
    """SMS's dry shrink with Expand Dry Moisture off: grain drier than the dry moisture is not raised to it."""
    return min(1.0, (100.0 - moisture) / (100.0 - dry))


# ----------------------------------------------------------------------------------------------- nothing given
def test_without_any_of_them_the_run_is_the_cleaning_alone(field_run):
    P, A = field_run.summary["import"], field_run.summary["adjustment"]
    assert A["grower_weight"] is None and A["column"] is None
    assert field_run.difm_yield == "monitor" and field_run.yield_column == "Yld_Vol_Dr"
    assert (P["values"]["test_weight_lb_bu"], P["values"]["dry_moisture_pct"]) == (FILE_BUSHEL, FILE_DRY)
    assert "you" not in P["values_from"].values()                 # every import value came from the source


# ------------------------------------------------------------------------------------------- the weight alone
def test_the_weight_alone_levels_the_map(weight_lb, field_run):
    """A weight in lb with nothing else: dry basis, compared as a mass in the bushel of the file, and the leveled
    yield is the monitor's x one factor. The cleaning itself is the one of the run without a weight."""
    W = _weight(weight_lb)
    assert (W["unit"], W["basis"], W["moisture_pct"], W["growers_bushel_lb"]) == ("lb", "dry", None, None)
    assert W["bushel_lb"] == pytest.approx(FILE_BUSHEL) and W["weight_bu"] == pytest.approx(WEIGHT_LB / FILE_BUSHEL)
    assert W["level_factor"] == pytest.approx(W["weight_bu"] / W["monitor_total_bu"])
    assert abs(W["level_factor"] - 1.0) > 0.005                   # the made-up weight is not the monitor's total
    assert weight_lb.difm_yield == "adjusted" and weight_lb.yield_column == W["column"] == "Yld_Level"
    monitor, leveled = _numbers(weight_lb, "yield_volume_dry"), _numbers(weight_lb, "yield_volume_dry_adjusted")
    assert np.allclose(leveled, W["level_factor"] * monitor, rtol=0, atol=1e-4)  # the column holds four decimals
    assert np.array_equal(monitor, _numbers(field_run, "yield_volume_dry"))      # the same readings, the same yields


def test_what_the_leveled_yield_adds_up_to(weight_lb):
    """Over every reading in the boundary: the weight. Over the readings of the clean file: the weight less the grain
    of the readings the cleaning removed, and the summary says how much less."""
    W = _weight(weight_lb)
    assert W["leveled_total_bu"] == pytest.approx(W["weight_bu"])
    in_the_file = float((_numbers(weight_lb, "yield_volume_dry_adjusted") * _acres(weight_lb)).sum())
    assert W["clean_file_total_bu"] == pytest.approx(in_the_file, rel=1e-6)
    assert W["clean_file_total_bu"] < W["weight_bu"]
    assert W["clean_file_vs_weight_pct"] == pytest.approx(100.0 * (in_the_file / W["weight_bu"] - 1.0), abs=1e-4)


# ------------------------------------------------------------------------------- the moisture of the weighed grain
def test_the_moisture_of_the_weighed_grain(weight_lb_wet, weight_lb):
    """The same weight, weighed at a moisture above the dry one: brought to the dry moisture before it is compared,
    so the level factor is smaller by exactly that shrink."""
    W, dry = _weight(weight_lb_wet), _weight(weight_lb)
    shrink = _shrink(WET, FILE_DRY)
    assert (W["basis"], W["moisture_pct"]) == ("wet", WET) and shrink < 1.0
    assert W["weight_bu"] == pytest.approx(dry["weight_bu"])                       # as weighed
    assert W["weight_bu_at_dry_moisture"] == pytest.approx(shrink * W["weight_bu"])
    assert W["weight_bu_compared"] == pytest.approx(W["weight_bu_at_dry_moisture"])
    assert W["level_factor"] == pytest.approx(shrink * dry["level_factor"])
    assert f"{WET:.2f} % moisture" in weight_lb_wet.text() and "at the dry moisture" in weight_lb_wet.text()


def test_grain_weighed_drier_than_the_dry_moisture_stays_as_weighed(field, weight_lb, tmp_path):
    """One-sided, as the dry yield of the map: a weight at a moisture below the dry one is not raised."""
    r = oced_clean.clean_yield([field["shp"]], field["boundary"], str(tmp_path / "run"), log=quiet,
                               grower_weight=WEIGHT_LB, weight_moisture=DRIER)
    assert _weight(r)["basis"] == "wet" and _shrink(DRIER, FILE_DRY) == 1.0
    assert _weight(r)["level_factor"] == pytest.approx(_weight(weight_lb)["level_factor"])


# ------------------------------------------------------------------------------------ the grower's bushel weight
def test_bushel_weight_with_a_weight_in_lb_changes_no_number(weight_lb_bushel, weight_lb):
    """A mass is compared as a mass: the grower's bushel weight is reported with the weight in that bushel, and the
    level factor and every leveled yield are those of the run without it."""
    W, plain = _weight(weight_lb_bushel), _weight(weight_lb)
    assert W["growers_bushel_lb"] == GROWER_BUSHEL and W["growers_bushels_converted"] is False
    assert W["weight_bu_in_growers_bushel"] == pytest.approx(WEIGHT_LB / GROWER_BUSHEL)
    assert W["bushel_lb"] == pytest.approx(FILE_BUSHEL) and W["weight_bu"] == pytest.approx(plain["weight_bu"])
    assert W["level_factor"] == plain["level_factor"]
    assert np.array_equal(_numbers(weight_lb_bushel, "yield_volume_dry_adjusted"),
                          _numbers(weight_lb, "yield_volume_dry_adjusted"))
    assert "reported only" in weight_lb_bushel.text()


def test_bushel_weight_with_a_weight_in_bushels_goes_through_the_mass(weight_bu_bushel, weight_bu):
    """Bushels of the grower's own weight: bu x that weight is the mass, and the mass / the file's bushel weight is
    what is compared. Trade bushels (no bushel weight given) are compared as they are."""
    W, trade = _weight(weight_bu_bushel), _weight(weight_bu)
    assert trade["growers_bushel_lb"] is None and trade["growers_bushels_converted"] is False
    assert trade["weight_bu"] == pytest.approx(WEIGHT_BU)
    assert W["growers_bushel_lb"] == GROWER_BUSHEL and W["growers_bushels_converted"] is True
    assert W["weight_bu_in_growers_bushel"] == pytest.approx(WEIGHT_BU)
    assert W["weight_lb"] == pytest.approx(WEIGHT_BU * GROWER_BUSHEL)
    assert W["weight_bu"] == pytest.approx(WEIGHT_BU * GROWER_BUSHEL / FILE_BUSHEL)
    assert W["level_factor"] == pytest.approx(trade["level_factor"] * GROWER_BUSHEL / FILE_BUSHEL)
    # the engine says so where a person reads it
    assert any("the grower's bushels weigh" in w for w in weight_bu_bushel.summary["warnings"])
    assert "converted through their mass" in weight_bu_bushel.text()


def test_a_bushel_weight_equal_to_the_files_changes_nothing(field, weight_bu, tmp_path):
    r = oced_clean.clean_yield([field["shp"]], field["boundary"], str(tmp_path / "run"), log=quiet,
                               grower_weight=WEIGHT_BU, weight_unit="bu", grower_bushel_weight=FILE_BUSHEL)
    W = _weight(r)
    assert W["growers_bushel_lb"] == FILE_BUSHEL and W["growers_bushels_converted"] is False
    assert W["level_factor"] == pytest.approx(_weight(weight_bu)["level_factor"])


def test_one_bushel_weight_for_the_map_and_for_the_grower(field, tmp_path):
    """A grain analysis that rules the map as well: the same value to the import and to the weight. The grower's
    bushels then are the file's bushels and are compared as they are."""
    r = oced_clean.clean_yield([field["shp"]], field["boundary"], str(tmp_path / "run"), log=quiet,
                               weight_to_volume=MAP_BUSHEL, grower_weight=WEIGHT_BU, weight_unit="bu",
                               grower_bushel_weight=MAP_BUSHEL)
    W = _weight(r)
    assert r.summary["import"]["values"]["test_weight_lb_bu"] == MAP_BUSHEL
    assert W["bushel_lb"] == pytest.approx(MAP_BUSHEL) and W["growers_bushels_converted"] is False
    assert W["weight_bu"] == pytest.approx(WEIGHT_BU) and W["weight_lb"] == pytest.approx(WEIGHT_BU * MAP_BUSHEL)
    assert W["level_factor"] == pytest.approx(WEIGHT_BU / W["monitor_total_bu"])


# ----------------------------------------------------------- the bushel weight and the dry moisture of the map
def test_bushel_weight_and_dry_moisture_of_the_map(map_values):
    """Given to the import, without any weight: every reading's dry yield is computed again from its wet mass, its
    moisture and the two values, and nothing is leveled."""
    P = map_values.summary["import"]
    assert (P["values"]["test_weight_lb_bu"], P["values"]["dry_moisture_pct"]) == (MAP_BUSHEL, MAP_DRY)
    assert (P["values_from"]["test_weight_lb_bu"], P["values_from"]["dry_moisture_pct"]) == ("you", "you")
    assert map_values.summary["adjustment"]["grower_weight"] is None and map_values.difm_yield == "monitor"
    wet_mass, moisture = _numbers(map_values, "yield_mass_wet"), _numbers(map_values, "moisture")
    dry_mass = wet_mass * np.minimum(1.0, (100.0 - moisture) / (100.0 - MAP_DRY))
    assert (moisture > MAP_DRY).any() and (moisture < MAP_DRY).any()             # both sides of the dry moisture
    assert np.allclose(_numbers(map_values, "yield_mass_dry"), dry_mass, rtol=1e-9)
    assert np.allclose(_numbers(map_values, "yield_volume_wet"), wet_mass / MAP_BUSHEL, rtol=1e-9)
    assert np.allclose(_numbers(map_values, "yield_volume_dry"), dry_mass / MAP_BUSHEL, rtol=1e-9)


# ------------------------------------------------------------------------------------------------ all together
def test_all_of_it_together(everything, tmp_path):
    """The map in the bushel and at the dry moisture given; the weight in lb at its moisture, brought to that dry
    moisture and turned into that bushel; the shapefile for DIFM carries the leveled yield."""
    P, W = everything.summary["import"]["values"], _weight(everything)
    assert (P["test_weight_lb_bu"], P["dry_moisture_pct"]) == (MAP_BUSHEL, MAP_DRY)
    assert W["bushel_lb"] == pytest.approx(MAP_BUSHEL) and W["weight_bu"] == pytest.approx(WEIGHT_LB / MAP_BUSHEL)
    assert W["weight_bu_compared"] == pytest.approx(_shrink(WET, MAP_DRY) * WEIGHT_LB / MAP_BUSHEL)
    assert W["level_factor"] == pytest.approx(W["weight_bu_compared"] / W["monitor_total_bu"])
    assert W["growers_bushel_lb"] == GROWER_BUSHEL and W["growers_bushels_converted"] is False
    assert W["weight_bu_in_growers_bushel"] == pytest.approx(WEIGHT_LB / GROWER_BUSHEL)
    assert everything.difm_yield == "adjusted"
    difm = helpers.table(helpers.unpack_difm(everything.difm_zip, str(tmp_path / "difm")))
    leveled = _numbers(everything, "yield_volume_dry_adjusted")
    assert np.allclose(difm["Yld_Vol_Dr"].to_numpy(float), leveled, rtol=0, atol=1e-5)
    total = float((difm["Yld_Vol_Dr"].to_numpy(float) * difm["Distance_f"].to_numpy(float)
                   * difm["Swth_Wdth_"].to_numpy(float)).sum() / 43560.0)
    assert total == pytest.approx(W["clean_file_total_bu"], rel=1e-5)
