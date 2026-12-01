"""Private subprocess entry point: keep native crashes and native stdout out of the CLI."""

import hashlib
import json
import sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .domain import ReviewError
from .kernel import DEFLECTION_MM, load_solid, measure, project
from .sheet import render


def produce(stage: Path) -> None:
    source = stage / "model.step"
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    solid = load_solid(source)
    geometry = measure(solid)
    views = project(solid)
    report = {
        "schema_version": 1,
        "generator": {
            "stepreview": version("stepreview"),
            "cadquery-ocp-novtk": version("cadquery-ocp-novtk"),
        },
        "input_sha256": digest,
        "geometry": asdict(geometry),
        "projection": {
            "convention": "third-angle",
            "curve_deflection_mm": DEFLECTION_MM,
            "visible_paths": {v.name.lower(): len(v.paths) for v in views},
        },
    }
    data = json.dumps(report, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n"
    with ZipFile(stage / "result.zip", "x") as bundle:
        for name, content in (("report.json", data), ("drawing.svg", render(geometry, views))):
            # Fixed timestamps and entry names for reproducible bundles on a given platform.
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, content)


def main(stage: Path) -> int:
    try:
        produce(stage)
    except ReviewError as exc:
        (stage / "error.txt").write_text(str(exc), encoding="utf-8")
        return exc.code
    except (RuntimeError, ValueError) as exc:
        (stage / "error.txt").write_text(
            f"Kernel could not process this part ({type(exc).__name__}).", encoding="utf-8"
        )
        return 3
    except OSError:
        (stage / "error.txt").write_text("Could not write the staged result.", encoding="utf-8")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
