"""Generate the public test part from dimensions alone; all lengths are millimetres."""

import argparse
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer


def make_bracket(path: Path) -> None:
    # One L-section: 8 mm base and 8 mm upright. Extend cutters past the stock.
    part = BRepPrimAPI_MakeBox(80, 50, 36).Shape()
    relief = BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, 8), gp_Pnt(81, 42, 37)).Shape()
    part = BRepAlgoAPI_Cut(part, relief).Shape()
    for centre, direction, radius, depth in (
        ((16, 16, -1), (0, 0, 1), 5, 10),
        ((64, 16, -1), (0, 0, 1), 5, 10),
        ((40, 41, 23), (0, 1, 0), 7, 10),
    ):
        axis = gp_Ax2(gp_Pnt(*centre), gp_Dir(*direction))
        part = BRepAlgoAPI_Cut(part, BRepPrimAPI_MakeCylinder(axis, radius, depth).Shape()).Shape()
    writer = STEPControl_Writer()
    if writer.Transfer(part, STEPControl_AsIs) != IFSelect_RetDone:
        raise RuntimeError("Cannot transfer the synthetic bracket.")
    if writer.Write(str(path)) != IFSelect_RetDone:
        raise RuntimeError(f"Cannot write {path}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    make_bracket(parser.parse_args().output)
