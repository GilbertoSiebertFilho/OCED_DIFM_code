# OCED_DIFM_code: oced-clean

OCED's raw-data yield cleaning as a Python library and a command line, without the app, made to be plugged into
the DIFM platform. The Python package in this repository is called `oced-clean` (import name `oced_clean`).

Raw yield-monitor data and the field boundary go in. Two things come out: the clean readings as a point shapefile
in the layout of an Ag Leader SMS shapefile export (the same columns, in the same order, with the same field
types), and a cleaning summary. That shapefile goes where the SMS export goes today.

```
raw upload (.cn1 card, GreenStar 3 card, JD-Data .jdl logs, ISOXML task data, Operations Center export)  +  boundary
        |
        v
   oced-clean        import as SMS  ->  clip  ->  Optimize Swath Widths  ->  moisture  ->  speed  ->  dry yield
        |            on request, after the cleaning:  combine factor,  level of the grower's weight
        v
the shapefile for DIFM (zip, SMS shapefile export layout; monitor or adjusted yield)  +  <tag>_sms3s_summary.json
        |
        v
the existing pipeline, where the SMS shapefile export goes today
```

The rules are those of OCED (Olds College Extract Data), the app the Olds College OFPE team cleans its trials with.
The engine inside this package (`src/oced_clean/_engine`) is copied from the OCED repository by a script and is not
edited here (the script only renames the imports, makes the scikit-image import lazy and switches off the PDF reports, see
[Updating the engine](#updating-the-engine-when-oced-changes)), so that this package and the app give the same clean file for the same input and settings; the checks
that hold it to that are under [Tests](#tests). `oced-clean version` prints the OCED version and commit the engine
comes from.

## Status

3 December 2026. The package carries the engine of **OCED 0.4.5** (commit `1fac54b`; `oced-clean version` prints
it). Package version 0.3.0.

| Part | State |
|---|---|
| The library, the command line and the summary (`src/oced_clean/`) | written; follows OCED 0.4.5's own command line step by step |
| The cleaning engine (`src/oced_clean/_engine/`) and OCED's synthetic-data generators (`tests/oced_synthetic/`) | copied from OCED 0.4.5 by `tools/sync_engine.py` |
| Sources read | a `.cn1` card, a GreenStar 3 card, Gen4 `.jdl` logs, ISOXML task data, an Operations Center export, a yield point shapefile (an SMS export, also as KML / KMZ) |
| The shapefile for DIFM, in the SMS shapefile export layout, with the monitor's yield or the adjusted one | written by the engine, handed out as `result.difm_zip` |
| The tests, on synthetic data (`tests/`) | all pass on the developer's computer (Windows 11, Python 3.14), also against a fresh `pip install .` |
| The comparison with OCED 0.4.5 on real raw data (`tools/check_equivalence.py`) | done on the developer's computer: see [The check against OCED on real data](#the-check-against-oced-on-real-data) |
| An upload of this package's shapefile for DIFM to the platform | not done yet |
| Linux, and Python 3.10 to 3.13 | not run: see [Limits](#limits) and [Open questions](#open-questions-for-the-integration) |

What 0.3.0 adds to 0.2.0 (the engine is the same):

- **The grower's bushel weight** can be given with the grower's weight: `grower_bushel_weight` /
  `--grower-bushel-weight`, the "Bushel weight (lb/bu)" box of the grower's weight in the OCED app. With the weight
  and its moisture, which were there already, everything the grower gives can now be passed, and every piece of it
  is optional: see [What the grower gives](#what-the-grower-gives-all-of-it-optional).
- The summary's `adjustment.grower_weight` says more: the weight at the dry moisture, the weight in the grower's
  bushel, and what the leveled yield adds up to over the readings in the boundary and in the clean file.
- `tests/test_grower_values.py` holds each of these values to what this page says it does.

What changed in 0.2.0 from the version before it (OCED 0.3.0 inside), all of it OCED's own change:

- **A point export is imported as SMS's generic import of a point file**: no minimum and no maximum yield, every
  reading kept (OCED 0.3.1). Before, the product's minimum and maximum were applied. Raw monitor data is imported as
  before.
- **The grower's weight without a basis is dry** (at the dry moisture), or wet when its moisture is given (OCED
  0.4.0). `weight_basis` now defaults to `None`, which means that rule; before, it defaulted to `"wet"`. Pass
  `weight_basis="wet"` to keep the old behaviour.
- **SMS's manual Processing Settings** can be given: `manual_swath`, `manual_moisture`, `start_delay`, `stop_delay`,
  `flow_shift` (new options, the values OCED's command line and app take).
- **A unit of a raw card left out by the boundary is said**: a task or combine with some of its readings inside the
  boundary + 50 m, but under the 20 % that chooses a unit, is left out with a warning in the summary (before, it was
  left out without a word).
- The decoders changed in OCED: John Deere raw files are read as SMS reads them (0.3.8), a Case IH / New Holland
  mass-flow count of 65535 is read as no flow and the reading kept, and GreenStar 3 moisture is matched to the
  readings one to one (0.4.1). The readings decoded from the same card can differ from the previous version.
- The equivalence check now also compares the shapefile for DIFM with the one OCED's own writer gives, called with
  the arguments OCED's app gives it (see [The check against OCED on real data](#the-check-against-oced-on-real-data)).
- The summary's `import.manual` shows `null` for a manual swath or moisture whose switch is off (before, it showed
  the default value the engine resolves, which is not used).

Every other option and every name of the result is the same as before.

## Contents

0. [Status](#status)
1. [Install](#install)
2. [Quick start](#quick-start)
3. [Inputs](#inputs)
4. [What it does](#what-it-does)
5. [Outputs](#outputs)
6. [Calling it from the DIFM pipeline](#calling-it-from-the-difm-pipeline)
7. [Parameters](#parameters)
8. [Errors and exit codes](#errors-and-exit-codes)
9. [Limits](#limits)
10. [Tests](#tests)
11. [Updating the engine when OCED changes](#updating-the-engine-when-oced-changes)
12. [Layout of the repository](#layout-of-the-repository)
13. [Open questions for the integration](#open-questions-for-the-integration)
14. [Reviewing and changing the package](#reviewing-and-changing-the-package)

## Install

Python 3.10 or newer, in its own virtual environment:

```bash
python -m venv .venv
```

```bash
.venv/bin/pip install .
```

(On Windows the second command is `.venv\Scripts\pip install .`)

Or straight from GitHub, without a clone:

```bash
.venv/bin/pip install "git+https://github.com/GilbertoSiebertFilho/OCED_DIFM_code.git"
```

This installs the package only, without the tests; to run the tests, clone the repository and install from the
clone as above. Either way, `oced-clean version` prints the OCED version and commit the engine comes from: check
that it is the one in [Status](#status).

Dependencies, all installed by pip: numpy, pandas, geopandas, shapely, pyogrio, pyproj, scipy. Nothing else: no
Streamlit, no matplotlib, no PDF library, no scikit-image, no R.

`constraints-tested.txt` lists the exact versions the package was tested with. To install exactly those:

```bash
.venv/bin/pip install -c constraints-tested.txt .
```

Then run the tests on the machine that will run the package (about three minutes, synthetic data only):

```bash
.venv/bin/pip install pytest
```

```bash
.venv/bin/python -m pytest
```

What was and was not tested is in [Limits](#limits). In short: developed and tested on Windows with Python 3.14;
Linux and older Python versions are untested, and the test suite is the way to find out on your server.

## Quick start

Command line:

```bash
oced-clean clean upload.zip --boundary boundary.geojson --out work/job_123
```

It prints the steps with their limits and counts, and writes the files to `work/job_123/output/`.

Python:

```python
import oced_clean

result = oced_clean.clean_yield(["upload.zip"], "boundary.geojson", "work/job_123")
result.difm_zip         # the shapefile for DIFM, zipped: the clean readings in the SMS shapefile export layout
result.difm_yield       # the yield in it: "monitor" here (nothing was adjusted)
result.clean_zip        # the full clean file, with OCED's extra columns (for checking, not for the upload)
result.summary          # dict: what was read, the import settings, every step with its limits and counts
print(result.text())    # the same as a short text report
```

With the grower's weight and the combine factor (see [Adjustments](#3-adjustments-after-the-cleaning-on-request)):

```python
result = oced_clean.clean_yield(["upload.zip"], "boundary.geojson", "work/job_124",
                                grower_weight=1_500_000, weight_unit="lb", combine_factor=True)
result.difm_yield       # "adjusted": the yield in the shapefile for DIFM is leveled to the weight
```

```bash
oced-clean clean upload.zip --boundary boundary.geojson --out work/job_124 --grower-weight 1500000 --combine-factor auto
```

`difm_yield="monitor"` / `--difm-yield monitor` keeps the monitor's yield in the file whatever was adjusted.

Everything the grower gives is optional. Pass what is known and leave the rest out (the numbers below are made up;
see [What the grower gives](#what-the-grower-gives-all-of-it-optional)):

```python
result = oced_clean.clean_yield(["upload.zip"], "boundary.geojson", "work/job_125",
                                grower_weight=25_000, weight_unit="bu",      # the weight of the field
                                weight_moisture=15.2,                        # the moisture of the weighed grain
                                grower_bushel_weight=62.5)                   # what one of those bushels weighs, lb
```

For a shell script or a job runner, `--json` prints one JSON document on standard output and sends the progress
lines to standard error:

```bash
oced-clean clean upload.zip --boundary boundary.geojson --out work/job_123 --json --quiet
```

## Inputs

### The upload

One or more files, folders or zips. A zip may hold folders and other zips. The package finds what is inside.

| Source | What to upload | Read as |
|---|---|---|
| Case IH / New Holland (displays that write a `.cn1` card, such as the AFS Pro 700) | the card folder that ends in `.cn1`, or a zip of it | `cnh_cn1` |
| John Deere GreenStar 3 | the card (`RCD/EIC/...` with `.fdd` and `.fdl` files), or a zip of it | `jd_gs3_rcd` |
| John Deere Gen4 / G5 | the `JD-Data` folder with its `.jdl` logs, or a zip of it; several combines together is fine | `jd_jdl` |
| ISOXML task data (ISO 11783-10, any maker's display) | the `TASKDATA` folder (`TASKDATA.XML` with its `TLG*.XML` and `TLG*.BIN` time logs), or a zip of it; several sets together, and a zip of zipped sets as a telematics portal hands them out, are fine | `isoxml` |
| John Deere Operations Center | the harvest shapefile export (with its `-Deere-Metadata.json`); both the per-second export and the export with one point per header section | `point_export`, `jd_ops_center_sections` |
| A yield point shapefile | columns named as in an SMS export or an Operations Center export | `point_export` |

ISOXML task data is read for its harvest logs only: a time log that holds a yield value. Task data of a planter or
a sprayer is not a harvest, and the message says so. No other monitor format is read. Yield points in a KML or KMZ
file are converted and read as a point export.

A raw card usually holds many fields and seasons. The package reads it in **units**: one task (Case IH), or one
combine and field and season (John Deere, ISOXML). The boundary chooses the units: every unit of the latest season with
20 % or more of its readings inside the boundary (plus 50 m) is read. A unit with some readings inside but under
20 % is left out, and a warning in the summary names it with its share (if that combine did cut part of the field,
choose the units by hand). To choose by hand, use `units`, `field` or
`year`; `oced-clean inspect` lists the units of an upload.

One run cleans one harvest: one field, one crop, one season. Units of several fields, crops or seasons in one run
are refused unless `allow_mixed` is set.

When the upload holds several datasets (for example two shapefiles), the run stops and lists them. Choose one with
`candidate`.

### The boundary

A polygon file: `.shp` (with its `.shx`, `.dbf`, `.prj`), a `.zip` of a shapefile, `.geojson`, `.gpkg`, `.kml` or
`.kmz`, in any coordinate system (WGS 84 is assumed when the file names none).

- A field boundary: one polygon or multipolygon. Readings outside it are removed.
- A trial design (several plot polygons, with or without a headland polygon): the readings outside the union of
  the polygons are removed, and the clean file gets two more columns, `Plot_Id` and `Tgt_Rate`.
- A file with several separate field boundaries is refused until `boundary_feature` says which polygon is the field.

Without a boundary (`boundary=None`, `--no-boundary`) nothing is clipped. Use that only on purpose: readings of
roads, yards and neighbouring fields then enter the means the filters are built on.

## What it does

### 1. Import as SMS

Ag Leader SMS applies "Processing Settings" when it reads a harvest. The package applies the same ones, with the
values SMS itself uses for each source, so the data that is cleaned is the data SMS would hold.

| Setting | John Deere (GreenStar 3, Gen4, Operations Center) and ISOXML task data | Case IH / New Holland and other point files |
|---|---|---|
| Weight to volume (lb/bu) and dry moisture (%) | from the crop of the file | SMS's product table (below) |
| Minimum yield volume | 5 bu/ac | Case IH / New Holland cards: the product's (5 bu/ac for cereals, 10 for canola and flax); point files: none (0) |
| Maximum yield volume | 10,000 bu/ac | Case IH / New Holland cards: the product's (300 wheat, 200 barley, 400 canola ...); point files: none |
| Expand dry moisture | off | off |
| Manual swath, manual moisture | off | off |
| Start delay, stop delay, flow shift | 0 s | 0 s |

A point file (an Operations Center export, an SMS export, any other yield point shapefile) is imported as SMS's
generic import of a point file: every reading is kept, the dry yield is computed again with the product's weight
to volume and dry moisture. An Operations Center export takes its crop from its metadata.

SMS's product table as the package holds it (`oced_clean._engine.sms_import.SMS_PRODUCTS`):

| Product | lb/bu | Dry moisture % | Min to max bu/ac |
|---|---|---|---|
| Wheat - Spring | 60 | 13.5 | 5 to 300 |
| Wheat - Durum | 60 | 13.0 | 5 to 300 |
| Barley | 48 | 14.5 | 5 to 200 |
| Canola | 50 | 8.5 | 10 to 400 |
| Field Peas, Chick Peas | 60 | 13.0 | 5 to 200 |
| Lentils | 60 | 14.0 | 5 to 200 |
| Oats | 32 | 14.0 | 5 to 200 |
| Flax | 60 | 10.0 | 10 to 400 |
| Rye | 56 | 14.0 | 0 to 500 |

What the import does to the readings:

- the dry yield is computed again from the wet mass, the moisture and the two values above. "Expand dry moisture
  off" means grain drier than the dry moisture is not raised to it (the dry yield equals the wet yield there);
- readings with a dry yield below the minimum or above the maximum are left out;
- nothing else changes. The summary says how many readings were left out and where every value came from.

Every value can be set by the caller (`product`, `weight_to_volume`, `dry_moisture`, `min_yield`, `max_yield`,
`expand_dry_moisture`, and SMS's manual values `manual_swath`, `manual_moisture`, `start_delay`, `stop_delay`,
`flow_shift`). A value given by the caller wins. The manual values do what SMS's do: the manual swath replaces the
logged width and scales the per-area yields by logged / manual (the grain mass is kept); the manual moisture puts
every reading at that moisture (used with two decimals) and computes the dry yield again; the delays leave out the
first / last seconds of every pass; the flow shift moves the grain of a reading to the position logged that many
seconds earlier (+) or later (-).

### 2. The SMS 3-sigma cleaning

The steps, in this order. The summary lists them in the same order with the same ids.

| Id | Step | Rule |
|---|---|---|
| S1 | Clip to field boundary | A reading whose logged point is outside the boundary is removed. A point on the edge is inside. |
| S0 | Import check | A reading with no position, no yield, or a dry yield below the import's minimum is removed. After the import above this removes nothing. |
| S2 | Optimize Swath Widths | In harvest time order across all combines, each reading's rectangle (width by distance) is tested against the ground already cut. A fully overlapped reading is removed. A partly overlapped one is narrowed to the strip not yet cut and moved to its centre, and its per-area values (yield, mass per area) are multiplied by old area / new area, so grain mass is conserved. |
| S3 | Moisture | Keep mean ± 3 SD. |
| S4 | Speed | Keep mean ± 3 SD. |
| S5a | Dry yield, pass 1 | Keep mean ± 3 SD of the yield as scaled by S2. |
| S5b ... | Dry yield, pass 2 ... | Run only when the pass before it cut the SD by more than 25 %. |

How the limits are made, for S3 to S5:

- the mean and the SD are computed again before every step, on the readings still alive at that point;
- the mean is the plain mean of the points and the SD is the SD of the points (divisor n), as SMS shows them in
  Edit Legend;
- the limits are mean − 3 SD and mean + 3 SD, rounded half up to two decimals, as a person types them in SMS; a
  lower limit below zero becomes 0; a reading equal to a limit is kept;
- a reading with no value of the filtered attribute (an empty moisture or speed cell) is not removed by that
  filter; the summary counts them.

One cleaning unit per combine: with several combines, each combine gets its own mean, SD and limits in S3 to S5,
computed over all its tasks and days. With one combine there is one unit for the field. S1, S0 and S2 always run
over everything together. `group_by="task"` makes one unit per task instead (one task = one Case IH task log, or one
combine and day for John Deere logs); `group_by="field"` makes one unit of everything.

These rules are fixed. The order of moisture and speed, the 3 SD, the 25 % and the rounding are not parameters of
this package.

### 3. Adjustments after the cleaning (on request)

Two corrections of OCED can follow the cleaning. Neither runs unless it is asked for, and neither changes which
readings are kept or any column of the monitor: each adds a column to the full clean file.

| Adjustment | Asked for with | What it does | Column added |
|---|---|---|---|
| Combine factor | `combine_factor=True` (several combines) | Compares the combines where they harvested side by side and, where the difference is proven, multiplies the dry yield of each combine by its factor, the reference combine staying at 1. | `Yld_Harm` |
| Grower's weight | `grower_weight=...` | Level factor = the grower's weight / the monitor's total over every reading inside the boundary, compared as a mass. The dry yield (after the combine factor, when one was applied) is multiplied by it. | `Yld_Level` |

The combine factor is applied only when OCED's own conditions hold; they are the engine's, not parameters here. In
short, with the default method (`auto`): the combines met on interleaved or mixed passes, the factor differs from 1
by more than 1 % and at most 10 %, its confidence interval excludes 1, and one factor fits both halves of the field.
Where the combines cut the field in blocks no factor is applied, because the machine and the ground cannot be told
apart; the grower's weight then levels the whole field. `combine_factor="machine"` applies the ratio of the
whole-field means anyway, which OCED marks as a red light. `summary["adjustment"]` gives the factor of every
combine and the engine's sentence on why it was or was not applied.

#### What the grower gives (all of it optional)

The weight of the field, the moisture of the weighed grain and the bushel weight are not always known. Each one is
its own option: pass what is known and leave the rest out (`None`). Nothing has to be invented, and a run with none
of them is the SMS 3-sigma sequence alone.

| What is known | Option | What it does | When it is left out |
|---|---|---|---|
| The weight of the field (scale tickets, the grain cart) | `grower_weight`, with `weight_unit`: `lb`, `kg`, `t` (metric tonne), `bu`, or `bu/ac` (the grower's yield per acre, made a total with the boundary's acres or `weight_area_ac`) | The map is leveled to it: `Yld_Level` = the dry yield × the level factor, and the shapefile for DIFM carries that yield. | Nothing is leveled. The shapefile for DIFM carries the monitor's yield. |
| The moisture of the weighed grain, % | `weight_moisture` | The weight is brought to the dry moisture of the map before it is compared: × (100 − moisture) / (100 − dry moisture). Grain weighed drier than the dry moisture stays as weighed, which is the rule of the map's own dry yield. | The weight is taken as already at the dry moisture (`weight_basis` `"dry"`, the default without a moisture). `weight_basis="wet"` without a moisture compares it with the monitor's wet total. |
| The grower's bushel weight, lb/bu (a grain analysis, an elevator's test weight) | `grower_bushel_weight` | A weight in `bu` or `bu/ac` is then bushels of that weight: it is converted through its mass (bu × this weight / the bushel weight of the file) before it is compared. A weight in `lb`, `kg` or `t` is a mass and is compared as a mass whatever the bushel: no number changes, and the summary reports the weight in that bushel. | Bushels are compared as given: trade bushels (a weight divided by the standard bushel). |
| The bushel weight and the dry moisture the map itself is to be in | `weight_to_volume`, `dry_moisture`: values of the [import](#1-import-as-sms), with or without a weight | Every reading's dry yield is computed again from its wet mass and its moisture with these two values. | The values SMS gives the source (the crop definition of a John Deere file, SMS's product table otherwise). |

There are two bushel weights, with two jobs. `weight_to_volume` is the bushel of the **map**: at 62 lb/bu instead of
60, every bu/ac of the file is smaller by 60 / 62, weight or no weight. `grower_bushel_weight` is the bushel of the
**grower's weight**: it says how much grain the grower's bushels are and never changes the bushel the map is written
in. When a grain analysis is to rule the map as well, give its value to both; the grower's bushels then are the
file's bushels and are compared as they are.

How the weight is compared: always as a mass, in the bushel of the file. The level factor is the weight divided by
the monitor's total of the field: every reading inside the boundary counts, also those the cleaning then removes
and those the import left out below its minimum yield. So the leveled yield adds up to the weight over all those
readings, and the clean file, which holds the kept readings only, adds up to less by the grain of the others.
`summary["adjustment"]["grower_weight"]` has every number: the weight in lb and in bu, the bushel used, the weight
at the dry moisture, the monitor's total, the level factor, what the leveled yield adds up to (`leveled_total_bu`,
`clean_file_total_bu`, `clean_file_vs_weight_pct`) and the engine's one-line account of the conversion (`caption`).

The engine warns in `summary["warnings"]` when the grower's values need a person to look: the readings outside the
boundary carry grain (the weight is taken as the boundary's; the warning gives the level factor it would be if the
weight covers every reading), a yield per acre is over other acres than the ground harvested, the grower's bushels
and the file's weigh differently, or a point file was made with another bushel weight than the one given to the
import.

`weight_basis` can be given as `"dry"` or `"wet"`; without it, OCED's rule applies: wet when `weight_moisture` is
given, dry otherwise. A moisture, acres or a bushel weight without `grower_weight` is refused with a message, because
they describe the weight.

**Which yield goes to DIFM** is `difm_yield`:

| `difm_yield` | The shapefile for DIFM carries | File name |
|---|---|---|
| `"monitor"` | the monitor's yield after the SMS 3-sigma sequence, nothing else | `<tag>_sms3s_clean_DIFM.zip` |
| `"adjusted"` | the adjusted yield: `Yld_Vol_Dr` is the adjusted column, and `Yld_Mass_D`, `Yld_Mass_W` and `Yld_Vol_We` are multiplied by the same factor, reading by reading; every other column is unchanged | `<tag>_sms3s_clean_adjusted_DIFM.zip` |
| not given | adjusted when the cleaning adjusted something, monitor otherwise | |

`"adjusted"` without `grower_weight` or `combine_factor` is refused. Asked for but nothing was applied (a factor
that is not proven), the file is the monitor one; `result.difm_yield` and `summary["difm_file"]` say which it is.

## Outputs

Everything lands in the work folder given as `out_dir` / `--out`:

```
<out_dir>/
  input/      the upload, unpacked
  decoded/    <tag>_decoded.shp    every reading decoded from the raw data (raw uploads only)
              <tag>_imported.shp   the readings after the import as SMS: the input of the cleaning
  output/     <tag>_sms3s_clean_DIFM.zip                     the upload (result.difm_zip), monitor's yield; or
              <tag>_sms3s_clean_adjusted_DIFM.zip            the upload with the adjusted yield
              <tag>_sms3s_clean.shp  .shx .dbf .prj .cpg     the full clean file
              <tag>_sms3s_clean.zip                          the same five files, zipped
              <tag>_sms3s_flagged.shp ... and .zip           every reading inside the boundary, kept or not
              <tag>_sms3s_summary.json                       the cleaning summary
              <tag>_sms3s_cleaning.json                      the engine's full record of the run
```

`<tag>` is the field name and year of a raw card (`Home_Quarter_2026`), or the file name of a point file. Set it
with `tag`. `cleanup=True` / `--cleanup` removes `input/` and `decoded/` at the end.

### The shapefile for DIFM

`result.difm_zip`: one zip, written by OCED's engine next to the full clean file and named after it
(`<tag>_sms3s_clean_DIFM.zip`, or `<tag>_sms3s_clean_adjusted_DIFM.zip` with the adjusted yield; `result.difm_yield`
says which). The kept readings, one point each: the same readings, in the same order and at the same positions as
the full clean file below, written the way Ag Leader SMS writes a shapefile export of a grain harvest. The columns,
in this order:

| # | Column | DBF type | Unit | Meaning |
|---|---|---|---|---|
| 1 | `Field` | C (text) | | field name |
| 2 | `Dataset` | C (text) | | task or log of the reading |
| 3 | `Product` | C (text) | | crop |
| 4 | `Obj__Id` | N, 18 wide, 0 decimals | | record number |
| 5 | `Distance_f` | N | ft | distance travelled |
| 6 | `Track_deg_` | N | degrees | heading, clockwise from north |
| 7 | `Duration_s` | N | s | time the reading stands for |
| 8 | `Elevation_` | N | ft | GNSS altitude |
| 9 | `Time` | D (date) | | date of the reading, the date only |
| 10 | `Swth_Wdth_` | N | ft | swath width after Optimize Swath Widths |
| 11 | `Y_Offset_f` | N | ft | lateral offset; 0 when there is none |
| 12 | `Moisture__` | N | % | grain moisture, wet basis |
| 13 | `Yld_Mass_W` | N | lb/ac | wet mass per area (×) |
| 14 | `Yld_Vol_We` | N | bu/ac | wet volume (×) |
| 15 | `Yld_Mass_D` | N | lb/ac | mass per area at the dry moisture (×) |
| 16 | `Yld_Vol_Dr` | N | bu/ac | **dry yield: the column to analyse** (×) |
| 17 | `Speed_mph_` | N | mph | ground speed |
| 18 | `Date` | D (date) | | date of the reading |

- (×) In the adjusted file these four columns carry the adjustment: `Yld_Vol_Dr` is the adjusted yield of the full
  clean file (`Yld_Harm` or `Yld_Level`), and the other three are multiplied by the same factor, reading by reading.
  In the monitor file they are the monitor's values as cleaned. Every other column is the same in both.
- Coordinates are WGS 84, and the `.prj` is the ESRI definition `GCS_WGS_1984`.
- Numbers are written with 6 decimals (DBF `N` 24 wide), text in 80 characters.
- `Time` and `Date` are true DBF date fields (type `D`, eight characters, `YYYYMMDD`), not text. They hold the
  calendar day of each reading. A time logged in UTC (John Deere logs) is dated in the clock time of the computer
  that runs the package, as SMS dates it on the computer it runs on: **set the server's time zone to the field's**
  (the `TZ` environment variable on Linux), or readings of the evening get the next day's date. Other sources are
  dated by their own clock.
- A column the upload does not have (an Operations Center export has no `Field`, `Dataset`, `Product`,
  `Duration_s`, `Yld_Vol_We` or `Yld_Mass_D`) is filled only with what follows exactly from the file and its import:
  mass and volume from each other through the bushel weight of the import, the duration from the time step of the
  readings, the field and the crop from the export's metadata, `Dataset` = the combine of the reading. What does
  not follow stays empty, and `summary["difm_file"]` says so in `notes` and `warnings`. An empty elevation (task
  data whose display logs none) stays empty.
- The zip holds `.shp`, `.shx`, `.dbf`, `.prj` and `.cpg`, named as the zip, with nothing else and no folder. The
  same clean file gives the same zip, byte for byte. A zip over 10 MB is reported as a warning.
- No other column is in it. What OCED adds (the combine id, the day, the session, the swath width as logged, the
  adjusted yields beside the monitor's) is in the full clean file and in the summary.

`tests/test_difm_file.py` checks every line of this on synthetic uploads, reading the zip and the `.dbf` header
itself, for the monitor file and for the adjusted one.

### The full clean shapefile

Not the file to upload: the Define Features page of the platform does not get through it. It is the file to open
when a result needs checking. Points, WGS 84 (EPSG:4326), one per kept reading. For raw data the columns are these,
in this order (the names and units of an SMS point export):

| Column | Unit | Meaning |
|---|---|---|
| `Field` | | field name on the monitor |
| `Dataset` | | task or log of the reading |
| `Product` | | crop name on the monitor |
| `Obj__Id` | | record number within the dataset |
| `Time` | | time of the reading |
| `Duration_s` | s | time the reading stands for |
| `Elevation_` | ft | GNSS altitude |
| `Speed_mph_` | mph | ground speed |
| `Distance_f` | ft | distance travelled |
| `Track_deg_` | degrees | heading, clockwise from north |
| `Swth_Wdth_` | ft | swath width after Optimize Swath Widths |
| `Moisture__` | % | grain moisture, wet basis |
| `Yld_Mass_W` | lb/ac | wet mass per area |
| `Yld_Mass_D` | lb/ac | mass per area at the dry moisture |
| `Yld_Vol_We` | bu/ac | wet volume |
| `Yld_Vol_Dr` | bu/ac | **dry yield: the column to analyse** |
| `Machine` | | combine id (serial number); one value per combine |
| `Src_Fmt` | | the format the reading was decoded from |
| `Crop` | | crop key, when the whole file is one known crop |
| `Y_Offset_f` | ft | John Deere Gen4 only; written as 0 (the points are already moved) |

Added by the cleaning, after the columns above:

| Column | Meaning |
|---|---|
| `Yld_Dry_Sy` | the dry yield on another moisture basis (grain drier than the dry moisture is credited). A diagnostic of OCED. **Do not map it as the yield.** |
| `Harv_Day` | calendar day of harvest |
| `Session` | combine and day |
| `Wdth_Raw` | the swath width as logged, before Optimize Swath Widths |
| `Swath_Scl` | old area / new area of the reading in Optimize Swath Widths (1 = unchanged) |
| `Yld_Harm` | only when a combine factor was applied: the dry yield × the factor of the reading's combine |
| `Yld_Level` | only with a grower's weight: the dry yield × the combine factor × the level factor |
| `Yld_Lvl_Sy` | only with a grower's weight: `Yld_Dry_Sy` leveled the same way. A diagnostic, as `Yld_Dry_Sy` is |
| `Plot_Id`, `Tgt_Rate` | only when the boundary is a trial design: the plot and its target rate |

A point file that was uploaded as a shapefile (an Operations Center export, an SMS export) keeps its own columns,
names and order; only the added columns above are appended. For those files `summary["columns"]` says which column
holds what.

The flagged file has the same readings before removal, with `Keep` (1 or 0) and `Rem_By` (the id of the step that
removed the reading: `S0`, `S2`, `S3`, `S4`, `S5a` ...). The readings outside the boundary are not in it.

### The summary

`result.summary`, also written as `<tag>_sms3s_summary.json`. The example below is from the package's synthetic
test data (two made-up combines); every number in it is invented.

```
oced-clean 0.3.0 (OCED engine 0.4.5, commit ............)
input        Point export · Synthetic_two_combines.shp · 5,412 points
import       5,412 of 5,412 readings; product wheat; weight to volume 60.00 lb/bu; dry moisture 13.50 %; ...
boundary     boundary.geojson (33.17 ac)
groups       2 (machine): COMBINE-A, COMBINE-B

step what                      group                      mean       SD    lower    upper  removed     left
S1   Clip to field boundary    all                                                             288    5,124
S0   Import check              all                                                               0    5,124
S2   Optimize Swath Widths     all                                                               0    5,124
S3   Moisture                  COMBINE-A                 14.12     1.27    10.31    17.93       22    2,798
S3   Moisture                  COMBINE-B                 16.10     1.10    12.81    19.39       20    2,284
S4   Speed                     COMBINE-A                  4.57     0.65     2.61     6.53       27    2,771
S4   Speed                     COMBINE-B                  5.53     0.43     4.25     6.80       11    2,273
S5a  Dry yield, pass 1         COMBINE-A                 66.68    14.28    23.85   109.50       27    2,744
S5a  Dry yield, pass 1         COMBINE-B                 71.31    14.55    27.68   114.95       34    2,239
S5b  Dry yield, pass 2         COMBINE-A                 65.47     7.59    42.70    88.25        2    2,742
S5b  Dry yield, pass 2         COMBINE-B                 69.82     7.58    47.09    92.55        2    2,237

readings     5,412 imported, 5,124 in the boundary, 4,979 kept, 4,979 in the clean file
clean yield  Yld_Vol_Dr: mean 67.43 bu/ac, area-weighted average 67.65 bu/ac over 24.90 ac
  combine COMBINE-A: 2,742 of 2,820 readings kept, mean 65.49 bu/ac
  combine COMBINE-B: 2,237 of 2,304 readings kept, mean 69.81 bu/ac
```

The keys of the summary:

| Key | Holds |
|---|---|
| `package` | name and version of this package; `engine`: OCED version, commit, commit date |
| `input` | `dataset` (label), `kind` (`raw` or `export`), `format`, `units` (the units read, each with `share_inside_boundary`), `readings_decoded`, `decoded_totals` (area, wet lb, wet bu, dry bu), `time_basis`, `crop` |
| `import` | `settings` (one line), `values` (product, lb/bu, dry moisture, min, max, expand), `values_from` (where each value came from), `sms_product`, `readings_in`, `readings_imported`, `left_out` (reason: count), `manual` (the manual swath and moisture, the delays and the flow shift in force; `manual_swath_ft` and `manual_moisture_pct` are `null` when their `use_manual_*` switch is off), `warnings` (the import's checks of the file's units) |
| `boundary` | `file`, `area_ac`, `polygons`, `trial_design`, `plots`, `readings_outside`; `null` when no boundary was given |
| `cleaning` | `order`, `k_sd`, `second_yield_pass_when_sd_drop_pct_above`, `group_by`, `groups`, `yield_passes`, `readings_in`, `readings_in_boundary`, `readings_kept`, `steps`, `combines` |
| `cleaning.steps[]` | one row per step and group, in the order they ran: `step`, `name`, `group`, `attribute`, `unit`, `readings_before`, `mean`, `sd`, `lower`, `upper`, `removed`, `remaining`, and for S3 to S5 `sd_after`, `sd_drop_pct`, `no_value` |
| `cleaning.combines[]` | per combine: `readings`, `kept`, `days`, `mean_dry_yield` |
| `result` | `yield_column`, `readings`, `area_ac`, `mean`, `average_area_weighted` (total / area, the "Avg. Yield" of an SMS summary), `median`, `sd`, `min`, `max`, `coordinate_system`, `added_columns`, `swath_changes` |
| `adjustment` | what was done after the cleaning. `combine_factor` (`null` when not asked for): `method_asked`, `method_used`, `reference`, `factors` (per combine; 1 = none), `applied`, `decision` (the engine's sentence per combine). `grower_weight` (`null` when none was given): the weight as given (`value`, `unit`, `basis`, `moisture_pct`, `area_ac`), `weight_lb`, `weight_bu` (in the bushel of the file, `bushel_lb`, taken from `bushel_from`), `compared_on`, `weight_bu_at_dry_moisture` (a wet weight with its moisture; else `null`), `weight_bu_compared`, `growers_bushel_lb` (the grower's bushel weight as given), `weight_bu_in_growers_bushel`, `growers_bushels_converted` (`true` when bushels given were converted through their mass), `monitor_total_bu`, `level_factor`, `level_factor_after_combine_factor`, `leveled_total_bu` (the leveled yield over every reading in the boundary), `clean_file_total_bu` and `clean_file_vs_weight_pct` (the same over the clean file, and its distance from the weight), `caption` (the engine's line on the conversion). `column`: the adjusted yield of the full clean file, and `what`: the engine's description of it as a product; both `null` when nothing was applied |
| `difm_file` | the shapefile for DIFM: `zip` (its name), `zip_bytes`, `yield` (`adjusted` or `monitor`), `yield_asked`, `label` and `line` (the engine's words for which yield it is), `yield_column_of_the_clean_file`, `readings_adjusted`, `factor` (min, max, mean of the per-reading factor), `layout`, `readings`, `fields`, `filled_from_the_import`, `date_from`, `readings_without_date`, `readings_without_yield`, and the writer's `notes` and `warnings` |
| `columns` | which column of the full clean file holds what, with its unit: `yield_volume_dry` (the monitor's), `yield_volume_dry_adjusted` (only when something was adjusted), `yield_mass_dry`, `yield_volume_wet`, `yield_mass_wet`, `moisture`, `swath_width`, `distance`, `speed`, `heading`, `duration`, `time`, `elevation`, `harvester_id`, `dataset`. The shapefile for DIFM needs no such list: its columns are always the eighteen above |
| `files` | the paths of the shapefile for DIFM (`difm_zip`), of the full clean and flagged files and of the engine's record |
| `warnings`, `checks`, `notes` | what the engine wants a person to read. `warnings` matter: a combine whose points sit beside its strip, readings with no moisture value, a crop the table does not know; and, starting with `shapefile for DIFM:`, what the writer of that file warns of (readings without moisture, swath width, date or yield; the adjusted yield not being in a monitor file; a zip over 10 MB) |

## Calling it from the DIFM pipeline

Where it goes: after the upload of the raw harvest data and before the step that today receives the SMS shapefile
export. `result.difm_zip` is that step's yield file.

### From Python

```python
import oced_clean

def clean_harvest_upload(upload_paths, boundary_path, job_dir, crop=None):
    """Returns (path of the yield zip for the next step, summary dict)."""
    try:
        result = oced_clean.clean_yield(upload_paths, boundary_path, job_dir, product=crop, cleanup=True)
    except oced_clean.SeveralDatasetsError as e:
        # the upload holds several datasets: e.datasets lists them; ask the user, then pass candidate=<index>
        raise
    except ValueError as e:
        # a problem the user can fix; str(e) says what (wrong boundary, nothing recognised, not a harvest ...)
        raise
    return result.difm_zip, result.summary
```

Notes for the integration:

- **One folder per job.** Two runs must not share an `out_dir`. Runs in different folders can run at the same
  time; the package keeps no global state and writes nothing outside `out_dir`.
- **Define Features.** The shapefile for DIFM always has the same eighteen columns, so the mapping the user does by
  hand today is the one of an SMS export and can be filled in:

  | Feature | Column of the shapefile for DIFM |
  |---|---|
  | Yield, volume (preferred) | `Yld_Vol_Dr`, bu/ac |
  | Yield, mass | `Yld_Mass_D`, lb/ac |
  | Moisture | `Moisture__`, % |
  | Width | `Swth_Wdth_`, ft |
  | Distance | `Distance_f`, ft |
  | Speed | `Speed_mph_`, mph |
  | Heading | `Track_deg_`, degrees |
  | Elevation | `Elevation_`, ft |
  | Date | `Date` (and `Time`, the same date) |

  Width and Moisture are always to be mapped: without the width the platform falls back to the harvester width
  typed in the trial. The engine warns when a reading of the file has no moisture or no swath width, and the
  warning is in `summary["warnings"]` (it starts with `shapefile for DIFM:`).
- **Monitor or adjusted yield.** The mapping above is the same for both files: the adjusted yield is in the same
  columns. When the platform has the grower's weight of the field, pass it as `grower_weight`; with several
  combines, `combine_factor=True`. Keep `result.difm_yield` with the job, so a report can say which yield it used.
- **What the grower gives.** Three boxes can sit beside the upload, none of them required: the weight of the field
  with its unit, the moisture of the weighed grain, and the bushel weight. Pass every box that was filled and `None`
  for an empty one: `grower_weight` and `weight_unit`, `weight_moisture`, `grower_bushel_weight`. With the weight box
  empty nothing is leveled, and a moisture or a bushel weight sent without it is refused (`CleaningError`, with the
  reason). A bushel weight or a dry moisture that is to rule the map itself, with or without a weight, goes to the
  import instead: `weight_to_volume`, `dry_moisture`. The table under
  [What the grower gives](#what-the-grower-gives-all-of-it-optional) says what each value does to the numbers; show
  `summary["warnings"]` to the user, because that is where the engine says when a weight does not fit the readings.
- **Harvester id.** The SMS export layout has no column for the combine, so the shapefile for DIFM has none. Its
  `Dataset` column is the task or log of the reading, which names one combine, but not as an id (for an Operations
  Center export it is the combine itself). The combine of every reading is in `Machine` of the full clean file (its
  serial number, for a raw upload), in the same order as the shapefile for DIFM, and
  `summary["cleaning"]["combines"]` lists the combines with their counts and means. A later step that works per
  combine needs one of the two.
- **Time zone.** Set the server's time zone to the field's before running the package (see the dates of
  [The shapefile for DIFM](#the-shapefile-for-difm)).
- **The crop.** For John Deere data the crop comes from the file. For a Case IH / New Holland card the crop name on
  the card is matched to SMS's product table. When the platform knows the crop of the trial, pass it as `product`;
  it then decides the bushel weight and dry moisture. Mind that these two values change the dry yield: the same
  grain is a different number of bushels at another bushel weight or another dry moisture.
- **Disk.** A full card unpacks to its full size under `input/`. `cleanup=True` removes it when the run ends.
- **Time.** Decoding is the slow part. A card with many fields takes longer than one field's logs, because every
  task of the latest season is decoded once to see whether it lies in the boundary. The swath step works on a
  raster of the field and its memory grows with the field's area.
- **Showing the result.** `result.text()` is a ready report. For a page, `summary["cleaning"]["steps"]` is the
  table and `summary["warnings"]` the list to show.

### From the command line

The same run as a command, for a test by hand or a job runner:

```bash
oced-clean clean upload.zip --boundary boundary.geojson --out work/job_123 --json --quiet --cleanup
```

The exit code is 0 on success, 2 for a problem with the input, 3 for an unexpected error. With `--json` the document
has `"ok": false` and `"error"` in the last two cases.

### Looking at an upload first

```bash
oced-clean inspect upload.zip --out work/look --boundary boundary.geojson --json
```

lists the datasets of the upload and, for a raw card, its units with the share of each inside the boundary. Nothing
is cleaned. In Python: `oced_clean.inspect_upload(inputs, work_dir, boundary)`.

## Parameters

`oced_clean.clean_yield(inputs, boundary, out_dir, **options)` and `oced-clean clean <inputs> --boundary FILE --out DIR [options]`.

| Python | Command line | Default | Meaning |
|---|---|---|---|
| `inputs` | positional | required | the uploaded file(s), folder(s) or zip(s) |
| `boundary` | `--boundary FILE` or `--no-boundary` | required | the field boundary or trial design; `None` / `--no-boundary` = no clip |
| `out_dir` | `--out DIR` | required | the work folder of this run |
| `boundary_feature` | `--boundary-feature N[,M]` | none | which polygon(s) of a file with several field boundaries, 1-based |
| `candidate` | `--candidate N` | none | which dataset of an upload that holds several, 1-based |
| `units` | `--units all` or `--units ID,ID` | by the boundary | raw data: the units to read |
| `field` | `--field NAME` | none | raw data: keep the units of this monitor field name |
| `year` | `--year Y` | latest | raw data: keep the units of this season |
| `allow_mixed` | `--allow-mixed` | off | raw data: allow several fields, crops or seasons in one run |
| `product` | `--product P` | the crop of the data | import: `wheat`, `durum`, `barley`, `canola`, `oats`, `peas`, `lentils`, `flax`, `rye`, `corn`, `soybeans`, or an SMS product name |
| `weight_to_volume` | `--weight-to-volume LB` | by source | import: lb/bu |
| `dry_moisture` | `--dry-moisture PCT` | by source | import: dry moisture, % |
| `min_yield` | `--min-yield BU` | by source | import: minimum yield volume, bu/ac (0 = none) |
| `max_yield` | `--max-yield BU` | by source | import: maximum yield volume, bu/ac |
| `expand_dry_moisture` | `--expand-dry-moisture` | off | import: raise grain drier than the dry moisture to it |
| `manual_swath` | `--manual-swath FT` | none | import: SMS's Use Manual Swath at this width, ft |
| `manual_moisture` | `--manual-moisture PCT` | none | import: SMS's Use Manual Moisture, % (two decimals) |
| `start_delay` | `--start-delay S` | 0 | import: SMS's Start Delay, s |
| `stop_delay` | `--stop-delay S` | 0 | import: SMS's Stop Delay, s |
| `flow_shift` | `--flow-shift S` | 0 | import: SMS's Flow Shift, s (+ earlier, - later) |
| `group_by` | `--group-by` | `auto` | cleaning units: `auto` (per combine), `task`, `machine`, `field` |
| `grower_weight` | `--grower-weight VALUE` | none | adjustment: the weight the grower got for the field, in `weight_unit` |
| `weight_unit` | `--weight-unit` | `lb` | `lb`, `kg`, `t` (metric tonne), `bu`, `bu/ac` (the grower's yield per acre) |
| `weight_basis` | `--weight-basis` | wet with `weight_moisture`, else dry | `dry` (already at the dry moisture) or `wet` (as harvested) |
| `weight_moisture` | `--weight-moisture PCT` | none | moisture of the weighed grain, when the ticket gives it (wet basis only): the weight is brought to the dry moisture before it is compared |
| `weight_area_ac` | `--weight-area-ac AC` | the boundary's area | with `bu/ac`: the acres the grower's yield is over |
| `grower_bushel_weight` | `--grower-bushel-weight LB` | none | what a bushel of the grower weighs, lb/bu: a weight in `bu` or `bu/ac` is converted through its mass (leave it out for trade bushels); a weight in `lb`, `kg` or `t` is only reported in that bushel |
| `combine_factor` | `--combine-factor METHOD` | off | adjustment, several combines: `True` / `auto`, or `cells`, `track`, `point`, `machine` |
| `reference_combine` | `--reference-combine ID` | most kept readings | the combine the others are brought to |
| `difm_yield` | `--difm-yield` | adjusted when something was adjusted | the yield in the shapefile for DIFM: `monitor` or `adjusted` |
| `tag` | `--tag T` | from the data | name prefix of the output files |
| `cleanup` | `--cleanup` | off | remove `input/`, `decoded/` and `sections/` at the end |
| `log` | `--quiet`, `--json` | logging | Python: a function taking one text line (default `logging.getLogger("oced_clean").info`) |

`clean_yield` returns a `CleanResult`: `difm_zip`, `difm_yield`, `clean_shp`, `clean_zip`, `flagged_shp`,
`flagged_zip`, `yield_column` (the yield to map in the full clean file: `Yld_Vol_Dr`, or the adjusted column),
`summary`, `summary_json`, `engine_json`, `out_dir`, and the methods `text()` and `to_dict()`.

`oced_clean.inspect_upload(inputs, work_dir, boundary=None, boundary_feature=None)` returns
`{"datasets": [...], "notes": [...], "message": str}`.

## Errors and exit codes

A problem the user can fix is a `ValueError` whose message says what is wrong and what to do. Two subclasses:
`oced_clean.CleaningError`, and `oced_clean.SeveralDatasetsError` with the list in `.datasets`. Anything else is a
bug or a broken file.

| Situation | What happens |
|---|---|
| Nothing recognised in the upload (or task data without a harvest log) | `CleaningError`; the message lists what is read |
| The upload holds several datasets, none chosen | `SeveralDatasetsError` with `.datasets` |
| A planter or sprayer file | `CleaningError`: not a harvest file |
| No unit of the card has 20 % of its readings in the boundary | `CleaningError`, with the distance to the nearest unit |
| A point file with (almost) no reading inside the boundary | `ValueError`: wrong file or wrong field |
| Units of several fields, crops or seasons | `ValueError`, unless `allow_mixed` |
| Fewer than 30 readings left after the cleaning | `ValueError` naming the step that removed the most; no clean file |
| The boundary file holds several field boundaries | `CleaningError` asking for `boundary_feature` |
| An unknown `product`, a setting out of range | `ValueError` |
| An adjustment option that does not fit (`difm_yield="adjusted"` with no weight and no combine factor, a moisture with a dry-basis weight, a moisture, acres or a bushel weight without a weight, an unknown unit or method) | `CleaningError`, before anything is read or written |

Command line: exit code 0 = done; 2 = one of the above (one line on standard error; with `--json` also
`{"ok": false, "error": ..., "error_type": ...}` on standard output); 3 = unexpected error, with the traceback in
`<out>/error_<time>.log`.

## Limits

Read these before relying on the package.

- **Platform.** Developed and tested on Windows 11 with Python 3.14 and the versions in `constraints-tested.txt`.
  It has not been run on Linux and not on Python 3.10 to 3.13. The code uses no syntax newer than Python 3.9 and
  no call known to be Windows-only, but file names on a monitor card are a known risk on a file system that tells upper from
  lower case. Run the test suite on the server; it holds a card written in capitals for this reason.
- **Formats.** Only the sources in [Inputs](#inputs). Each decoder reads the monitor generations OCED has met; a
  newer display software can change a file layout, and the decoder then either refuses the card or warns in the
  summary. The ISOXML reader follows the standard's own references and not a maker's names, but its rules were
  compared with Ag Leader SMS on the task data of one display model only.
- **Same as OCED, by construction.** The package is not a second implementation: it runs OCED's engine, so it
  shares every limit of OCED. Two checks hold it to OCED's own result: the test suite on synthetic data, and
  `tools/check_equivalence.py` on real raw data ([Status](#status) says which have run).
- **OCED against SMS.** OCED was validated against Ag Leader SMS on the Olds College trials of 2026, for the raw
  data as read and for the clean result. The figures are in Olds College's internal validation report, not here.
  Optimize Swath Widths is OCED's reconstruction of what SMS does, built from SMS's own inputs and outputs; it
  follows SMS closely but is not SMS's code, and the count of narrowed readings can differ a little from SMS.
- **One harvest per run.** One field, one crop, one season. Clean two fields in two runs.
- **A field needs spread.** The limits are typed with two decimals. Data in which every reading has almost the same
  speed (a simulator, a test bench) gives limits such as 4.47 to 4.47 and loses its readings. Real harvests do not
  do this.
- **At least 30 readings** must survive, or no clean file is written.
- **Not in this package** (they are in the OCED app): a scale weight per combine, the grower's weight used only as
  a check without leveling the map, the finer settings of the combine factor (its largest accepted size, whether
  the weight may confirm a larger one), readings removed or kept by hand, the small-area cut of plots after the
  cleaning, management zone maps, the harvest replay, the cleaning of planter and sprayer files, the PDF report and
  the maps, writing the clean data back in the monitor's own format.
- **The adjustments are OCED's, not SMS's.** The SMS 3-sigma sequence is what was compared with Ag Leader SMS. The
  combine factor and the level of the grower's weight come after it and are not part of that comparison; the
  monitor's yield can always be asked for (`difm_yield="monitor"`).
- **Options that are not established against SMS** are not exposed: moving a combine's points sideways before the
  swath step, running the swath step per combine, and running it more than once. The engine reports a combine whose points sit a foot or more
  beside the strip it cut as a warning in the summary; read it.
- **Time zone.** John Deere logs carry UTC. `Harv_Day` and `Session` of the full clean file are made from the local
  day estimated from the longitude. They do not affect which readings are kept unless `group_by="task"`. The dates
  of the shapefile for DIFM follow another rule, the computer's clock (see
  [The shapefile for DIFM](#the-shapefile-for-difm)), so near midnight the two can differ by a day.

## Tests

```bash
python -m pytest
```

Synthetic data only: every name, position and number in the tests is made up. No grower data is in this
repository, and none may be added.

| File | Checks |
|---|---|
| `tests/test_route.py` | the files written, the summary, the clip against the geometry, the import's minimum, the columns |
| `tests/test_difm_file.py` | the shapefile for DIFM: the eighteen columns in order, their DBF types read from the file header, the two date fields, the `.prj`, the zip and its name, and that it holds the readings and values of the full clean file. The adjusted file: `Yld_Vol_Dr` is the adjusted column, the three other yield columns carry the same factor reading by reading, and every other field is byte for byte the monitor file's. The monitor file of a run with a grower's weight: the same records as the file of a run without one |
| `tests/test_rules.py` | the rules, against a second statement of them written in `tests/helpers.py`: order, mean ± 3 SD recomputed before every step, the 25 % rule, one unit per combine, per task, per field |
| `tests/test_raw_formats.py` | one synthetic upload per format through the whole route: `.cn1` card (also in capitals, also zipped), Gen4 `.jdl` logs, GreenStar 3 card, ISOXML task data (also zipped), Operations Center export by section |
| `tests/test_parity.py` | `clean_yield` against the engine's own command line: the clean and flagged shapefiles byte for byte, for every format, with a grower's weight (also without its basis, also with its moisture and the grower's bushel weight) and a combine factor, with SMS's manual import values, and a card whose second task has a few readings inside the boundary (left out and said) |
| `tests/test_grower_values.py` | what the grower gives, each piece alone and all together: without any of it the run is the cleaning alone; the weight alone levels the map by one factor and leaves the cleaning as it was; what the leveled yield adds up to; the moisture of the weighed grain shrinks the weight to the dry moisture, one-sided; the grower's bushel weight changes no number with a weight in lb and converts bushels through their mass; the bushel weight and dry moisture of the map recompute every reading's dry yield |
| `tests/test_errors.py` | every refusal in the table above |
| `tests/test_cli.py` | the command line, `--json`, the exit codes |
| `tests/test_lean.py` | a run loads no plotting, PDF or image library and writes no figure |
| `tests/test_engine_manifest.py` | the copied engine is unchanged since it was copied |

### The check against OCED on real data

`tools/check_equivalence.py` cleans the same raw data with this package and with an unmodified clone of OCED, each
in its own process, and compares the clean and the flagged shapefiles byte for byte, and the shapefile for DIFM
(every file in the zip byte for byte, and the zip's entries). OCED's command line does not write the shapefile for
DIFM: `tools/oced_reference_run.py` runs OCED's command line inside the OCED clone and then writes that file with
OCED's own writer, with the arguments OCED's app gives it. So the reference is OCED's command line, not the
Streamlit app itself: the app builds its cleaning settings a little differently (it passes the import's weight and
moisture to the cleaning only when the import converted the yields), and that the app and OCED's command line give
the same clean file is held by OCED's own tests of the app against its command line. The check needs a clone of OCED with OCED's own
requirements installed, and a `cases.json` that lists the uploads and boundaries. Real data, the cases file and the
report stay on the computer that runs the check: keep them outside the repository or in `local/`, which git
ignores.

Last run, 3 December 2026, against OCED 0.4.5 (`1fac54b`) on the developer's computer: **every case identical**
(the clean and the flagged shapefiles byte for byte, and the shapefile for DIFM file by file), on real uploads of
every kind of source: `.cn1` cards, GreenStar 3 cards, Gen4 `.jdl` logs, ISOXML task data, Operations Center exports
(per second and by header section) and SMS point exports (shapefile and KML), one combine and several. Every upload
was run with the crop given (and for raw data its weight to volume and dry moisture), grouped by combine. Part of
them ran again with the package's defaults (no crop, weight or moisture given, `group_by` automatic). Single
uploads ran with other options: grouped by task and by field, a grower's weight (dry, wet with its moisture, and as
bu/ac), the combine factor, the monitor's yield asked for with an adjustment, and SMS's manual import values.
With package 0.3.0 the same day: a grower's weight with the grower's bushel weight (bushels converted through
their mass, with the moisture of the weighed grain; a weight in lb together with the combine factor; and a yield per
acre with one bushel weight for the map and for the grower), identical again. Python 3.14 on Windows 11.

```bash
python tools/check_equivalence.py --oced ../OCED --cases local/cases.json --work local/equivalence
```

## Updating the engine when OCED changes

The engine is never edited in this repository. To take a newer OCED:

```bash
python tools/sync_engine.py --oced ../OCED --ref main
```

```bash
python -m pytest
```

```bash
python tools/check_equivalence.py --oced ../OCED --cases local/cases.json --work local/equivalence
```

The sync reads the files from the commit itself, applies the three changes listed at the top of
`tools/sync_engine.py` (the package name in the import lines, a lazy import of scikit-image, do-nothing modules in
place of the two PDF reports) and writes `src/oced_clean/_engine/ENGINE_SOURCE.json` with the commit and the hash of
every file. Line endings are kept as the commit holds them (some of OCED's files have CRLF). It stops with a message
if OCED changed in a place one of those changes touches, or if a copied module or a copied test generator starts to
import a module that is not copied. The parts of OCED that the cleaning never runs and that the engine imports only
inside a function (the small-area cut, the management zones, the replay: `LAZY_NOT_COPIED` in the sync) are not
copied; the sync stops if one of them starts to be imported at the top of a module. `python tools/sync_engine.py
--check` verifies that nobody edited the copy.

A format OCED gains comes in by itself: the sync copies every decoder the engine's own list names, and says so. Two
things are then left to do by hand, and a test fails until the first is done: a synthetic upload of the new format
in `tests/test_raw_formats.py`, and the format in [Inputs](#inputs).

After a sync, read the diff of `_engine/run.py` around `_cli`: `oced_clean/api.py` follows that function step by
step, and `tests/test_parity.py` fails if the two drift apart. The shapefile for DIFM is the one part OCED's command
line does not write: `_write_difm` in `api.py` calls the engine's writer as OCED's app does (`write_difm` in OCED's
`app/oced.py`), so read that function's diff too.

## Layout of the repository

```
src/oced_clean/
  __init__.py     the public names
  api.py          clean_yield, inspect_upload, CleanResult, the errors
  cli.py          the oced-clean command
  summary.py      the cleaning summary
  _lean.py        switches the engine's figures off
  _engine/        OCED's engine, copied by tools/sync_engine.py (do not edit); ENGINE_SOURCE.json says from where
tools/
  sync_engine.py        copy the engine from an OCED clone
  check_equivalence.py  this package against OCED on your own data
  oced_reference_run.py OCED's own run of one case (its command line, then its writer of the shapefile for DIFM)
tests/            synthetic data only; tests/oced_synthetic/ holds OCED's own generators, copied by the sync
constraints-tested.txt   the versions the tests ran with
```

## Open questions for the integration

Two things the package cannot decide; the DIFM side should.

1. **The server's Python.** The package needs Python 3.10 or newer and was tested on Windows with Python 3.14 only.
   Which Python (and which operating system) runs the DIFM pipeline? Running `python -m pytest` there after
   `pip install .` answers whether it works.
2. **Time zone and harvester id.** John Deere logs carry UTC, and the dates of the shapefile for DIFM follow the
   clock of the computer that runs the package: should the server run in the field's time zone, or should the
   package take a time zone? And does the pipeline need the combine of every reading (the SMS export layout has no
   column for it; it is in `Machine` of the full clean file and in the summary)?

## Reviewing and changing the package

Questions and proposals go to the GitHub repository as issues; changes as pull requests. The cleaning rules
themselves (everything under `src/oced_clean/_engine/`) are OCED's: a change there is made in OCED first and comes
here with `tools/sync_engine.py`, so that the app and this package keep giving the same file. Changes to the
library, the command line, the summary, the tests and the documentation are made here.
