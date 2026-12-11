"""Read a depth grid and export or preview a triangulated surface."""
import argparse
import json
import math
from pathlib import Path
import struct
from typing import NamedTuple


class DepthMap(NamedTuple):
    height: int
    width: int
    samples: tuple


class Mesh(NamedTuple):
    vertices: list
    faces: list


def read_depth(path, header="auto"):
    """Read little-endian dimensions (int32 or float64) and float64 samples."""
    raw = Path(path).read_bytes()
    layouts = {"i32": "<ii", "f64": "<dd"}
    for kind in layouts if header == "auto" else (header,):
        layout = layouts[kind]
        offset = struct.calcsize(layout)
        if len(raw) < offset:
            continue
        dimensions = struct.unpack_from(layout, raw)
        if not all(math.isfinite(n) and n >= 2 and n.is_integer()
                   if isinstance(n, float) else n >= 2 for n in dimensions):
            continue
        height, width = map(int, dimensions)
        if len(raw) != offset + 8 * height * width:
            continue
        samples = struct.unpack_from(f"<{height * width}d", raw, offset)
        if not all(map(math.isfinite, samples)):
            raise ValueError("Non-finite depth sample")
        return DepthMap(height, width, samples)
    raise ValueError("Invalid dimensions, header or file size")


def generate_sample(path):
    """Build a reproducible relief with a notch and a through hole."""
    height, width = 89, 113
    samples = []
    for row in range(height):
        y = 2 * row / (height - 1) - 1
        for col in range(width):
            x = 2 * col / (width - 1) - 1
            r = (x / .93) ** 2 + (y / .86) ** 2
            hole = ((x + .40) / .12) ** 2 + ((y - .26) / .15) ** 2 < 1
            notch = ((x - .63) / .16) ** 2 + ((y + .64) / .16) ** 2 < 1
            if r >= 1 or hole or notch:
                samples.append(0.0)
                continue
            peak = 1.7 * math.exp(-((x - .25) ** 2 * 7 + (y + .16) ** 2 * 5))
            ridge = .48 * math.exp(-((y - .4 * x - .24) ** 2 * 27))
            ripples = .10 * math.sin(15 * x + 7 * y + 3 * x * y)
            samples.append(10 + 13 * math.sqrt(1 - r) * (peak + ridge + ripples + .3))
    Path(path).write_bytes(struct.pack(f"<ii{height * width}d", height, width, *samples))


def triangulate(depth):
    """Create CCW triangles with upward normals, omitting zero-depth samples."""
    vertices = []
    index = {}
    low = min((z for z in depth.samples if z != 0), default=0.0)
    for row in range(depth.height):
        for col in range(depth.width):
            z = depth.samples[row * depth.width + col]
            if z != 0:
                index[row, col] = len(vertices)
                vertices.append((col, depth.height - 1 - row, z - low))

    faces = []
    for row in range(depth.height - 1):
        for col in range(depth.width - 1):
            corners = [index.get(rc) for rc in
                       [(row + 1, col), (row + 1, col + 1), (row, col + 1), (row, col)]]
            present = [v for v in corners if v is not None]
            if len(present) == 3:
                faces.append(tuple(present))
            if len(present) == 4:
                a, b, c, d = corners
                if abs(vertices[a][2] - vertices[c][2]) <= abs(vertices[b][2] - vertices[d][2]):
                    faces.extend([(a, b, c), (a, c, d)])
                else:
                    faces.extend([(a, b, d), (b, c, d)])
    if not faces:
        raise ValueError("Depth map contains no triangular surface")
    return Mesh(vertices, faces)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def normalize(v):
    length = math.hypot(*v)
    return tuple(x / length for x in v) if length else (0.0, 0.0, 0.0)


def face_normal(a, b, c):
    return cross(subtract(b, a), subtract(c, a))


def vector_text(v):
    return " ".join(f"{x:.12g}" for x in v)


