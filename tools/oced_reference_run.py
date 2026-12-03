# -*- coding: utf-8 -*-
"""OCED's own run of one case, for tools/check_equivalence.py: OCED's command line, then the shapefile for DIFM as
OCED's app writes it. Runs INSIDE an OCED clone (PYTHONPATH = the clone), with OCED's unmodified engine:

    python tools/oced_reference_run.py [--difm-yield monitor|adjusted] -- <the arguments of python -m engine.run>

OCED's command line (engine.run.main) writes the clean and the flagged shapefiles but not the shapefile for DIFM:
the app writes that one after the cleaning (app/oced.py write_difm, with the cleaning's own record). This script
runs engine.run.main unchanged, keeps the record its cleaning returns (engine.run.clean is wrapped, nothing else),
and then calls OCED's engine/difm.py write_zip with the arguments the app gives it:

    adjustment  difm.adjustment_of(R, the clean file's fields)               (app: difm_adjustment)
    which       'monitor' when nothing was adjusted, else the yield asked for, else 'adjusted'   (app: difm_yield_of)
    zip         difm.zip_path_for(the clean file, which == 'adjusted')       (app: write_difm)
    source      the decode record of a raw dataset (the one the cleaning got)
    columns     R['columns'];  map_column: run.recommended_yield_column(R)[0]  (app: difm_map_column)
    basis       difm.import_basis(R, imported=<the file the import as SMS read>)  (app: difm_basis)

Nothing of OCED is edited: the wrapper only records what engine.run.clean returns.
"""
from __future__ import annotations

import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    asked = None
    if "--difm-yield" in argv[:argv.index("--") if "--" in argv else len(argv)]:
        i = argv.index("--difm-yield")
        asked = argv[i + 1]
        del argv[i:i + 2]
    if argv and argv[0] == "--":
        argv = argv[1:]
    from engine import run as er
    from engine import difm as ed

    seen = {}
    clean = er.clean

    def recording_clean(shp, out_dir, settings=None, log=print, source=None, **kwargs):
        R = clean(shp, out_dir, settings, log=log, source=source, **kwargs)
        seen.update(R=R, source=source, settings=settings or {})
        return R
    er.clean = recording_clean
    rc = er.main(argv)
    if rc != 0 or "R" not in seen:
        return rc
    R, source, settings = seen["R"], seen["source"], seen["settings"]
    clean_shp = R["files"]["difm_ready_shp"]
    adj = ed.adjustment_of(R, ed.field_names(clean_shp))
    which = "monitor" if adj is None else (asked if asked in ed.YIELDS else "adjusted")
    try:
        map_column = er.recommended_yield_column(R)[0]
    except Exception:                                    # only names the column in a warning of the writer
        map_column = None
    imported = (settings.get("sms_import") or {}).get("all_readings")
    W = ed.write_zip(clean_shp, ed.zip_path_for(clean_shp, which == "adjusted"), source=source,
                     columns=R.get("columns"), map_column=map_column, adjustment=adj, adjusted=which == "adjusted",
                     basis=ed.import_basis(R, imported=imported))
    print(f"shapefile for DIFM ({W.get('yield')} yield): {W.get('zip')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
