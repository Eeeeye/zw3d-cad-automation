"""Open CASCADE adapter. No meshing, GUI or desktop CAD process is required."""

import math
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_EDGE, TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Iterator, TopoDS_Shape
from OCP.TopTools import TopTools_IndexedMapOfShape

from .domain import Geometry, Path2D, ReviewError, View

DEFLECTION_MM = 0.05
MAX_POINTS_PER_VIEW = 250_000


def load_solid(path: Path) -> TopoDS_Shape:
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise ReviewError(3, "Cannot read a STEP model from the input.")
    reader.SetSystemLengthUnit(1.0)  # Target mm; OCCT converts the STEP file's declared units.
    if reader.NbRootsForTransfer() != 1 or not reader.TransferRoot(1):
        raise ReviewError(3, "Expected exactly one transferable STEP root.")
    shape = reader.OneShape()
    while not shape.IsNull() and shape.ShapeType() == TopAbs_COMPOUND:
        children = TopoDS_Iterator(shape)
        if not children.More():
            break
        shape = children.Value()
        children.Next()
        if children.More():
            raise ReviewError(3, "Multiple bodies or mixed topology are not supported.")
    if shape.IsNull() or shape.ShapeType() != TopAbs_SOLID:
        raise ReviewError(3, "Expected one solid; sheets and wire models are not supported.")
    if not BRepCheck_Analyzer(shape).IsValid():
        raise ReviewError(3, "The transferred solid failed B-rep validation.")
    return shape


def measure(shape: TopoDS_Shape) -> Geometry:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    size = (xmax - xmin, ymax - ymin, zmax - zmin)
    volume, area = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, volume, True)
    BRepGProp.SurfaceProperties_s(shape, area)
    numbers = (*box.Get(), *size, volume.Mass(), area.Mass())
    if not all(map(math.isfinite, numbers)) or min(*size, volume.Mass(), area.Mass()) <= 0:
        raise ReviewError(3, "Expected finite extents and a closed solid with positive volume.")
    faces, edges = TopTools_IndexedMapOfShape(), TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    return Geometry(
        (xmin, ymin, zmin),
        (xmax, ymax, zmax),
        size,
        volume.Mass(),
        area.Mass(),
        faces.Extent(),
        edges.Extent(),
    )


def project(shape: TopoDS_Shape) -> list[View]:
    # Third-angle views: (toward observer, horizontal axis). Vertical = observer cross X.
    axes = (
        ("TOP", (0, 0, 1), (1, 0, 0)),
        ("FRONT", (0, -1, 0), (1, 0, 0)),
        ("RIGHT", (1, 0, 0), (0, 1, 0)),
    )
    views = []
    for name, normal, horizontal in axes:
        algo = HLRBRep_Algo()
        algo.Add(shape)
        algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*normal), gp_Dir(*horizontal))))
        algo.Update()
        algo.Hide()
        lines = HLRBRep_HLRToShape(algo)
        paths: list[Path2D] = []
        point_count = 0
        for group in (lines.VCompound(), lines.OutLineVCompound(), lines.Rg1LineVCompound()):
            if group.IsNull():
                continue
            BRepLib.BuildCurves3d_s(group)
            edges = TopExp_Explorer(group, TopAbs_EDGE)
            while edges.More():
                edge = TopoDS.Edge_s(edges.Current())
                edges.Next()
                if BRep_Tool.Degenerated_s(edge):
                    continue
                samples = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(edge), DEFLECTION_MM)
                if not samples.IsDone():
                    raise ReviewError(3, f"Could not sample a visible edge in the {name} view.")
                n = samples.NbPoints()
                point_count += n
                if point_count > MAX_POINTS_PER_VIEW:
                    raise ReviewError(3, f"{name} exceeds the projection point limit.")
                path = []
                for i in range(1, n + 1):
                    p = samples.Value(i)
                    if not math.isfinite(p.X()) or not math.isfinite(p.Y()):
                        raise ReviewError(3, f"Non-finite geometry in the {name} view.")
                    path.append((p.X(), p.Y()))
                if len(path) > 1:
                    paths.append(path)
        if not paths:
            raise ReviewError(3, f"No visible edges in the {name} view.")
        views.append(View(name, paths))
    return views