def export_mesh(mesh, path, format_name):
    """Export a mesh as ASCII STL, PLY or OBJ."""
    with Path(path).open("w", encoding="ascii", newline="\n") as out:
        if format_name == "stl":
            out.write("solid depth_surface\n")
            for face in mesh.faces:
                triangle = [mesh.vertices[i] for i in face]
                normal = normalize(face_normal(*triangle))
                out.write(f"  facet normal {vector_text(normal)}\n    outer loop\n")
                for vertex in triangle:
                    out.write(f"      vertex {vector_text(vertex)}\n")
                out.write("    endloop\n  endfacet\n")
            out.write("endsolid depth_surface\n")
        elif format_name == "ply":
            out.write("ply\nformat ascii 1.0\n")
            out.write(f"element vertex {len(mesh.vertices)}\n")
            out.write("property float x\nproperty float y\nproperty float z\n")
            out.write(f"element face {len(mesh.faces)}\n")
            out.write("property list uchar int vertex_indices\nend_header\n")
            for vertex in mesh.vertices:
                out.write(vector_text(vertex) + "\n")
            for a, b, c in mesh.faces:
                out.write(f"3 {a} {b} {c}\n")
        elif format_name == "obj":
            out.write("# Depth surface\n")
            for vertex in mesh.vertices:
                out.write("v " + vector_text(vertex) + "\n")
            for a, b, c in mesh.faces:
                out.write(f"f {a + 1} {b + 1} {c + 1}\n")
        else:
            raise ValueError(f"Unknown mesh format: {format_name}")


def read_ascii_stl(path):
    """Read the vertices of each facet, deduplicating equal coordinates."""
    vertices, faces, index, face = [], [], {}, []
    for line in Path(path).read_text(encoding="ascii").splitlines():
        terms = line.split()
        if not terms:
            continue
        if terms[0] == "vertex":
            vertex = tuple(map(float, terms[1:]))
            if vertex not in index:
                index[vertex] = len(vertices)
                vertices.append(vertex)
            face.append(index[vertex])
        elif terms[0] == "endfacet":
            if len(face) != 3:
                raise ValueError("Malformed ASCII STL facet")
            faces.append(tuple(face))
            face.clear()
    if not faces or face:
        raise ValueError("Incomplete ASCII STL")
    return Mesh(vertices, faces)


def vertex_normals(mesh):
    """Average adjacent face normals with weights proportional to face area."""
    sums = [[0.0, 0.0, 0.0] for _ in mesh.vertices]
    for face in mesh.faces:
        normal = face_normal(*(mesh.vertices[i] for i in face))
        for index in face:
            for axis, value in enumerate(normal):
                sums[index][axis] += value
    return list(map(normalize, sums))


def viewer_data(mesh):
    return dict(v=mesh.vertices, f=mesh.faces, n=vertex_normals(mesh))


def write_viewer(path, depth, mesh, exported):
    payload = dict(width=depth.width, height=depth.height, depth=depth.samples,
                   meshes=[viewer_data(mesh), viewer_data(exported)])
    template = Path(__file__).with_name("viewer_template.html").read_text(encoding="utf-8")
    Path(path).write_text(template.replace("/*DATA*/", json.dumps(payload, separators=(",", ":"))),
                          encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Binary depth .dat")
    parser.add_argument("--output", type=Path, default=Path("surface.stl"))
    parser.add_argument("--preview", type=Path, default=Path("preview.html"))
    parser.add_argument("--header", choices=["auto", "i32", "f64"], default="auto")
    parser.add_argument("--generate-sample", action="store_true")
    args = parser.parse_args()
    if args.generate_sample:
        if args.input.exists():
            parser.error("Choose a new file for the generated sample")
        generate_sample(args.input)
    depth = read_depth(args.input, args.header)
    mesh = triangulate(depth)
    export_mesh(mesh, args.output, "stl")
    exported = read_ascii_stl(args.output)
    write_viewer(args.preview, depth, mesh, exported)
    print(f"{depth.height} rows x {depth.width} columns; "
          f"{len(mesh.vertices)} vertices, {len(mesh.faces)} triangles; "
          f"STL: {len(exported.faces)} faces")


if __name__ == "__main__":
    main()
