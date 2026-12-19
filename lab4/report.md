---
number: 4
department: 42
theme: "Формирование изображения трехмерной поверхности"
discipline: "Моделирование трехмерных сцен и виртуальная реальность"
student: "Д.М. Онопричук"
group: 4328
teacher: "В.А. Кузнецов"
teacher_title: "канд. техн. наук"
---

# Цель работы

Получить изображение оболочки по карте глубины с использованием заданных моделей отражения. Настроить входные данные, вывод, свет и наблюдателя через JSON.

# Задание и вариант

Номер по списку группы N = 21. По формуле N % 24 получаем **вариант 21**. Выбран Python. Реализованы модели Ламберта, Фонга и Торренса–Сперроу. Изображение выводится попиксельно в HTML Canvas. Экспорт оболочки доступен в STL, PLY и OBJ. В присланном наборе DepthMaps1-20 есть карты с номерами от 1 до 20. Для обработки выбрана та же карта, что в ЛР № 3, `lab3/DepthMap_6.dat` размером 480 × 640. Модели отражения выбраны по варианту 21.

# Исходный код и контроль версий

Корень локального Git-репозитория — `LabsBlender`. Сначала записан коммит с исходным кодом ЛР № 3, затем отдельный коммит с кодом ЛР № 4. Ссылка на публичный корень репозитория отсутствует, поскольку удалённый репозиторий не настроен.

# Модели отражения света

В каждой точке используются единичная нормаль **N**, вектор **L** к источнику и вектор **V** к наблюдателю. Камера ортографическая. Для всех точек применяется одинаковое направление света. Базовый уровень яркости задаёт коэффициент ka. Диффузная составляющая равна kd · max(0, N·L).

- **Ламберт.** Используется диффузная составляющая. Она меняется с ориентацией поверхности относительно света.
- **Фонг.** К диффузной составляющей прибавляется ks · max(0, R·V)^p, где R = 2(N·L)N − L. Показатель p задаёт ширину блика.
- **Торренс–Сперроу.** Использована микрофасетная реализация с моделью Кука–Торренса. Полувектор H = normalize(L + V). Распределение Бекмана D зависит от шероховатости m и угла между N и H. Множитель G = min(1, 2(N·H)(N·V)/(V·H), 2(N·H)(N·L)/(V·H)) учитывает маскирование и затенение микрофасеток. Коэффициент Френеля вычисляется по аппроксимации Шлика F = F₀ + (1 − F₀)(1 − V·H)^5. В итоговую освещённость входит зеркальная составляющая ks · DFG / (4(N·V)), полученная умножением BRDF на N·L.

При N·L ≤ 0 или N·V ≤ 0 зеркальная составляющая обнуляется. Для сравнения заданы ka = 0,13, kd = 0,67, ks = 0,68, p = 50, m = 0,22 и F₀ = 0,35. Вектор света [−0,46; 0,20; 0,86] имеет интенсивность 1. Вектор на наблюдателя [0,60; −0,83; 1,27]. Оба направления нормируются.

# Конфигурация и функции программы

| Секция JSON | Поля |
|---|---|
| `input` | `file_name` задаёт карту DAT, `header` выбирает `auto`, `i32` или `f64`. |
| `output` | `file_name` задаёт оболочку, `format` принимает `stl`, `ply` или `obj`, `canvas_name` задаёт HTML. |
| `reflection_model` | `name` принимает `lambert`, `phong` или `torrance_sparrow`. Остальные поля задают коэффициенты отражения. |
| `light` | `direction` и `intensity` задают направление и интенсивность параллельного света. |
| `camera` | `direction` задаёт направление на наблюдателя для ортографической проекции. |
| `canvas` | `width` и `height` задают разрешение, в примере 640 × 440 пикселей. |

Относительные пути вычисляются от каталога файла JSON. STL записывает координаты и нормаль каждой грани. PLY записывает вершины и грани с индексами от нуля, OBJ использует строки v и f с индексами от единицы.

| Функция | Назначение |
|---|---|
| `dot` | Скалярное произведение для освещения и проекции. |
| `vector`, `bounded` | Проверяют векторы и численные параметры конфигурации. |
| `load_config` | Читает JSON и проверяет формат файла, модель, параметры камеры, света и Canvas. |
| `shade` | Вычисляет общую и зеркальную освещённость по выбранной модели. |
| `project` | Строит базис ортографической камеры и размещает оболочку в кадре с полями. |
| `edge` | Вычисляет ориентированную площадь для барицентрических координат. |
| `rasterize` | Обходит пиксели треугольников, интерполирует глубину и нормаль, применяет Z-буфер и записывает RGBA. |
| `write_canvas` | Помещает буферы пикселей в HTML. Функция `draw` шаблона переносит их в Canvas через ImageData и putImageData. |
| `main` | Загружает конфигурацию и карту, строит и экспортирует сетку, запускает растеризацию и формирует HTML. |

Чтение карты, триангуляция, экспорт, векторные операции и расчёт вершинных нормалей переиспользованы из ЛР № 3.

# Выполнение работы и результаты

## Построение и проверка оболочки

Из корня проекта запущена команда ниже. Ключ `--compare` добавляет к настроенной модели две остальные для сравнения. Без ключа выводится выбранная через JSON модель.

    python lab4/render_surface.py lab4/config.json --compare

Из карты построено 57 174 вершины и 112 554 треугольные грани. После импорта `surface.obj` в Blender проверены количества вершин и граней, форма завитков и разрывы в областях с нулевой глубиной. Для той же сетки проверен экспорт STL и PLY.

