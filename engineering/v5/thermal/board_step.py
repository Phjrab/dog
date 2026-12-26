"""Build a local-only E1-BP STEP with the native P3766 assembly and three solid ducts.
Usage from engineering/v5: python -B thermal/board_step.py input.stp output.step
"""
import argparse
import sys
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
V5 = HERE.parent
sys.path.insert(0, str(V5 / 'design'))

import numpy as np
import trimesh
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace,
                               BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.gp import gp_Pnt, gp_Vec, gp_Trsf
from OCP.TopLoc import TopLoc_Location
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer, STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.StepBasic import StepBasic_Product
from OCP.TCollection import TCollection_HAsciiString

from eco import merged
from export import build, volume
from vendor import shapes, bounds
from oem.build_cache import DIGEST


def duct(path):
    mesh = trimesh.load_mesh(path)
    assert mesh.is_volume and mesh.body_count == 1
    sew = BRepBuilderAPI_Sewing(1e-6)
    for tri in mesh.triangles:
        polygon = BRepBuilderAPI_MakePolygon(*(gp_Pnt(*v) for v in tri), True)
        sew.Add(BRepBuilderAPI_MakeFace(polygon.Wire()).Face())
    sew.Perform()
    shells = list(shapes(sew.SewedShape(), TopAbs_SHELL))
    assert len(shells) == 1 and sew.NbFreeEdges() == 0, path
    solid = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells[0])).Solid()
    assert BRepCheck_Analyzer(solid).IsValid() and abs(volume(solid) - mesh.volume) < .005
    print(path.name, len(mesh.faces), 'faces', round(volume(solid), 4), 'mm3', flush=True)
    return solid


def read(path):
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    assert reader.TransferRoots() > 0
    return reader


def add_board(source, target, revision=False):
    if target.resolve().is_relative_to(V5.parents[1]) or target.exists():
        raise ValueError('Use a new file outside the repository for the native assembly')
    if hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Review the mechanical datums for this revision before conversion')
    if revision:
        sys.path.insert(0, str(V5))
        from revision import assembly
        parts, builder = assembly.merged(), assembly.build
    else:
        parts, builder = merged('BP'), build
    board_box = parts.pop('Orin_Nano_P3766').m.bounding_box()
    components = {name: builder(obj) for name, obj in parts.items()}
    for name in ('intake', 'left', 'right'):
        components['duct_' + name] = duct(HERE / 'assembled' / f'print-{name}.stl')
    writer = STEPControl_Writer()
    for part in components.values():
        assert writer.Transfer(part, STEPControl_AsIs) == IFSelect_RetDone
    model = writer.Model()
    products = [item for i in range(1, model.NbEntities()+1)
                if isinstance((item := model.Entity(i)), StepBasic_Product)]
    assert len(products) == len(components)
    for product, name in zip(products, components):
        tag = TCollection_HAsciiString(name)
        product.SetId(tag)
        product.SetName(tag)
    shape = read(source).OneShape()
    assert len(list(shapes(shape, TopAbs_SOLID))) == 1393
    translation = gp_Trsf()
    translation.SetTranslation(gp_Vec(-46, -9, 58.4))
    board = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(board)
    builder.Add(board, shape.Moved(TopLoc_Location(translation)))
    assert np.allclose(bounds(board), board_box, atol=.001, rtol=0), bounds(board)
    assert writer.Transfer(board, STEPControl_AsIs) == IFSelect_RetDone
    assert writer.Write(str(target)) == IFSelect_RetDone
    print('Checking exported STEP', flush=True)
    reader = read(target)
    assert reader.NbShapes() == len(components) + 1, reader.NbShapes()
    for i, (name, part) in enumerate(components.items(), 1):
        check = reader.Shape(i)
        assert len(list(shapes(check, TopAbs_SOLID))) == 1, name
        assert BRepCheck_Analyzer(check).IsValid(), name
        assert abs(volume(part)-volume(check)) < .005, name
    kit = reader.Shape(reader.NbShapes())
    count = len(list(shapes(kit, TopAbs_SOLID)))
    print('P3766', count, 'solids', bounds(kit), 'mm', flush=True)
    assert count == 1393 and np.allclose(bounds(kit), board_box, atol=.001, rtol=0)
    print('Verified', len(components) + count, 'solids. No external CAD references required.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--revision', action='store_true', help='Build E1-BP-R2 instead of the reference')
    args = parser.parse_args()
    add_board(args.source, args.target, args.revision)
