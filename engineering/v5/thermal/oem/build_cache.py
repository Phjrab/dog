"""Extract the owner's P3766 STEP to a local-only, mm/Z-up visualization cache."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Iterator
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
from OCP.XCAFPrs import XCAFPrs
from OCP.collections import (
    Sequence_TDF_Label,
    IndexedDataMap_TopoDS_Shape_XCAFPrs_Style_TopTools_ShapeMapHasher as StyleMap,
)

ROOT = Path(__file__).resolve().parent
DIGEST = '02dafef626d5ac6ee029d1ead431d6096c27c7c51fef6b49d5189e1765fb9d2f'
FALLBACK = (172, 174, 177, 255)
DEFLECTION, ANGLE = .045, .30


def walk(part, kind):
    it = TopExp_Explorer(part, kind)
    while it.More():
        yield it.Current()
        it.Next()


def bounds(part):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(part, box, False, False)
    return [round(x, 4) for x in box.CornerMin().Coord() + box.CornerMax().Coord()]


def load(step):
    if hashlib.sha256(step.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected STEP revision. Recheck part numbering and datums first.')
    doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    reader = STEPCAFControl_Reader()
    reader.SetColorMode(True)
    reader.SetNameMode(True)
    if reader.ReadFile(str(step)) != IFSelect_RetDone or not reader.Transfer(doc):
        raise ValueError('STEP transfer failed')
    labels = Sequence_TDF_Label()
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    tool.GetFreeShapes(labels)
    if labels.Length() != 1:
        raise ValueError(f'Expected one assembly, found {labels.Length()}')
    label = labels.Value(1)
    styles = StyleMap()
    XCAFPrs.CollectStyleSettings_s(label, TopLoc_Location(), styles)
    shape = XCAFDoc_ShapeTool.GetShape_s(label)
    solids = list(walk(shape, TopAbs_SOLID))
    print(len(solids), 'solids,', styles.Extent(), 'style records', flush=True)
    if len(solids) != 1393:
        raise ValueError('Unexpected assembly')
    return doc, shape, solids, styles


def style_rgba(part, styles):
    i = styles.FindIndex(part)
    if i:
        style = styles.FindFromIndex(i)
        if style.IsSetColorSurf():
            rgb = style.GetColorSurf().Values(Quantity_TOC_sRGB)
            return tuple(round(v * 255) for v in (*rgb, style.GetColorSurfRGBA().Alpha()))
    return None


def measure(solids):
    names = {269:'cooler', 273:'fan_support', 274:'rotor', 275:'pcb', 1267:'bottom_guard'}
    data = {k:dict(solid=i, xyz_min_max=bounds(solids[i-1])) for i,k in names.items()}
    intake, exhaust = [], []
    for raw in walk(solids[268], TopAbs_FACE):
        face = TopoDS.Face(raw)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().X()) > .999:
            outside = BRepTools.OuterWire_s(face)
            holes = []
            for obj in walk(face, TopAbs_WIRE):
                wire = TopoDS.Wire(obj)
                if wire.IsSame(outside):
                    continue
                props = GProp_GProps()
                BRepGProp.SurfaceProperties_s(BRepBuilderAPI_MakeFace(wire, True).Face(), props)
                holes.append((bounds(wire), props.Mass()))
            if len(holes) == 8:
                holes.sort()
                first, last = holes[0][0], holes[-1][0]
                exhaust.append(dict(x=first[0], y_min_max=[first[1],last[4]],
                                    z_min_max=[first[2],first[5]], count=len(holes),
                                    pitch_y=round(holes[1][0][1]-first[1],4),
                                    slot_width=round(first[4]-first[1],4),
                                    area_mm2=round(sum(h[1] for h in holes),4)))
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        c = surface.Cylinder()
        if abs(c.Axis().Direction().Z()) > .999 and c.Radius() > 10:
            intake.append([round(n, 4) for n in
                           (c.Location().X(), c.Location().Y(), bounds(raw)[5], 2*c.Radius())])
    if not intake or any(d != [44.,42.01,29.866,37.] for d in intake):
        raise ValueError(f'Unexpected cooler opening {intake}')
    data['intake_xyz_diameter'] = intake[0]
    if len(exhaust) != 2:
        raise ValueError('Exhaust outline mismatch')
    data['side_windows'] = sorted(exhaust, key=lambda item:item['x'])
    data['pcb_top_z'] = data['pcb']['xyz_min_max'][5]
    return data


def colored_parts(shape, styles, inherited=None, source=None, stop=TopAbs_SOLID):
    """Traverse the assembly or a solid, carrying parent surface colours to children."""
    kind = shape.ShapeType()
    color = style_rgba(shape, styles)
    if color:
        inherited, source = color, kind.name.split('_')[-1].lower()
    if kind == stop:
        yield shape, inherited, source
        return
    if kind == TopAbs_FACE:
        return
    it = TopoDS_Iterator(shape)
    while it.More():
        yield from colored_parts(it.Value(), styles, inherited, source, stop)
        it.Next()


def mesh(shape, solids, styles):
    builder = BRepMesh_IncrementalMesh(shape, DEFLECTION, False, ANGLE, True)
    if not builder.IsDone():
        raise ValueError('Meshing failed')
    vertices, faces, rgba, offsets = [], [], [], [0]
    counts = Counter()
    for idx, (part, solid_color, inherited_source) in enumerate(colored_parts(shape, styles), 1):
        if not solids[idx-1].IsSame(part):
            raise ValueError(f'Unexpected solid order at {idx}')
        for raw, color, source in colored_parts(part, styles, solid_color, inherited_source, TopAbs_FACE):
            f = TopoDS.Face(raw)
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(f, loc)
            if not tri or not tri.NbTriangles():
                raise ValueError(f'Unmeshed face on solid {idx}')
            counts[source or 'fallback'] += 1
            color = color or FALLBACK
            reverse = f.Orientation() == TopAbs_REVERSED
            transform = loc.Transformation()
            if transform.IsNegative():
                reverse = not reverse
            base = len(vertices) - 1
            for j in range(1, tri.NbNodes()+1):
                vertices.append(tri.Node(j).Transformed(transform).Coord())
            for j in range(1, tri.NbTriangles()+1):
                a,b,c = tri.Triangle(j).Get()
                if reverse:
                    b,c = c,b
                faces.append((a+base,b+base,c+base))
                rgba.append(color)
        offsets.append(len(faces))
        if idx in (275,1267,1393):
            print(idx, 'solids,', len(faces), 'triangles', flush=True)
    offsets = np.asarray(offsets, dtype='<i8')
    return dict(vertices=np.asarray(vertices, dtype='<f4'), faces=np.asarray(faces, dtype='<i4'),
                rgba=np.asarray(rgba, dtype='u1'), solid_offsets=offsets,
                solid=np.repeat(np.arange(1,len(solids)+1,dtype='<u2'), np.diff(offsets))), dict(counts)


def verify(data):
    v, f, rgba = data['vertices'], data['faces'], data['rgba']
    offsets = data['solid_offsets']
    if (not np.isfinite(v).all() or v.shape[1] != 3 or f.shape[1] != 3
        or f.min() < 0 or f.max() >= len(v) or len(offsets) != 1394
        or offsets[0] != 0 or offsets[-1] != len(f) or np.any(np.diff(offsets) <= 0)
        or rgba.shape != (len(f), 4)
        or not np.array_equal(np.repeat(np.arange(1,1394), np.diff(offsets)), data['solid'])):
        raise ValueError('Invalid mesh or missing solid')
    limits = np.r_[v.min(0),v.max(0)]
    # Solid union. The full STEP also includes non-solid entities at Y = -18.8769.
    target = [-5.5,-18.75,-4.9,97.5,72,29.866]
    if not np.allclose(limits,target,rtol=0,atol=DEFLECTION):
        raise ValueError(f'Wrong frame {limits}')
    if len(np.unique(rgba.view('<u4'))) < 2:
        raise ValueError('No STEP colours were transferred')
    # Keep OCCT pole triangles for stable face ordinals. Report zero-area cells separately.
    flat = 0
    for i, (start, end) in enumerate(zip(offsets[:-1], offsets[1:]), 1):
        a, b, c = v[f[start:end]].astype(np.float64).transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        flat += int(np.count_nonzero(~np.any(cross, axis=1)))
        if np.einsum('ij,ij->', a, cross) <= 0:
            raise ValueError(f'Check triangle winding for solid {i}')
    return dict(solids=len(offsets)-1, vertices=len(v), triangles=len(f),
                zero_area_triangles=flat, all_positive_signed_volumes=True,
                colors=len(np.unique(rgba.view('<u4'))),
                xyz_min_max=[round(float(x),4) for x in limits])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('step', type=Path)
    p.add_argument('output', type=Path, help='Temporary NPZ outside the repository')
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    dest = args.output.resolve()
    if dest.suffix != '.npz' or dest.is_relative_to(ROOT.parents[3]):
        p.error('Use a local .npz outside this repository')
    os.umask(0o077)
    doc, shape, solids, styles = load(args.step)
    report = dict(sha256=DIGEST, units='mm', coordinates='OEM XYZ', deflection_mm=DEFLECTION,
                  angle_rad=ANGLE, step_xyz_min_max=bounds(shape), measurements=measure(solids))
    data, report['face_color_source'] = mesh(shape, solids, styles)
    report['omitted_non_solid_faces'] = (sum(1 for _ in walk(shape, TopAbs_FACE))
                                        - sum(report['face_color_source'].values()))
    report['mesh'] = verify(data)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        np.savez_compressed(tmp, **data)
    with np.load(tmp.name, allow_pickle=False) as written:
        if verify(written) != report['mesh']:
            raise ValueError('Mesh cache read-back failed')
    os.replace(tmp.name, dest)
    summary = json.dumps(report, indent=2)+'\n'
    if args.report:
        args.report.write_text(summary, encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    main()
