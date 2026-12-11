"""Rasterize a depth surface with one of three reflection models."""
import argparse
import base64
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab3"))
from depth import (cross, export_mesh, normalize, read_depth, subtract,
                   triangulate, vertex_normals)

MODELS = ("lambert", "phong", "torrance_sparrow")
FORMATS = ("stl", "ply", "obj")


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def vector(value, name):
    if (not isinstance(value, list) or len(value) != 3
            or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in value)
            or not any(value)):
        raise ValueError(f"{name} must be a nonzero vector with three finite components")
    return normalize(value)


def bounded(value, name, minimum, maximum):
    if not isinstance(value, (int, float)) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be in [{minimum}, {maximum}]")
    return value


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    config["input"].setdefault("header", "auto")
    config["output"]["format"] = config["output"]["format"].lower()
    if config["output"]["format"] not in FORMATS:
        raise ValueError("output.format must be stl, ply or obj")
    if Path(config["output"]["file_name"]).suffix.lower() != "." + config["output"]["format"]:
        raise ValueError("output.file_name extension must match output.format")
    model = config["reflection_model"]
    if model["name"] not in MODELS:
        raise ValueError(f"Unknown reflection_model.name: {model['name']}")
    bounded(model["ambient"], "ambient", 0, 1)
    bounded(model["kd"], "kd", 0, 1)
    bounded(model["ks"], "ks", 0, 1)
    bounded(model["exponent"], "exponent", 1, 512)
    bounded(model["roughness"], "roughness", .02, 1)
    bounded(model["f0"], "f0", 0, 1)
    bounded(config["light"]["intensity"], "light.intensity", 0, 10)
    for name in ("width", "height"):
        size = config["canvas"][name]
        if type(size) is not int or not 64 <= size <= 1800:
            raise ValueError(f"canvas.{name} must be an integer in [64, 1800]")
    vector(config["light"]["direction"], "light.direction")
    vector(config["camera"]["direction"], "camera.direction")
    return config


def shade(normal, light, view, model, intensity):
    """Return reflected intensity using unit vectors and directional light."""
    nl, nv = max(0, dot(normal, light)), max(0, dot(normal, view))
    diffuse = model["kd"] * nl
    specular = 0.0
    if nl > 0 and nv > 0:
        if model["name"] == "phong":
            reflected = tuple(2 * nl * n - l for n, l in zip(normal, light))
            specular = model["ks"] * max(0, dot(reflected, view)) ** model["exponent"]
        elif model["name"] == "torrance_sparrow":
            half = normalize(tuple(l + v for l, v in zip(light, view)))
            nh, vh = max(0, dot(normal, half)), max(0, dot(view, half))
            if nh > 1e-8 and vh > 1e-8:
                m2 = model["roughness"] ** 2
                nh2 = nh * nh
                distribution = math.exp(-(1 - nh2) / (nh2 * m2)) / (math.pi * m2 * nh2 ** 2)
                fresnel = model["f0"] + (1 - model["f0"]) * (1 - min(1, vh)) ** 5
                masking = min(1, 2 * nh * nv / vh, 2 * nh * nl / vh)
                specular = model["ks"] * distribution * fresnel * masking / (4 * nv)
    return model["ambient"] + intensity * (diffuse + specular), specular * intensity


def project(vertices, view, width, height):
    """Fit an orthographic camera using an up vector and a 9% image margin."""
    up = (0, 0, 1) if abs(view[2]) < .99 else (0, 1, 0)
    right = normalize(cross(up, view))
    camera_up = cross(view, right)
    projected = [(dot(p, right), dot(p, camera_up), dot(p, view)) for p in vertices]
    xs, ys, _ = zip(*projected)
    left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
    scale = .82 * min(width / max(1e-9, right - left), height / max(1e-9, top - bottom))
    cx, cy = (right + left) * .5, (top + bottom) * .5
    return [((x - cx) * scale + width * .5, (cy - y) * scale + height * .5, z)
            for x, y, z in projected]


