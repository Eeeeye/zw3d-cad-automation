import hashlib
import json
import math
from importlib.resources import files
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TopoDS import TopoDS_Compound

from stepreview.cli import main

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "bracket.step"
NS = {"s": "http://www.w3.org/2000/svg"}


def write_step(path, shape, unit="MM"):
    writer = STEPControl_Writer()
    old = Interface_Static.CVal_s("write.step.unit")
    assert Interface_Static.SetCVal_s("write.step.unit", unit)
    try:
        assert writer.Transfer(shape, STEPControl_AsIs) == IFSelect_RetDone
        assert writer.Write(str(path)) == IFSelect_RetDone
    finally:
        assert Interface_Static.SetCVal_s("write.step.unit", old)


def unpack(file):
    with ZipFile(file) as archive:
        assert set(archive.namelist()) == {"report.json", "drawing.svg"}
        return json.loads(archive.read("report.json")), ET.fromstring(archive.read("drawing.svg"))


def test_bracket_end_to_end(tmp_path):
    output = tmp_path / "review.zip"
    assert main([str(SAMPLE), "-o", str(output)]) == 0
    report, svg = unpack(output)
    schema = json.loads(files("stepreview").joinpath("report-v1.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    validator.validate(report)
    example = json.loads((SAMPLE.parent / "expected" / "report.json").read_bytes())
    validator.validate(example)
    assert example["input_sha256"] == report["input_sha256"]
    assert report["schema_version"] == 1
    assert report["input_sha256"] == hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    g = report["geometry"]
    assert g["size_mm"] == pytest.approx((80, 50, 36))
    volume = 80 * 50 * 8 + 80 * 8 * 28 - math.pi * (2 * 25 + 49) * 8
    assert g["volume_mm3"] == pytest.approx(volume, rel=1e-8)
    # Surface of the L prism, minus both ends of each hole, plus the bore walls.
    area = (
        2 * (50 * 8 + 8 * 28)
        + 80 * (2 * 50 + 2 * 36)
        + math.pi * (2 * 8 * (5 + 5 + 7) - 2 * (25 + 25 + 49))
    )
    assert g["area_mm2"] == pytest.approx(area, rel=1e-8)
    for name, count in report["projection"]["visible_paths"].items():
        paths = svg.findall(f".//s:g[@id='{name}']/s:path", NS)
        assert len(paths) == count > 0
    # Top and front see bores face-on. Each must contain a sampled, curved edge.
    for name in ("top", "front"):
        paths = svg.findall(f".//s:g[@id='{name}']/s:path", NS)
        assert any(p.attrib["d"].count("L") > 8 for p in paths)
    original = output.read_bytes()
    assert main([str(SAMPLE), "-o", str(output), "--force"]) == 0
    assert original == output.read_bytes()


@pytest.mark.parametrize("unit", ["MM", "INCH"])
def test_translated_box_units_and_sheet_alignment(tmp_path, unit):
    source, output = tmp_path / "input.stp", tmp_path / "out.zip"
    write_step(source, BRepPrimAPI_MakeBox(gp_Pnt(812, -320, 480), 25.4, 14, 7).Shape(), unit)
    if unit == "INCH":
        assert "INCH" in source.read_text().upper()
    assert main([str(source), "-o", str(output)]) == 0
    report, sheet = unpack(output)
    g = report["geometry"]
    assert g["min_mm"] == pytest.approx((812, -320, 480))
    assert g["size_mm"] == pytest.approx((25.4, 14, 7))
    assert (g["faces"], g["edges"]) == (6, 12)
    extents = {}
    for name in ("top", "front", "right"):
        paths = sheet.findall(f".//s:g[@id='{name}']/s:path", NS)
        coords = [
            tuple(map(float, p.split(",")))
            for node in paths
            for p in node.attrib["d"][1:].split(" L")
        ]
        xs, ys = zip(*coords, strict=True)
        extents[name] = (min(xs), max(xs), min(ys), max(ys))
    top, front, right = (extents[k] for k in ("top", "front", "right"))
    assert top[:2] == front[:2]
    assert front[2:] == right[2:]
    assert 0 < top[2] < top[3] < front[2] < front[3] < 576
    assert 0 < front[0] < front[1] < right[0] < right[1] < 960
    assert (right[1] - right[0]) == pytest.approx(top[3] - top[2], abs=0.002)


@pytest.mark.parametrize("kind", ["multi", "wire", "corrupt"])
def test_rejected_input_preserves_previous_bundle(tmp_path, kind, capsys):
    source, output = tmp_path / "bad.step", tmp_path / "result.zip"
    output.write_bytes(b"prior result")
    if kind == "wire":
        write_step(source, BRepBuilderAPI_MakeEdge(gp_Pnt(), gp_Pnt(1, 2, 3)).Shape())
    elif kind == "multi":
        b, compound = BRep_Builder(), TopoDS_Compound()
        b.MakeCompound(compound)
        for x in (0, 20):
            b.Add(compound, BRepPrimAPI_MakeBox(gp_Pnt(x, 0, 0), 1, 2, 3).Shape())
        write_step(source, compound)
    else:
        source.write_bytes(b"this is not STEP")
    assert main([str(source), "-o", str(output), "--force"]) == 3
    assert "stepreview:" in capsys.readouterr().err
    assert output.read_bytes() == b"prior result"
    assert not list(tmp_path.glob(".stepreview-*"))


def test_spherical_silhouettes_without_sharp_edges(tmp_path):
    source, output = tmp_path / "sphere.step", tmp_path / "out.zip"
    write_step(source, BRepPrimAPI_MakeSphere(12).Shape())
    assert main([str(source), "-o", str(output)]) == 0
    report, sheet = unpack(output)
    assert report["geometry"]["volume_mm3"] == pytest.approx(4 / 3 * math.pi * 12**3)
    for name in ("top", "front", "right"):
        paths = sheet.findall(f".//s:g[@id='{name}']/s:path", NS)
        assert any(p.attrib["d"].count("L") > 8 for p in paths)
