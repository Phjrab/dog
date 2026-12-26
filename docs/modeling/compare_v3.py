"""Slice a fixed V3 Blender body and two OpenSCAD shell meshes.
Python 3.11 + bpy 4.3.0 + numpy 1.26.4 + shapely 2.2.0. See README.ko.md.
Run export_scad.mjs first. For design screening only.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import csv
import hashlib
import json

import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "artifacts/v3/Felt-Maltese-V3-CAD-and-Checks.zip"
BLEND = "felt-maltese-v3/appearance/felt-maltese-v3-tail-appearance.blend"
SCAD = "felt-maltese-v3/engineering/maltese-v3-packaging.scad"
SHA = {BLEND: "b4d8f2b550cfd53be251a5c93ee9377ad33e8b274f8a8c6fa5b758b065641cd3",
       SCAD: "f53819e9c552eb4fb19deb8c8ac6420bae42270a256e60bab2e62b3186725e8a"}
HEIGHTS = (16, 25, 38, 43, 56.5, 60, 75, 90, 99, 105, 115, 124, 140, 152)


def load_inputs():
    import bpy
    with ZipFile(SOURCE) as archive:
        data = {name: archive.read(name) for name in SHA}
    for name, expected in SHA.items():
        if hashlib.sha256(data[name]).hexdigest() != expected:
            raise ValueError(f"Source changed. Review the V3-specific assumptions for {name}")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "reference.blend"
        path.write_bytes(data[BLEND])
        bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False, load_ui=False)
        scene = bpy.context.scene
        scene.frame_set(1)
        obj = scene.objects["Continuous seated torso and legs"]
        if obj.modifiers:
            raise ValueError("Need an evaluated mesh")
        mesh = obj.data
        mesh.calc_loop_triangles()
        verts = np.array([tuple(obj.matrix_world @ v.co) for v in mesh.vertices]) * 1000
        faces = np.array([tuple(t.vertices) for t in mesh.loop_triangles])
        for name in ("yaw Z at 0,-62,189 mm", "Concentric miniature camera aperture"):
            print(name, (np.array(scene.objects[name].matrix_world.translation) * 1000).round(3))
        print("Body XYZ min/max (mm)", verts.min(axis=0).round(3), verts.max(axis=0).round(3))
    return verts[faces]


def body_slice(triangles, z):
    """Triangle-plane intersections, shared endpoints evaluated in the same order."""
    below = triangles[:, :, 2] < z
    tri = triangles[below.any(axis=1) & ~below.all(axis=1)]
    rows = np.arange(len(tri))
    ix = tri[:, :, 2].argsort(axis=1)
    low, mid, high = (tri[rows, col] for col in ix.T)

    def intersect(a, b):
        t = ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]
        return a[:, :2] + t * (b[:, :2] - a[:, :2])

    mask = mid[:, 2:3] < z
    p = intersect(low, high)
    q = intersect(np.where(mask, mid, low), np.where(mask, high, mid))
    edges = sh.multilinestrings(sh.linestrings(np.stack((p, q), axis=1)))
    area = sh.build_area(edges)
    if not area.is_valid or area.is_empty or abs(area.length - edges.length) > 1e-4:
        raise ValueError(f"Open or ambiguous body section at {z}")
    return area


def load_stl(path):
    # OpenSCAD binary STL. Convert to double before interpolating the edges.
    dt = np.dtype([("normal", "<f4", 3), ("p", "<f4", (3, 3)), ("attr", "<u2")])
    count = int(np.fromfile(path, dtype="<u4", count=1, offset=80)[0])
    if not count or path.stat().st_size != 84 + count * 50:
        raise ValueError(f"Expected binary STL: {path}")
    return np.fromfile(path, dtype=dt, offset=84)["p"].astype(float)


def width(shape):
    return shape.bounds[2] - shape.bounds[0]


def outlines(shape):
    paths = []
    for poly in sh.get_parts(shape.simplify(0.16, preserve_topology=True)):
        for ring in (poly.exterior, *poly.interiors):
            paths.append(np.array(ring.coords).round(2).tolist())
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="directory with jetson-skin.stl and pi-skin.stl")
    out = parser.parse_args().out
    triangles = load_inputs()
    shells = {b: load_stl(out / f"{b}-skin.stl") for b in ("jetson", "pi")}
    records = []
    drawings = []
    for z in HEIGHTS:
        body = body_slice(triangles, z)
        for board, mesh in shells.items():
            wall = body_slice(mesh, z)
            outside = wall - body
            values = (z, width(body), width(wall), width(wall) - width(body),
                      wall.area, outside.area, 100 * outside.area / wall.area)
            row = [round(float(v), 3) for v in values]
            records.append([board, *row])
            drawings.append(dict(board=board, z=z, body=outlines(body), wall=outlines(wall),
                                 outside=outlines(outside), values=row))
    with (out / "sections.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["board", "z_mm", "body_span_x_mm", "wall_span_x_mm", "wall_minus_body_span_mm",
                    "wall_area_mm2", "outside_area_mm2", "outside_pct_of_wall"])
        w.writerows(records)
    (out / "sections.json").write_text(json.dumps(drawings, separators=(",", ":")))


if __name__ == "__main__":
    main()