![Импорт OBJ в Blender и статистика сетки](screenshots/step1.png)

## Модель Ламберта

При ka = 0,13 и kd = 0,67 завитки и выступы читаются по изменению диффузной яркости.

![Попиксельный результат модели Ламберта](screenshots/step2.png)

## Модель Фонга

При ks = 0,68 и p = 50 появились узкие зеркальные блики на склонах орнамента.

![Попиксельный результат модели Фонга](screenshots/step3.png)

## Модель Торренса–Сперроу

При ks = 0,68, m = 0,22 и F₀ = 0,35 отражение охватывает более широкие участки орнамента. Яркость бликов меняется с углами наблюдения и падения.

![Попиксельный результат модели Торренса–Сперроу](screenshots/step4.png)

## Сравнение

В `comparison.html` режим «Сравнить» показывает три результата при одинаковых геометрии, свете, наблюдателе и разрешении.

![Сравнение трёх моделей в Canvas](screenshots/step5.png)

# Вывод

Из карты глубины построена оболочка, для которой рассчитаны три изображения с одинаковыми светом и наблюдателем. Ламберт даёт диффузное распределение яркости, Фонг формирует узкие блики, а модель Торренса–Сперроу учитывает шероховатость и углы падения и наблюдения. Экспорт в трёх форматах и выбор модели управляются JSON.

# Приложение. Листинг программы

## config.json

```json
{
  "input": {"file_name": "../lab3/DepthMap_6.dat", "header": "auto"},
  "output": {"file_name": "surface.obj", "format": "obj", "canvas_name": "comparison.html"},
  "reflection_model": {
    "name": "lambert", "ambient": 0.13, "kd": 0.67, "ks": 0.68,
    "exponent": 50, "roughness": 0.22, "f0": 0.35
  },
  "light": {"direction": [-0.46, 0.20, 0.86], "intensity": 1.0},
  "camera": {"direction": [0.60, -0.83, 1.27]},
  "canvas": {"width": 640, "height": 440}
}
```

## render_surface.py

```python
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
```

## canvas_template.html

```html
<!doctype html>
<html lang="ru">
<meta charset="utf-8">
<title>ЛР № 4 · Формирование изображения поверхности</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101920;color:#e9f2f4;font:16px system-ui}
main{width:min(1120px,96vw);margin:26px auto}h1{font-size:27px;margin:0 0 16px}
nav{display:flex;gap:8px;margin-bottom:12px}button{font:inherit;background:#253643;color:#e9f2f4;border:1px solid #536775;border-radius:5px;padding:8px 13px;cursor:pointer}
button[aria-pressed=true]{background:#76d5cd;color:#12242b;border-color:#76d5cd}
#results{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
#results.single{grid-template-columns:minmax(0,760px)}
figure{margin:0;border:1px solid #374b55;background:#182630}
canvas{display:block;width:100%;height:auto}figcaption{padding:10px}
footer{padding:10px 0;color:#a8c0c5;line-height:1.55}
@media(max-width:700px){#results{grid-template-columns:1fr}}
</style>
<main>
<h1>ЛР № 4. Формирование изображения поверхности</h1>
<nav id="tabs"></nav>
<div id="results"></div>
<footer id="info"></footer>
</main>
<script>
const data=/*DATA*/;
const labels={lambert:'Ламберт',phong:'Фонг',torrance_sparrow:'Торренс–Сперроу',all:'Сравнить'};
const keys=Object.keys(data.images);
const tabs=document.querySelector('#tabs'), results=document.querySelector('#results');
const requested=new URLSearchParams(location.search).get('model');
function draw(choice) {
 results.replaceChildren();
 results.classList.toggle('single',choice!=='all');
 [...tabs.children].forEach(b=>b.setAttribute('aria-pressed',b.dataset.model===choice));
 for(const name of choice==='all'?keys:[choice]){
  const image=document.createElement('canvas'), figure=document.createElement('figure'), title=document.createElement('figcaption');
  image.width=data.canvas.width;image.height=data.canvas.height;
  const bytes=Uint8ClampedArray.from(atob(data.images[name]), c=>c.charCodeAt(0));
  image.getContext('2d').putImageData(new ImageData(bytes,image.width,image.height),0,0);
  title.textContent=labels[name]; figure.append(image,title); results.append(figure);
 }
 const m=data.model,c=data.counts;
 const info=[`${c.rows} × ${c.columns} · ${c.vertices} вершин · ${c.triangles} треугольников · ${data.canvas.width} × ${data.canvas.height} пикселей`,
   `Свет [${data.light.direction.join(', ')}] · интенсивность ${data.light.intensity} · наблюдатель [${data.camera.direction.join(', ')}]`,
   `ka = ${m.ambient} · kd = ${m.kd} · ks = ${m.ks} · p = ${m.exponent} · m = ${m.roughness} · F₀ = ${m.f0}`];
 document.querySelector('#info').replaceChildren(...info.map(text=>{const line=document.createElement('div');line.textContent=text;return line;}));
}
for(const choice of keys.length>1?[...keys,'all']:keys){
 const b=document.createElement('button');b.textContent=labels[choice];b.dataset.model=choice;b.onclick=()=>draw(choice);tabs.append(b);
}
draw(keys.includes(requested)||requested==='all'&&keys.length>1?requested:data.model.name);
</script>
</html>
```