def edge(a, b, x, y):
    return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])


def rasterize(mesh, config):
    """Rasterize with barycentric coordinates, interpolated normals and a Z-buffer."""
    width, height = (config["canvas"][key] for key in ("width", "height"))
    view = vector(config["camera"]["direction"], "camera.direction")
    light = vector(config["light"]["direction"], "light.direction")
    intensity = config["light"]["intensity"]
    model = config["reflection_model"]
    points = project(mesh.vertices, view, width, height)
    normals = vertex_normals(mesh)
    pixels = bytearray((20, 32, 41, 255)) * (width * height)
    zbuffer = [-math.inf] * (width * height)
    for i, j, k in mesh.faces:
        a, b, c = points[i], points[j], points[k]
        area = edge(a, b, c[0], c[1])
        if abs(area) < 1e-10:
            continue
        x_min = max(0, math.floor(min(a[0], b[0], c[0])))
        x_max = min(width - 1, math.ceil(max(a[0], b[0], c[0])))
        y_min = max(0, math.floor(min(a[1], b[1], c[1])))
        y_max = min(height - 1, math.ceil(max(a[1], b[1], c[1])))
        na, nb, nc = normals[i], normals[j], normals[k]
        for y in range(y_min, y_max + 1):
            for x in range(x_min, x_max + 1):
                u = edge(b, c, x + .5, y + .5) / area
                v = edge(c, a, x + .5, y + .5) / area
                w = 1 - u - v
                if min(u, v, w) < -1e-9:
                    continue
                z = u * a[2] + v * b[2] + w * c[2]
                pixel = y * width + x
                if z <= zbuffer[pixel]:
                    continue
                zbuffer[pixel] = z
                n = normalize(tuple(u * p + v * q + w * r for p, q, r in zip(na, nb, nc)))
                reflected, specular = shade(n, light, view, model, intensity)
                rgb = (min(1.0, max(0.0, reflected * channel + .68 * specular))
                       for channel in (.24, .65, .71))
                pixels[pixel * 4:pixel * 4 + 3] = bytes(round(255 * t ** (1 / 2.2)) for t in rgb)
    return pixels


def write_canvas(path, config, images, counts):
    """Embed raw RGBA buffers and put pixels directly into HTML Canvas."""
    payload = dict(canvas=config["canvas"], model=config["reflection_model"],
                   light=config["light"], camera=config["camera"], counts=counts,
                   images={name: base64.b64encode(buffer).decode("ascii")
                           for name, buffer in images.items()})
    template = Path(__file__).with_name("canvas_template.html").read_text(encoding="utf-8")
    Path(path).write_text(template.replace("/*DATA*/", json.dumps(payload, separators=(",", ":"))),
                          encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--compare", action="store_true", help="Include all three models in Canvas")
    args = parser.parse_args()
    base = args.config.resolve().parent
    config = load_config(args.config)
    depth = read_depth(base / config["input"]["file_name"], config["input"]["header"])
    mesh = triangulate(depth)
    output = config["output"]
    sources = {args.config.resolve(), (base / config["input"]["file_name"]).resolve()}
    targets = {(base / output[key]).resolve() for key in ("file_name", "canvas_name")}
    if len(targets) != 2 or sources & targets:
        parser.error("Choose distinct output paths that do not overwrite the inputs")
    export_mesh(mesh, base / output["file_name"], output["format"])
    names = MODELS if args.compare else (config["reflection_model"]["name"],)
    images = {}
    for name in names:
        model_config = dict(config, reflection_model=dict(config["reflection_model"], name=name))
        images[name] = rasterize(mesh, model_config)
    counts = dict(rows=depth.height, columns=depth.width,
                  vertices=len(mesh.vertices), triangles=len(mesh.faces))
    write_canvas(base / output["canvas_name"], config, images, counts)
    print(f"{counts}; {output['format'].upper()}; Canvas: {', '.join(names)}")


if __name__ == "__main__":
    main()
