---
number: 3
department: 42
theme: "Конвертация карты глубины"
discipline: "Моделирование трехмерных сцен и виртуальная реальность"
student: "Д.М. Онопричук"
group: 4328
teacher: "В.А. Кузнецов"
teacher_title: "канд. техн. наук"
---

# Цель работы

Считать бинарную карту глубины, построить треугольную оболочку, визуально сопоставить её с исходной картой и экспортировать в файл трёхмерной модели.

# Задание и вариант

В методичке ЛР № 3 номер варианта выдаёт преподаватель. Для выполнения принят **рабочий вариант 6, Python и ASCII STL**. Он выбран для подготовки работы и требует сверки с номером преподавателя. Для расчёта использована карта `DepthMap_6.dat` из набора DepthMaps1-20. В карте 480 строк и 640 столбцов, размеры в заголовке записаны как два числа binary64.

# Форматы данных

**DAT.** Файл карты записан в little-endian. Сначала идут Height и Width, затем Height × Width значений IEEE 754 binary64 построчно. Программа распознаёт заголовки из двух int32 или двух binary64 по размеру файла. Нулевые глубины обозначают фон. Положение точки задаётся как (столбец, Height − 1 − строка, глубина − минимальная ненулевая глубина).

**ASCII STL.** Файл начинается с `solid` и завершается `endsolid`. В каждой записи `facet normal` находятся единичная нормаль и три координаты `vertex` в блоке `outer loop`. Вершины записываются для каждой грани. При повторном чтении одинаковые координаты объединяются.

# Выполнение работы

## Чтение карты глубины

Исходная карта помещена в каталог `lab3`. Команда запускается из корня проекта.

    python lab3/depth.py lab3/DepthMap_6.dat --output lab3/surface.stl --preview lab3/preview.html

Из 307 200 отсчётов 57 174 имеют ненулевую глубину. Ненулевые значения лежат в диапазоне от 254,93 до 321,99. В `preview.html` интенсивность ненулевых пикселей соответствует глубине. Тёмные участки внутри контура отмечают нулевые отсчёты.

![Карта глубины, построенная из файла DAT](screenshots/step1.png)

## Триангуляция и визуализация

Перебираются ячейки из четырёх соседних отсчётов. При четырёх валидных вершинах строятся два треугольника, выбирается диагональ с меньшим перепадом Z. При трёх валидных вершинах строится один треугольник. Треугольники ориентируются против часовой стрелки при взгляде сверху. В `preview.html` оболочка выводится через WebGL, браузерный интерфейс семейства OpenGL ES. При перетаскивании модель поворачивается.

![Оболочка по исходной карте в WebGL](screenshots/step2.png)

## Экспорт и повторное чтение

Файл `surface.stl` записан в ASCII. После повторного чтения файла оболочка выведена тем же визуализатором со включёнными рёбрами. Количество вершин, число граней и координаты треугольников совпали в пределах точности записи STL.

![Оболочка и рёбра после повторного чтения STL](screenshots/step3.png)

## Импорт в Blender

Команда File → Import → STL открывает `surface.stl`. После импорта Blender показывает 57 174 вершины и 112 554 треугольные грани. На оболочке видны завитки орнамента и разрывы в областях с нулевой глубиной.

![Импорт STL в Blender и статистика сетки](screenshots/step4.png)

# Функции программы

| Функция                          | Назначение                                                                         |
| -------------------------------- | ---------------------------------------------------------------------------------- |
| `read_depth`                     | Определяет формат заголовка, проверяет размеры, длину файла и конечность отсчётов. |
| `generate_sample`                | Генерирует регулярный рельеф с контрольными нулевыми областями.                    |
| `triangulate`                    | Преобразует валидные отсчёты в вершины, формирует треугольники соседних ячеек.     |
| `cross`, `subtract`, `normalize` | Реализуют векторное произведение, разность и нормировку.                           |
| `face_normal`                    | Вычисляет ненормированную нормаль грани.                                           |
| `vector_text`, `export_mesh`     | Форматируют числа и записывают сетку. В ЛР № 3 используется STL.                   |
| `read_ascii_stl`                 | Читает вершины граней STL и объединяет их по координатам.                          |
| `vertex_normals`                 | Суммирует нормали смежных граней с весом по площади и нормирует результат.         |
| `viewer_data`, `write_viewer`    | Подготавливают сетки и карту, формируют самостоятельный HTML-просмотрщик.          |
| `main`                           | Разбирает аргументы и запускает чтение, экспорт и визуализацию.                    |

