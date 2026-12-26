"""Check neutral V4 internal intersections from stored FreeCAD shapes, in mm."""
import argparse
import csv
import io
import itertools
from pathlib import Path
from zipfile import ZipFile

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.GProp import GProp_GProps
from OCP.StlAPI import StlAPI_Writer
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Shape

MODEL = (Path(__file__).resolve().parents[2] / "engineering/neck-interface-v4"
         / "Maltese-Neck-Interface-V4.FCStd")


def shapes():
    # Only for this assembly. Its 15 stored Part::Feature shapes use common
    # world coordinates. No link hierarchy or additional transforms are applied.
    with ZipFile(MODEL) as z:
        for name in z.namelist():
            if name.endswith(".Shape.brp"):
                shape = TopoDS_Shape()
                BRepTools.Read_s(shape, io.BytesIO(z.read(name)), BRep_Builder())
                if shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
                    raise ValueError(name)
                yield name.removesuffix(".Shape.brp"), shape


def common_volume(a, b):
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone() or op.Shape().IsNull():
        raise ValueError("Unresolved Boolean intersection")
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), props, True)
    return props.Mass()


def solids(shape):
    it = TopExp_Explorer(shape, TopAbs_SOLID)
    while it.More():
        yield it.Current()
        it.Next()


def crosscheck_step(parts, rows):
    reader = STEPControl_Reader()
    reader.ReadFile(str(MODEL.with_suffix(".step")))
    if not reader.TransferRoots():
        raise ValueError("Cannot read STEP")
    items = list(solids(reader.OneShape()))
    counts = {name: len(list(solids(part))) for name, part in parts.items()}
    print("Solids per feature", counts)
    if len(items) != sum(counts.values()):
        raise ValueError("STEP solid count mismatch")
    hits = []
    for i, j in itertools.combinations(range(len(items)), 2):
        volume = common_volume(items[i], items[j])
        if abs(volume) > 1e-5:
            hits.append(volume)
            print("STEP solids (1-based)", i+1, j+1, round(volume, 6))
    if abs(sum(hits) - sum(float(row[2]) for row in rows)) > 1e-4:
        raise ValueError("STEP overlap total differs from FCStd")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--meshes", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    parts = dict(shapes())
    if len(parts) != 15:
        raise ValueError("Expected V4 with 15 parts")
    rows = []
    for a, b in itertools.combinations(parts, 2):
        overlap = common_volume(parts[a], parts[b])
        if abs(overlap) > 1e-5:
            print(a, b, round(overlap, 6))
        rows.append((a, b, f"{overlap:.6f}"))
    crosscheck_step(parts, rows)
    with (args.out / "v4-neutral.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("part_a", "part_b", "common_volume_mm3"))
        writer.writerows(rows)
    if args.meshes:
        w = StlAPI_Writer()
        w.ASCIIMode = False
        for name, part in parts.items():
            mesh = BRepMesh_IncrementalMesh(part, 0.08, False, 0.18, False)
            dest = args.out / f"v4-{name}.stl"
            if not mesh.IsDone() or not w.Write(part, str(dest)):
                raise ValueError(name)


if __name__ == "__main__":
    main()