В HTML-шаблоне `shader` компилирует шейдер, `buffers` заполняет буферы треугольников и рёбер, `draw` переключает режим просмотра, `canvasRender` прорисовывает буферы с проверкой глубины. Обработчики указателя поворачивают камеру.

# Вывод

Программа преобразовала карту глубины в оболочку из 57 174 вершин и 112 554 треугольников. Совпадение геометрии проверено повторным чтением STL и независимым импортом в Blender. На оболочке сохранились детали орнамента и границы областей с нулевой глубиной.

# Приложение. Листинг программы

## depth.py

```python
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
```

## viewer_template.html

```html
<!doctype html>
<html lang="ru">
  <meta charset="utf-8" />
  <title>ЛР № 3 · Конвертация карты глубины</title>
  <style>
    * {
      box-sizing: border-box;
    }
    body {
      margin: 0;
      background: #101920;
      color: #e9f2f4;
      font: 16px system-ui;
    }
    main {
      width: min(1120px, 96vw);
      margin: 26px auto;
    }
    h1 {
      font-size: 27px;
      margin: 0 0 16px;
    }
    nav {
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
    }
    button {
      font: inherit;
      background: #253643;
      color: #e9f2f4;
      border: 1px solid #536775;
      border-radius: 5px;
      padding: 8px 13px;
      cursor: pointer;
    }
    button[aria-pressed="true"] {
      background: #76d5cd;
      color: #12242b;
      border-color: #76d5cd;
    }
    canvas {
      display: block;
      width: 100%;
      height: auto;
      background: #182630;
      border: 1px solid #374b55;
    }
    #map {
      image-rendering: pixelated;
      max-width: 740px;
      margin: auto;
    }
    [hidden] {
      display: none;
    }
    footer {
      padding: 10px 0;
      color: #a8c0c5;
    }
    #wire {
      margin-left: auto;
    }
  </style>
  <main>
    <h1>ЛР № 3. Конвертация карты глубины</h1>
    <nav>
      <button data-mode="map">1. Карта глубины</button>
      <button data-mode="mesh">2. Оболочка OpenGL</button>
      <button data-mode="stl">3. Импорт STL</button>
      <button id="wire" aria-pressed="false">Рёбра сетки</button>
    </nav>
    <canvas id="surface" width="1120" height="580"></canvas>
    <canvas id="map"></canvas>
    <footer id="info"></footer>
  </main>
  <script>
    const data = /*DATA*/;
    const surface = document.querySelector('#surface');
    const map = document.querySelector('#map');
    const info = document.querySelector('#info');
    const wire = document.querySelector('#wire');
    const gl = surface.getContext('webgl', {antialias:true});
    let mode = 'map', yaw = -.48, tilt = .68, showWire = false, pointer = null;
    const samples = data.depth.filter(z => z !== 0);
    const mn = samples.reduce((a,b) => Math.min(a,b), Infinity);
    const mx = samples.reduce((a,b) => Math.max(a,b), -Infinity);
    map.width = data.width;
    map.height = data.height;
    const ctx = map.getContext('2d');
    const pixels = ctx.createImageData(data.width, data.height);
    data.depth.forEach((value,i) => {
     const t = (value-mn)/Math.max(mx-mn, 1e-10);
     pixels.data.set(value ? [32+213*t,105+139*t,127+53*t,255] : [15,25,32,255], i*4);
    });
    ctx.putImageData(pixels,0,0);

    function shader(type, source) {
     const result = gl.createShader(type);
     gl.shaderSource(result, source);
     gl.compileShader(result);
     if(!gl.getShaderParameter(result,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(result));
     return result;
    }
    const program = gl && gl.createProgram();
    if (program) {
     gl.attachShader(program, shader(gl.VERTEX_SHADER, `
      attribute vec3 p; attribute vec3 n;
      uniform vec2 angle;
      varying vec3 normal; varying float height;
      void main() {
       float c=cos(angle.x), s=sin(angle.x), ct=cos(angle.y), st=sin(angle.y);
       vec2 xy=mat2(c,s,-s,c)*p.xy;
       gl_Position=vec4(xy.x*.94,(ct*xy.y+st*p.z)*1.6,st*xy.y-ct*p.z,1.);
       normal=n; height=p.z;
      }`));
     gl.attachShader(program, shader(gl.FRAGMENT_SHADER, `
      precision mediump float;
      varying vec3 normal; varying float height;
      uniform float lines;
      void main() {
       vec3 tint=mix(vec3(.12,.48,.56),vec3(.67,.89,.64),clamp(height*3.1+.2,0.,1.));
       float diffuse=max(dot(normalize(normal),normalize(vec3(-.6,.4,1.))),0.);
       gl_FragColor=vec4(mix(tint*(.42+.58*diffuse),vec3(.14,.28,.32),lines),1.);
      }`));
     gl.linkProgram(program);
     if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
     gl.useProgram(program);
    }
    function buffers(mesh) {
     const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity];
     for(const p of mesh.v) for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i]);}
     const scale=Math.max(...hi.map((x,i)=>x-lo[i]));
     const points=mesh.v.map(p=>p.map((x,i)=>(x-(hi[i]+lo[i])*.5)/scale*1.55));
     const tris=[], edges=[];
     for (const [a,b,c] of mesh.f) {
      for(const i of [a,b,c]) tris.push(...points[i],...mesh.n[i]);
      for(const i of [a,b,b,c,c,a]) edges.push(...points[i],...mesh.n[i]);
     }
     return [tris,edges].map(values=>{
      const id=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,id);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(values),gl.STATIC_DRAW);
      return [id,values.length/6];
     });
    }
    const geometry = gl && data.meshes.map(buffers);
    function draw() {
     document.querySelectorAll('[data-mode]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.mode===mode));
     surface.hidden = mode==='map'; map.hidden = mode!=='map'; wire.disabled = mode==='map';
     if (mode==='map') {
      info.textContent = `${data.height} строк × ${data.width} столбцов · ${samples.length} ненулевых точек · глубина ${mn.toFixed(2)}–${mx.toFixed(2)} · тёмный фон = 0`;
      return;
     }
     if (!gl) { info.textContent='Для просмотра оболочки нужен WebGL.'; return; }
     const index=mode==='mesh'?0:1, mesh=data.meshes[index];
     canvasRender(geometry[index]);
     info.textContent = `${mode==='mesh'?'Триангуляция карты':'Повторное чтение ASCII STL'} · ${mesh.v.length} вершин · ${mesh.f.length} треугольников · перетащите для вращения`;
    }
    function canvasRender([triangles, edges]) {
     gl.viewport(0,0,surface.width,surface.height);
     gl.clearColor(.085,.14,.18,1);
     gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
     gl.enable(gl.DEPTH_TEST);
     gl.enable(gl.POLYGON_OFFSET_FILL);
     gl.polygonOffset(1,1);
     gl.uniform2f(gl.getUniformLocation(program,'angle'),yaw,tilt);
     const passes = [[...triangles, gl.TRIANGLES]];
     if (showWire) passes.push([...edges, gl.LINES]);
     for(const [buffer,count,kind] of passes) {
      gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      for(const [name,offset] of [['p',0],['n',12]]) {
       const a=gl.getAttribLocation(program,name);
       gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a,3,gl.FLOAT,false,24,offset);
      }
      gl.uniform1f(gl.getUniformLocation(program,'lines'),kind===gl.LINES?1:0);
      gl.drawArrays(kind,0,count);
     }
    }
    for(const button of document.querySelectorAll('[data-mode]')) button.onclick=()=>{mode=button.dataset.mode;draw();};
    wire.onclick=()=>{showWire=!showWire;wire.setAttribute('aria-pressed',showWire);draw();};
    surface.onpointerdown=e=>{pointer=[e.clientX,e.clientY];surface.setPointerCapture(e.pointerId);};
    surface.onpointerup=surface.onpointercancel=()=>{pointer=null;};
    surface.onpointermove=e=>{if(pointer){yaw+=(e.clientX-pointer[0])*.009;tilt=Math.min(1.55,Math.max(-1.55,tilt+(e.clientY-pointer[1])*.009));pointer=[e.clientX,e.clientY];draw();}};
    const params=new URLSearchParams(location.search);
    if(['map','mesh','stl'].includes(params.get('view'))) mode=params.get('view');
    if(params.get('wire')==='1') {showWire=true;wire.setAttribute('aria-pressed','true');}
    draw();
  </script>
</html>
```
