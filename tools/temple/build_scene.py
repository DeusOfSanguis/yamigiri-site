#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Процедурный генератор GLB и manifest.json для храма «Ямигири» (этапы 2–3).

Резервный полностью автоматический генератор glTF 2.0 без Blender/Node.
Имена узлов и структура по плану:
  Cover, Pages, RollTop, RollBottom, Paper, DOC_<slug>, COL_*, Item_<slug>,
  Floor, Walls, Shoji, Table, Altar, Lantern_*, Window.

Запуск:
    python3 tools/temple/build_scene.py [--cache DIR]

Текстуры Poly Haven (CC0) скачиваются в кэш и встраиваются в GLB.
"""
import argparse
import hashlib
import json
import math
import os
import struct
import sys
import urllib.request
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(ROOT))
TEMPLE_OUT = os.path.join(REPO, "content", "temple")

TEXTURES = {
    "floor_diff.jpg": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/old_wooden_floor_02/old_wooden_floor_02_diff_1k.jpg",
        "md5": "c3f6b1d3e8853b0fa46c49382e352da7",
    },
    "floor_rough.png": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/old_wooden_floor_02/old_wooden_floor_02_rough_1k.png",
        "md5": "a6233551dc6a401e0fbb56231597e0e7",
    },
    "floor_nor_gl.jpg": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/old_wooden_floor_02/old_wooden_floor_02_nor_gl_1k.jpg",
        "md5": "b3376138dd783d331e063fc38115f30d",
    },
    "planks_diff.jpg": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/old_planks_02/old_planks_02_diff_1k.jpg",
        "md5": "c3f0cbe96566c8c0001e325475065fd4",
    },
    "planks_rough.png": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/old_planks_02/old_planks_02_rough_1k.png",
        "md5": "7aec857464bca571045cc33ab6193576",
    },
    "planks_nor_gl.jpg": {
        "url": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/old_planks_02/old_planks_02_nor_gl_1k.jpg",
        "md5": "1b410991d4a8c427fd7141a2f2ee2283",
    },
}

ROOM_W = 10.0
ROOM_D = 14.0
ROOM_H = 4.6

# Опорные плоскости мебели (этап 8: посадка предметов «низ = верх подставки»).
TABLE_TOP = 0.73
PEDESTAL_TOP = 0.945   # полка-выступ: центр 0.92, толщина 0.05
PODIUM_TOP = 0.93      # боковые подиумы алтаря
LECTERN_TOP = 0.54     # лектерн под свиток молитв
REGISTRY_TOP = 1.03    # плита стенда реестра

# Трансляции узлов Item_<slug>: низ предмета = верх подставки/стола (этап 8).
ITEM_POS = {
    "index": [0.0, TABLE_TOP, 2.6],
    "ierarhiya": [-4.5, 1.75, 4.0],
    "shramy": [-4.3, round(PEDESTAL_TOP + 0.065, 4), 1.6],
    "lotosy": [-2.0, round(PODIUM_TOP + 0.065, 4), -5.6],
    "blagosloveniya": [2.0, round(PODIUM_TOP + 0.016, 4), -5.6],
    "zhalovaniya": [4.3, round(PEDESTAL_TOP + 0.065, 4), 3.8],
    "meropriyatiya": [4.5, 1.55, 1.4],
    "travy": [4.2, round(PEDESTAL_TOP + 0.065, 4), -1.4],
    "molitvy": [0.0, round(LECTERN_TOP + 0.3525, 4), -5.6],
    "magiya-krovi": [-4.3, round(PEDESTAL_TOP + 0.070, 4), -2.0],
    "otnosheniya": [4.4, round(PEDESTAL_TOP + 0.4025, 4), -4.0],
}

# slug, item node, object [x, y, z] (позиция якоря DOC_<slug> для manifest), approach [x, z];
# X/Z строго из §4 плана; kind — вид писания (book/scroll/sheet). У index якорь на 0.15 м выше книги.
ITEMS = [
    ("index", "Item_index", [0.0, round(TABLE_TOP + 0.15, 4), 2.6], [0.0, 3.8], "book"),
    ("ierarhiya", "Item_ierarhiya", list(ITEM_POS["ierarhiya"]), [-3.2, 4.0], "scroll"),
    ("shramy", "Item_shramy", list(ITEM_POS["shramy"]), [-3.2, 1.6], "book"),
    ("lotosy", "Item_lotosy", list(ITEM_POS["lotosy"]), [-2.0, -4.3], "book"),
    ("blagosloveniya", "Item_blagosloveniya", list(ITEM_POS["blagosloveniya"]), [2.0, -4.3], "scroll"),
    ("zhalovaniya", "Item_zhalovaniya", list(ITEM_POS["zhalovaniya"]), [3.2, 3.8], "book"),
    ("meropriyatiya", "Item_meropriyatiya", list(ITEM_POS["meropriyatiya"]), [3.2, 1.4], "sheet"),
    ("travy", "Item_travy", list(ITEM_POS["travy"]), [3.0, -1.4], "book"),
    ("molitvy", "Item_molitvy", list(ITEM_POS["molitvy"]), [0.0, -4.3], "scroll"),
    ("magiya-krovi", "Item_magiya-krovi", list(ITEM_POS["magiya-krovi"]), [-3.2, -2.0], "book"),
    ("otnosheniya", "Item_otnosheniya", list(ITEM_POS["otnosheniya"]), [3.2, -4.0], "scroll"),
]
DOCUMENT_KINDS = ("book", "scroll", "sheet")

# Предметы, которые должны стоять на опоре (низ = верх опоры, этап 8);
# ierarhiya и meropriyatiya навесные — для них проверяется только отсутствие пересечений.
SEATING = {
    "index": TABLE_TOP,
    "shramy": PEDESTAL_TOP,
    "lotosy": PODIUM_TOP,
    "blagosloveniya": PODIUM_TOP,
    "zhalovaniya": PEDESTAL_TOP,
    "travy": PEDESTAL_TOP,
    "molitvy": LECTERN_TOP,
    "magiya-krovi": PEDESTAL_TOP,
    "otnosheniya": PEDESTAL_TOP,
    "registry": REGISTRY_TOP,
}

# Сёдзи на боковых стенах: сторона, z центра, ширина, высота, низ.
# Этап 8: панели сдвинуты в свободные зоны стен (вне стеллажей), пересечений нет.
SHOJI_PANELS = [
    ("left", -5.0, 2.4, 2.3, 0.6),
    ("left", 5.75, 1.7, 2.3, 0.6),
    ("right", -5.85, 1.7, 2.3, 0.6),
    ("right", 5.75, 1.7, 2.3, 0.6),
]

# Плоские AABB опор (полки, стол, алтарь, подставки) — заполняется в build_room
# через add_solid и проверяется в verify_glb_and_manifest.
SURFACES = []


def add_solid(builder, group, size, center, **kwargs):
    """add_box + запись AABB в SURFACES (только для осей без поворота)."""
    builder.add_box(size, center=center, **kwargs)
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    SURFACES.append((group,
                     (center[0] - hx, center[1] - hy, center[2] - hz),
                     (center[0] + hx, center[1] + hy, center[2] + hz)))

REGISTRY = {
    "slug": "registry",
    "anchor": "DOC_registry",
    "itemNode": "Item_registry",
    "object": [1.9, 1.07, 5.05],
    "approach": [1.9, 5.9],
    "title": "Реестр глав",
}

LANTERNS = [
    {"name": "Lantern_1", "pos": [1.65, 0.0, 3.35], "anchor": "LIGHT_lantern_1"},
    {"name": "Lantern_2", "pos": [-2.25, 0.0, 5.0], "anchor": "LIGHT_lantern_2"},
    {"name": "Lantern_3", "pos": [2.55, 0.0, -3.35], "anchor": "LIGHT_lantern_3"},
]

# Прямоугольники коллизий в XZ (без радиуса персонажа; радиус 0.28 добавляет клиент).
COLLIDERS = [
    {"name": "COL_wall_left", "min": [-5.25, -7.25], "max": [-4.95, 7.25], "height": ROOM_H},
    {"name": "COL_wall_right", "min": [4.95, -7.25], "max": [5.25, 7.25], "height": ROOM_H},
    {"name": "COL_wall_north", "min": [-5.25, -7.25], "max": [5.25, -6.95], "height": ROOM_H},
    {"name": "COL_wall_south", "min": [-5.25, 6.95], "max": [5.25, 7.25], "height": ROOM_H},
    {"name": "COL_table", "min": [-1.2, 2.0], "max": [1.2, 3.2], "height": 0.73},
    {"name": "COL_archive_left", "min": [-4.95, -2.9], "max": [-4.05, 4.8], "height": 2.6},
    {"name": "COL_right_shelves", "min": [4.05, -4.8], "max": [4.95, 4.6], "height": 2.6},
    {"name": "COL_altar", "min": [-2.4, -6.95], "max": [2.4, -5.2], "height": 1.1},
    {"name": "COL_registry", "min": [1.62, 4.82], "max": [2.18, 5.28], "height": 1.1},
    {"name": "COL_lantern_1", "min": [1.41, 3.11], "max": [1.89, 3.59], "height": 1.08},
    {"name": "COL_lantern_2", "min": [-2.49, 4.76], "max": [-2.01, 5.24], "height": 1.08},
    {"name": "COL_lantern_3", "min": [2.31, -3.59], "max": [2.79, -3.11], "height": 1.08},
]

CAMERA_START = [0.0, 1.58, 5.6]
FOV = 60
FRAMES = {
    "door": {"eye": [0.0, 1.58, 6.2], "look": [0.0, 1.35, -1.5], "fov": 60},
    "altar": {"eye": [0.0, 1.58, -4.35], "look": [0.0, 1.35, 2.6], "fov": 60},
    "book": {"eye": [0.0, 1.27, 3.62], "look": [0.0, 0.88, 2.6], "fov": 42},
}


# ---------------------------------------------------------------- текстуры ---
def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_texture(cache_dir, name):
    path = os.path.join(cache_dir, name)
    meta = TEXTURES[name]
    if os.path.isfile(path) and file_md5(path) == meta["md5"]:
        return path
    os.makedirs(cache_dir, exist_ok=True)
    req = urllib.request.Request(meta["url"], headers={"User-Agent": "Mozilla/5.0 (Yamigiri builder)"})
    print("download", name)
    with urllib.request.urlopen(req, timeout=120) as r, open(path + ".tmp", "wb") as f:
        while True:
            block = r.read(65536)
            if not block:
                break
            f.write(block)
    if file_md5(path + ".tmp") != meta["md5"]:
        raise RuntimeError("md5 mismatch for " + name)
    os.replace(path + ".tmp", path)
    return path


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def color(hex_value, scale=1.0):
    h = hex_value.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [round(srgb_to_linear(v) * scale, 5) for v in rgb]


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def encode_png_rgb(width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw, 9))
        + png_chunk(b"IEND", b"")
    )


def encode_png_rgba(width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw, 9))
        + png_chunk(b"IEND", b"")
    )


def decode_png_gray16(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("not a PNG: " + path)
    pos = 8
    width = height = None
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if bit_depth != 16 or color_type != 0 or interlace != 0:
                raise RuntimeError("unsupported PNG format")
        elif kind == b"IDAT":
            idat.extend(body)
        elif kind == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    bpp = 2
    stride = width * bpp
    rows = []
    prev = bytearray(stride)
    off = 0
    for _ in range(height):
        f = raw[off]
        off += 1
        scan = bytearray(raw[off:off + stride])
        off += stride
        if f == 1:
            for i in range(bpp, stride):
                scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                scan[i] = (scan[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                scan[i] = (scan[i] + pr) & 0xFF
        elif f != 0:
            raise RuntimeError("unsupported PNG filter")
        rows.append(scan)
        prev = scan
    return width, height, rows


def pack_roughness_png(path, gain=1.0):
    width, height, rows = decode_png_gray16(path)
    out = []
    for row in rows:
        line = bytearray(width * 3)
        j = 0
        for i in range(0, width * 2, 2):
            g = min(255, int(round(row[i] * gain)))
            line[j] = 255
            line[j + 1] = g
            line[j + 2] = 0
            j += 3
        out.append(line)
    return encode_png_rgb(width, height, out)


def gen_paper_png(size=256):
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            n = ((x * 73856093) ^ (y * 19349663) ^ (x * y * 83492791)) & 0xFFFFFFFF
            grain = ((n >> 8) % 9) - 4
            fiber = -5 if ((x * 7 + y * 3) % 97 == 0) else 0
            wave = 4 if (y % 37 < 2) else 0
            r = max(0, min(255, 240 + grain + fiber + wave))
            g = max(0, min(255, 226 + grain + fiber + wave))
            b = max(0, min(255, 197 + grain + fiber + wave - 3))
            row[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_leather_png(size=256):
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            n = ((x * 374761393) ^ (y * 668265263) ^ (x * y * 1274126177)) & 0xFFFFFFFF
            grain = ((n >> 9) % 11) - 5
            pore = -8 if ((x * 13 + y * 29) % 101 < 2) else 0
            r = max(0, min(255, 82 + grain + pore))
            g = max(0, min(255, 52 + grain + pore))
            b = max(0, min(255, 44 + grain + pore))
            row[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_label_png(size=128):
    rows = [bytearray([255, 189, 116] * size) for _ in range(size)]
    for y in range(size):
        for x in range(size):
            border = x < 7 or x >= size - 7 or y < 7 or y >= size - 7
            inner = x < 12 or x >= size - 12 or y < 12 or y >= size - 12
            glyph = False
            if not border and not inner:
                gx, gy = x - 24, y - 24
                if 0 <= gx < 80 and 0 <= gy < 80:
                    glyph = (
                        (18 <= gx < 26 and 10 <= gy < 70)
                        or (54 <= gx < 62 and 10 <= gy < 70)
                        or (10 <= gx < 70 and 18 <= gy < 26)
                        or (10 <= gx < 70 and 54 <= gy < 62)
                        or (30 <= gx < 50 and 32 <= gy < 48)
                    )
            c = (81, 52, 44) if (border or glyph) else ((255, 189, 116) if inner else (235, 208, 160))
            rows[y][x * 3:x * 3 + 3] = bytes(c)
    return encode_png_rgb(size, size, rows)


def gen_seal_png(size=128):
    rows = [bytearray([146, 45, 57] * size) for _ in range(size)]
    for y in range(size):
        for x in range(size):
            border = x < 8 or x >= size - 8 or y < 8 or y >= size - 8
            gx, gy = x - 28, y - 28
            glyph = False
            if 0 <= gx < 72 and 0 <= gy < 72:
                glyph = (
                    (8 <= gx < 16 and 6 <= gy < 66)
                    or (56 <= gx < 64 and 6 <= gy < 66)
                    or (6 <= gx < 66 and 8 <= gy < 16)
                    or (6 <= gx < 66 and 56 <= gy < 64)
                    or (26 <= gx < 46 and 24 <= gy < 48)
                )
            c = (240, 226, 197) if (border or glyph) else (146, 45, 57)
            rows[y][x * 3:x * 3 + 3] = bytes(c)
    return encode_png_rgb(size, size, rows)


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _lerp3(a, b, t):
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def gen_lantern_emissive_png(size=64):
    """Градиент бумаги андона: тёплый свет к центру панели, янтарь по краям."""
    edge, center = (255, 150, 84), (255, 230, 174)
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            px = (x + 0.5) / size * 2.0 - 1.0
            py = (y + 0.5) / size * 2.0 - 1.0
            r = math.sqrt(px * px + py * py)
            f = 1.0 - _clamp01(r / 0.98) ** 1.5
            c = _lerp3(edge, center, f)
            row[x * 3:x * 3 + 3] = bytes(c)
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_shoji_emissive_png(size=64):
    """Градиент бумаги сёдзи: светлее к центру панели (холодное свечение)."""
    edge, center = (150, 175, 200), (235, 245, 255)
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            px = (x + 0.5) / size * 2.0 - 1.0
            py = (y + 0.5) / size * 2.0 - 1.0
            r = math.sqrt(px * px + py * py)
            f = 1.0 - _clamp01(r / 0.98) ** 1.7
            c = _lerp3(edge, center, f)
            row[x * 3:x * 3 + 3] = bytes(c)
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_lotus_emissive_png(size=64):
    """Градиент лепестка лотоса: ярче к кончику (v=1) и к светлому краю (|u-0.5|)."""
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            u = (x + 0.5) / size
            v = 1.0 - (y + 0.5) / size
            edge = abs(u - 0.5) * 2.0
            f = _clamp01(0.12 + 0.62 * v + 0.34 * edge)
            r = int(round(165 + 90 * f))
            g = int(round(195 + 60 * f))
            b = int(round(215 + 40 * f))
            row[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_sky_grad_png(size=128):
    """Небо окна: радиальное свечение вокруг луны (uv 0.34, 0.71 — как у WindowMoon)."""
    moon_u, moon_v = 0.34, 0.71
    deep, halo, near = (18, 34, 58), (70, 120, 176), (212, 234, 250)
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        v = 1.0 - (y + 0.5) / size
        for x in range(size):
            u = (x + 0.5) / size
            d = math.hypot(u - moon_u, v - moon_v)
            a = _clamp01(1.0 - d / 0.85) ** 1.5
            if a < 0.55:
                c = _lerp3(deep, halo, a / 0.55)
            else:
                c = _lerp3(halo, near, (a - 0.55) / 0.45)
            row[x * 3:x * 3 + 3] = bytes(c)
        rows.append(row)
    return encode_png_rgb(size, size, rows)


def gen_blob_png(size=64):
    """Контактная тень: мягкое чёрное пятно с альфой (RGBA, radial falloff)."""
    rows = []
    for y in range(size):
        row = bytearray(size * 4)
        for x in range(size):
            px = (x + 0.5) / size * 2.0 - 1.0
            py = (y + 0.5) / size * 2.0 - 1.0
            r = math.sqrt(px * px + py * py)
            a = 0.58 * (1.0 - _clamp01(r / 0.985)) ** 1.6
            row[x * 4:x * 4 + 4] = bytes((0, 0, 0, int(round(a * 255))))
        rows.append(row)
    return encode_png_rgba(size, size, rows)


# ---------------------------------------------------------------- геометрия ---
FACES = [
    ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
    ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
    ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
    ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    ((0, 1, 0), (1, 0, 0), (0, 0, -1)),
    ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
]


def rotate_vec(v, rot):
    if not rot:
        return v
    rx, ry, rz = rot
    x, y, z = v
    if rx:
        c, s = math.cos(rx), math.sin(rx)
        y, z = y * c - z * s, y * s + z * c
    if ry:
        c, s = math.cos(ry), math.sin(ry)
        x, z = x * c + z * s, -x * s + z * c
    if rz:
        c, s = math.cos(rz), math.sin(rz)
        x, y = x * c - y * s, x * s + y * c
    return (x, y, z)


class MeshBuilder:
    def __init__(self):
        self.pos = []
        self.nrm = []
        self.uv = []
        self.idx = []

    def add_tri(self, p0, p1, p2, n=None, uv0=(0.0, 0.0), uv1=(1.0, 0.0), uv2=(0.0, 1.0)):
        if n is None:
            ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
            l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            n = (nx / l, ny / l, nz / l)
        base = len(self.pos)
        for p, uv in ((p0, uv0), (p1, uv1), (p2, uv2)):
            self.pos.append(p)
            self.nrm.append(n)
            self.uv.append(uv)
        self.idx.extend([base, base + 1, base + 2])

    def add_quad(self, p0, p1, p2, p3, n=None, uvs=None):
        if n is None:
            ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
            l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            n = (nx / l, ny / l, nz / l)
        if uvs is None:
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        base = len(self.pos)
        for p, uv in zip((p0, p1, p2, p3), uvs):
            self.pos.append(p)
            self.nrm.append(n)
            self.uv.append(uv)
        self.idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_box(self, size, center=(0.0, 0.0, 0.0), uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0),
                unit_uv=False, rotation=None):
        sx, sy, sz = size
        cx, cy, cz = center
        ext = {"x": sx / 2, "y": sy / 2, "z": sz / 2}

        def axis_ext(axis):
            if axis[0]:
                return ext["x"]
            if axis[1]:
                return ext["y"]
            return ext["z"]

        for n, u, v in FACES:
            hn, hu, hv = axis_ext(n), axis_ext(u), axis_ext(v)
            base = len(self.pos)
            rn = rotate_vec(n, rotation)
            for su, sv in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                local = (
                    n[0] * hn + u[0] * su * hu + v[0] * sv * hv,
                    n[1] * hn + u[1] * su * hu + v[1] * sv * hv,
                    n[2] * hn + u[2] * su * hu + v[2] * sv * hv,
                )
                rp = rotate_vec(local, rotation)
                p = (cx + rp[0], cy + rp[1], cz + rp[2])
                self.pos.append(p)
                self.nrm.append(rn)
                if unit_uv:
                    self.uv.append(((su + 1) * 0.5, (sv + 1) * 0.5))
                else:
                    self.uv.append((
                        (local[0] * u[0] + local[1] * u[1] + local[2] * u[2]) * uv_scale[0] + uv_offset[0],
                        (local[0] * v[0] + local[1] * v[1] + local[2] * v[2]) * uv_scale[1] + uv_offset[1],
                    ))
            self.idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_floor(self, width, depth, y=0.0, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0)):
        hw, hd = width / 2, depth / 2
        pts = [
            ((-hw, y, -hd), (-hw * uv_scale[0] + uv_offset[0], -hd * uv_scale[1] + uv_offset[1])),
            ((-hw, y, hd), (-hw * uv_scale[0] + uv_offset[0], hd * uv_scale[1] + uv_offset[1])),
            ((hw, y, hd), (hw * uv_scale[0] + uv_offset[0], hd * uv_scale[1] + uv_offset[1])),
            ((hw, y, -hd), (hw * uv_scale[0] + uv_offset[0], -hd * uv_scale[1] + uv_offset[1])),
        ]
        base = len(self.pos)
        for p, uv in pts:
            self.pos.append(p)
            self.nrm.append((0.0, 1.0, 0.0))
            self.uv.append(uv)
        self.idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_disc(self, radius, segments, center, uv_scale=(0.5, 0.5)):
        cx, cy, cz = center
        base = len(self.pos)
        self.pos.append((cx, cy, cz))
        self.nrm.append((0.0, 0.0, 1.0))
        self.uv.append((0.5, 0.5))
        for i in range(segments + 1):
            a = i / segments * math.pi * 2.0
            x = cx + math.cos(a) * radius
            y = cy + math.sin(a) * radius
            self.pos.append((x, y, cz))
            self.nrm.append((0.0, 0.0, 1.0))
            self.uv.append((0.5 + math.cos(a) * radius * uv_scale[0], 0.5 + math.sin(a) * radius * uv_scale[1]))
        for i in range(segments):
            self.idx.extend([base, base + 1 + i, base + 2 + i])

    def add_petal(self, angle, r0, r1, y0, y_mid, y_tip, width):
        dx, dz = math.cos(angle), math.sin(angle)
        tx, tz = -math.sin(angle), math.cos(angle)
        rm = (r0 + r1) * 0.5
        base = (dx * r0, y0, dz * r0)
        left = (dx * rm + tx * width, y_mid, dz * rm + tz * width)
        tip = (dx * r1, y_tip, dz * r1)
        right = (dx * rm - tx * width, y_mid, dz * rm - tz * width)
        # UV лепестка (для градиентной emissive-текстуры): v — от основания к кончику,
        # u — от края к центру лепестка.
        uv_base = (0.5, 0.0)
        uv_left = (0.0, 0.6)
        uv_tip = (0.5, 1.0)
        uv_right = (1.0, 0.6)
        self.add_tri(base, left, tip, uv0=uv_base, uv1=uv_left, uv2=uv_tip)
        self.add_tri(base, tip, right, uv0=uv_base, uv1=uv_tip, uv2=uv_right)

    def add_holed_wall(self, x0, x1, y0, y1, z_front, z_back, cx, cy, radius, segments=32):
        """Стена-плита с круглым отверстием под окно (нормали наружу и в просвет)."""
        def outer_point(a):
            ca, sa = math.cos(a), math.sin(a)
            tx = ((x1 - cx) / ca) if ca > 1e-9 else (((x0 - cx) / ca) if ca < -1e-9 else 1e9)
            ty = ((y1 - cy) / sa) if sa > 1e-9 else (((y0 - cy) / sa) if sa < -1e-9 else 1e9)
            t = min(tx, ty)
            return (cx + ca * t, cy + sa * t)

        def uv(p):
            return ((p[0] - x0) / (x1 - x0) * 4.0, (p[1] - y0) / (y1 - y0) * 2.0)

        ring = []
        for i in range(segments):
            a = i / segments * 2.0 * math.pi
            ai = (cx + math.cos(a) * radius, cy + math.sin(a) * radius)
            ring.append((ai, outer_point(a)))
        for i in range(segments):
            ai, ao = ring[i]
            aj, ap = ring[(i + 1) % segments]
            # лицевая сторона (+z, в комнату)
            self.add_quad((ai[0], ai[1], z_front), (aj[0], aj[1], z_front),
                          (ap[0], ap[1], z_front), (ao[0], ao[1], z_front),
                          n=(0.0, 0.0, 1.0), uvs=[uv(ai), uv(aj), uv(ap), uv(ao)])
            # тыльная сторона (-z)
            self.add_quad((ai[0], ai[1], z_back), (ao[0], ao[1], z_back),
                          (ap[0], ap[1], z_back), (aj[0], aj[1], z_back),
                          n=(0.0, 0.0, -1.0), uvs=[uv(ai), uv(ao), uv(ap), uv(aj)])
            # внутренняя боковина отверстия (нормаль к центру окна)
            mx = (ai[0] + aj[0]) * 0.5 - cx
            my = (ai[1] + aj[1]) * 0.5 - cy
            l = math.hypot(mx, my) or 1.0
            self.add_quad((ai[0], ai[1], z_front), (aj[0], aj[1], z_front),
                          (aj[0], aj[1], z_back), (ai[0], ai[1], z_back),
                          n=(-mx / l, -my / l, 0.0), uvs=[uv(ai), uv(aj), uv(aj), uv(ai)])


def compute_tangents(pos, nrm, uv, idx):
    """Тангенсы (vec4, w = handedness) для мешей с normalTexture."""
    tan = [[0.0, 0.0, 0.0] for _ in pos]
    bitan = [[0.0, 0.0, 0.0] for _ in pos]
    for t in range(0, len(idx) - 2, 3):
        i0, i1, i2 = idx[t], idx[t + 1], idx[t + 2]
        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        s1 = uv[i1][0] - uv[i0][0]
        t1 = uv[i1][1] - uv[i0][1]
        s2 = uv[i2][0] - uv[i0][0]
        t2 = uv[i2][1] - uv[i0][1]
        det = s1 * t2 - s2 * t1
        if abs(det) < 1e-12:
            continue
        r = 1.0 / det
        tx = ((t2 * e1[0] - t1 * e2[0]) * r, (t2 * e1[1] - t1 * e2[1]) * r, (t2 * e1[2] - t1 * e2[2]) * r)
        bx = ((s1 * e2[0] - s2 * e1[0]) * r, (s1 * e2[1] - s2 * e1[1]) * r, (s1 * e2[2] - s2 * e1[2]) * r)
        for i in (i0, i1, i2):
            for k in range(3):
                tan[i][k] += tx[k]
                bitan[i][k] += bx[k]
    out = []
    for i in range(len(pos)):
        n = nrm[i]
        t = tan[i]
        b = bitan[i]
        d = n[0] * t[0] + n[1] * t[1] + n[2] * t[2]
        ox, oy, oz = t[0] - n[0] * d, t[1] - n[1] * d, t[2] - n[2] * d
        l = math.sqrt(ox * ox + oy * oy + oz * oz)
        if l < 1e-8:
            # вырожденный UV: произвольный перпендикуляр к нормали
            ax = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
            cx = n[1] * ax[2] - n[2] * ax[1]
            cy = n[2] * ax[0] - n[0] * ax[2]
            cz = n[0] * ax[1] - n[1] * ax[0]
            l = math.sqrt(cx * cx + cy * cy + cz * cz) or 1.0
            ox, oy, oz = cx / l, cy / l, cz / l
        else:
            ox, oy, oz = ox / l, oy / l, oz / l
        cx = n[1] * oz - n[2] * oy
        cy = n[2] * ox - n[0] * oz
        cz = n[0] * oy - n[1] * ox
        w = -1.0 if (cx * b[0] + cy * b[1] + cz * b[2]) < 0.0 else 1.0
        out.append((ox, oy, oz, w))
    return out


class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.buffer_views = []
        self.accessors = []
        self.images = []
        self.textures = []
        self.samplers = []
        self.materials = []
        self.meshes = []
        self.nodes = []
        self.roots = []

    def add_view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin.extend(data)
        view = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            view["target"] = target
        self.buffer_views.append(view)
        return len(self.buffer_views) - 1

    def add_accessor(self, values, kind, component_type=5126, target=None, with_bounds=False):
        if kind == "SCALAR":
            if component_type == 5123:
                data = struct.pack("<" + "H" * len(values), *values)
            else:
                data = struct.pack("<" + "I" * len(values), *values)
            count = len(values)
        else:
            flat = [c for item in values for c in item]
            data = struct.pack("<" + "f" * len(flat), *flat)
            count = len(values)
        view = self.add_view(data, target)
        acc = {"bufferView": view, "componentType": component_type, "count": count, "type": kind}
        if with_bounds:
            if kind == "VEC3":
                xs = [v[0] for v in values]
                ys = [v[1] for v in values]
                zs = [v[2] for v in values]
                acc["min"] = [min(xs), min(ys), min(zs)]
                acc["max"] = [max(xs), max(ys), max(zs)]
            elif kind == "VEC2":
                xs = [v[0] for v in values]
                ys = [v[1] for v in values]
                acc["min"] = [min(xs), min(ys)]
                acc["max"] = [max(xs), max(ys)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def add_image(self, name, mime, data):
        view = self.add_view(data)
        self.images.append({"name": name, "mimeType": mime, "bufferView": view})
        return len(self.images) - 1

    def sampler(self, wrap):
        wrap_code = {"REPEAT": 10497, "CLAMP_TO_EDGE": 33071}[wrap]
        for i, s in enumerate(self.samplers):
            if s["wrapS"] == wrap_code and s["wrapT"] == wrap_code:
                return i
        self.samplers.append({"magFilter": 9729, "minFilter": 9987, "wrapS": wrap_code, "wrapT": wrap_code})
        return len(self.samplers) - 1

    def add_texture(self, image_idx, wrap="REPEAT", name=None):
        tex = {"source": image_idx, "sampler": self.sampler(wrap)}
        if name:
            tex["name"] = name
        self.textures.append(tex)
        return len(self.textures) - 1

    def add_material(self, name, base_color=None, roughness=1.0, metallic=0.0,
                     base_color_tex=None, roughness_tex=None, normal_tex=None,
                     normal_scale=1.0,
                     emissive=None, emissive_tex=None, double_sided=False,
                     alpha_mode=None, alpha_cutoff=None, occlusion_tex=None):
        pbr = {"metallicFactor": metallic, "roughnessFactor": roughness}
        if base_color is not None:
            pbr["baseColorFactor"] = list(base_color) + [1.0]
        if base_color_tex is not None:
            pbr["baseColorTexture"] = {"index": base_color_tex}
        if roughness_tex is not None:
            pbr["metallicRoughnessTexture"] = {"index": roughness_tex}
            pbr["metallicFactor"] = 1.0
            pbr["roughnessFactor"] = 1.0
        mat = {"name": name, "pbrMetallicRoughness": pbr}
        # glTF 2.0: normalTexture живёт на уровне материала, не внутри pbrMetallicRoughness.
        if normal_tex is not None:
            mat["normalTexture"] = {"index": normal_tex, "scale": round(float(normal_scale), 3)}
        if emissive is not None or emissive_tex is not None:
            mat["emissiveFactor"] = list(emissive) if emissive is not None else [1.0, 1.0, 1.0]
            if emissive_tex is not None:
                mat["emissiveTexture"] = {"index": emissive_tex}
        if occlusion_tex is not None:
            mat["occlusionTexture"] = {"index": occlusion_tex}
        if alpha_mode:
            mat["alphaMode"] = alpha_mode
            if alpha_mode == "MASK" and alpha_cutoff is not None:
                mat["alphaCutoff"] = round(float(alpha_cutoff), 3)
        if double_sided:
            mat["doubleSided"] = True
        self.materials.append(mat)
        return len(self.materials) - 1

    def add_mesh(self, name, builder, material_idx=None):
        if not builder.pos:
            raise ValueError("empty mesh " + name)
        pos_acc = self.add_accessor(builder.pos, "VEC3", 5126, 34962, True)
        nrm_acc = self.add_accessor(builder.nrm, "VEC3", 5126, 34962)
        uv_acc = self.add_accessor(builder.uv, "VEC2", 5126, 34962, True)
        idx_acc = self.add_accessor(builder.idx, "SCALAR", 5123, 34963)
        attributes = {"POSITION": pos_acc, "NORMAL": nrm_acc, "TEXCOORD_0": uv_acc}
        if material_idx is not None and "normalTexture" in self.materials[material_idx]:
            tan_acc = self.add_accessor(compute_tangents(builder.pos, builder.nrm, builder.uv, builder.idx),
                                        "VEC4", 5126, 34962)
            attributes["TANGENT"] = tan_acc
        prim = {
            "attributes": attributes,
            "indices": idx_acc,
            "mode": 4,
        }
        if material_idx is not None:
            prim["material"] = material_idx
        self.meshes.append({"name": name, "primitives": [prim]})
        return len(self.meshes) - 1

    def add_node(self, name, mesh=None, translation=None, children=None, extras=None):
        node = {"name": name}
        if mesh is not None:
            node["mesh"] = mesh
        if translation is not None:
            node["translation"] = [round(float(v), 6) for v in translation]
        if children:
            node["children"] = list(children)
        if extras is not None:
            node["extras"] = extras
        self.nodes.append(node)
        return len(self.nodes) - 1

    def root(self, idx):
        self.roots.append(idx)

    def add_mesh_node(self, name, builder, material_idx=None, translation=None, extras=None, is_root=True, children=None):
        mesh_idx = self.add_mesh(name, builder, material_idx)
        node_idx = self.add_node(name, mesh=mesh_idx, translation=translation, extras=extras, children=children)
        if is_root:
            self.root(node_idx)
        return node_idx

    def write(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        gltf = {
            "asset": {"version": "2.0", "generator": "Yamigiri procedural glTF builder (Python)"},
            "scene": 0,
            "scenes": [{"name": "Scene", "nodes": self.roots}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "textures": self.textures,
            "images": self.images,
            "samplers": self.samplers,
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.bin)}],
        }
        json_bytes = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        while len(json_bytes) % 4:
            json_bytes += b" "
        bin_data = bytes(self.bin)
        while len(bin_data) % 4:
            bin_data += b"\x00"
        total = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
            f.write(json_bytes)
            f.write(struct.pack("<II", len(bin_data), 0x004E4942))
            f.write(bin_data)
        print("wrote", os.path.relpath(path, REPO), f"{total / 1048576:.2f} MB, nodes={len(self.nodes)}, meshes={len(self.meshes)}")


def load_raw_textures(cache_dir):
    return {
        "floor_diff": (open(ensure_texture(cache_dir, "floor_diff.jpg"), "rb").read(), "image/jpeg"),
        "floor_nor": (open(ensure_texture(cache_dir, "floor_nor_gl.jpg"), "rb").read(), "image/jpeg"),
        "floor_rough": (pack_roughness_png(ensure_texture(cache_dir, "floor_rough.png")), "image/png"),
        "planks_diff": (open(ensure_texture(cache_dir, "planks_diff.jpg"), "rb").read(), "image/jpeg"),
        "planks_nor": (open(ensure_texture(cache_dir, "planks_nor_gl.jpg"), "rb").read(), "image/jpeg"),
        # Этап 8: старые доски почти матовые (gain 1.5 → roughness ≈1.0): столешница
        # перестаёт ловить холодный блик луны под скользящим углом («сланец»).
        "planks_rough": (pack_roughness_png(ensure_texture(cache_dir, "planks_rough.png"), gain=1.5), "image/png"),
        "paper": (gen_paper_png(), "image/png"),
        "leather": (gen_leather_png(), "image/png"),
        "label": (gen_label_png(), "image/png"),
        "seal": (gen_seal_png(), "image/png"),
        "em_lantern": (gen_lantern_emissive_png(), "image/png"),
        "em_shoji": (gen_shoji_emissive_png(), "image/png"),
        "em_lotus": (gen_lotus_emissive_png(), "image/png"),
        "sky_grad": (gen_sky_grad_png(), "image/png"),
        "blob": (gen_blob_png(), "image/png"),
    }


def add_images_to(glb, raw, keys):
    img = {}
    for key in keys:
        data, mime = raw[key]
        img[key] = glb.add_image(key, mime, data)
    return img


def add_collider_proxies(glb):
    """Скрытые прокси COL_*: отдельные узлы, не сливаются с видимой геометрией."""
    for col in COLLIDERS:
        mn, mx = col["min"], col["max"]
        h = col.get("height", 1.0)
        b = MeshBuilder()
        b.add_box((mx[0] - mn[0], h, mx[1] - mn[1]),
                  center=((mn[0] + mx[0]) / 2, h / 2, (mn[1] + mx[1]) / 2))
        glb.add_mesh_node(col["name"], b, None, extras={"proxy": True})


def build_room(cache_dir):
    del SURFACES[:]
    glb = GLB()
    raw = load_raw_textures(cache_dir)
    img = add_images_to(glb, raw, ["floor_diff", "floor_nor", "floor_rough", "planks_diff",
                                   "planks_nor", "planks_rough", "paper",
                                   "em_shoji", "em_lotus", "sky_grad", "blob"])
    tex_floor_diff = glb.add_texture(img["floor_diff"], "REPEAT", "floor_diff")
    tex_floor_nor = glb.add_texture(img["floor_nor"], "REPEAT", "floor_nor")
    tex_floor_rough = glb.add_texture(img["floor_rough"], "REPEAT", "floor_rough")
    tex_planks_diff = glb.add_texture(img["planks_diff"], "REPEAT", "planks_diff")
    tex_planks_nor = glb.add_texture(img["planks_nor"], "REPEAT", "planks_nor")
    tex_planks_rough = glb.add_texture(img["planks_rough"], "REPEAT", "planks_rough")
    tex_paper = glb.add_texture(img["paper"], "REPEAT", "paper")
    tex_em_shoji = glb.add_texture(img["em_shoji"], "CLAMP_TO_EDGE", "em_shoji")
    tex_em_lotus = glb.add_texture(img["em_lotus"], "CLAMP_TO_EDGE", "em_lotus")
    tex_sky_grad = glb.add_texture(img["sky_grad"], "CLAMP_TO_EDGE", "sky_grad")
    tex_blob = glb.add_texture(img["blob"], "CLAMP_TO_EDGE", "blob")

    mat_floor = glb.add_material("floor_wood", roughness=1.0, metallic=1.0,
                                 base_color_tex=tex_floor_diff, roughness_tex=tex_floor_rough, normal_tex=tex_floor_nor)
    # Этап 8: столешница «сланец» — приглушённый тинт и более выраженный рельеф.
    mat_planks = glb.add_material("table_planks", base_color=[0.62, 0.50, 0.40], roughness=1.0, metallic=1.0,
                                  base_color_tex=tex_planks_diff, roughness_tex=tex_planks_rough, normal_tex=tex_planks_nor,
                                  normal_scale=1.3)
    # Потолок — тот же старый планкен с тёплым тинтом (раньше был wall_dark → чёрная дыра).
    mat_ceiling = glb.add_material("ceiling_planks", base_color=[0.62, 0.50, 0.40], roughness=1.0, metallic=1.0,
                                   base_color_tex=tex_planks_diff, roughness_tex=tex_planks_rough, normal_tex=tex_planks_nor)
    mat_wall = glb.add_material("wall_dark", base_color=color("#35455e"), roughness=0.95, metallic=0.0)
    mat_wood = glb.add_material("wood_frame", base_color=color("#51342C"), roughness=0.78, metallic=0.0)
    mat_wood_dark = glb.add_material("wood_dark", base_color=color("#3a2621"), roughness=0.72, metallic=0.0)
    mat_stone = glb.add_material("stone_dark", base_color=color("#1d2736"), roughness=0.92, metallic=0.0)
    mat_shoji = glb.add_material("shoji_paper", base_color=color("#F0E2C5"), roughness=0.9, metallic=0.0,
                                 base_color_tex=tex_paper, emissive=color("#A6D6EF", 0.42),
                                 emissive_tex=tex_em_shoji)
    mat_window = glb.add_material("window_night", base_color=color("#13243c"), roughness=1.0, metallic=0.0,
                                  emissive=[1.0, 1.0, 1.0], emissive_tex=tex_sky_grad)
    mat_moon = glb.add_material("window_moon", base_color=color("#f2fbff"), roughness=1.0, metallic=0.0,
                                emissive=color("#f2fbff", 0.9))
    mat_tree = glb.add_material("window_trees", base_color=color("#0c1522"), roughness=1.0, metallic=0.0)
    mat_lotus_outer = glb.add_material("lotus_outer", base_color=color("#8fc4e6"), roughness=0.25, metallic=0.0,
                                       emissive=color("#7fb6e0", 0.55), emissive_tex=tex_em_lotus, double_sided=True)
    mat_lotus_inner = glb.add_material("lotus_inner", base_color=color("#cfe9fb"), roughness=0.22, metallic=0.0,
                                       emissive=color("#bfe2fa", 0.75), emissive_tex=tex_em_lotus, double_sided=True)
    mat_lotus_core = glb.add_material("lotus_core", base_color=color("#ffd49a"), roughness=0.3, metallic=0.0,
                                      emissive=color("#FFBD74", 0.7))
    # Декоративные корешки приглушены (этап 6, ещё тише на этапе 8): активные предметы читаются ярче.
    mat_decor_leather = glb.add_material("decor_leather", base_color=color("#241d1b"), roughness=0.82, metallic=0.0)
    mat_decor_cream = glb.add_material("decor_cream", base_color=color("#6a5f4e"), roughness=0.92, metallic=0.0)
    mat_decor_red = glb.add_material("decor_red", base_color=color("#4e2229"), roughness=0.74, metallic=0.0)
    mat_decor_green = glb.add_material("decor_green", base_color=color("#263528"), roughness=0.85, metallic=0.0)
    mat_herb = glb.add_material("decor_herb", base_color=color("#2f4334"), roughness=0.9, metallic=0.0)
    mat_dry = glb.add_material("decor_dry", base_color=color("#574d38"), roughness=0.9, metallic=0.0)
    mat_gold = glb.add_material("decor_gold", base_color=color("#8a6c48"), roughness=0.55, metallic=0.25)
    # Контактные тени (этап 8): мягкие чёрные «кляксы» с альфой (BLEND).
    mat_blob = glb.add_material("shadow_blob", base_color=[0.0, 0.0, 0.0], roughness=1.0, metallic=0.0,
                                base_color_tex=tex_blob, alpha_mode="BLEND")

    # ---- архитектура ----
    b = MeshBuilder()
    b.add_floor(ROOM_W, ROOM_D, 0.0, uv_scale=(0.30, 0.26), uv_offset=(0.5, 0.5))
    glb.add_mesh_node("Floor", b, mat_floor)

    b = MeshBuilder()
    b.add_box((0.16, ROOM_H, ROOM_D + 0.2), center=(-5.08, ROOM_H / 2, 0.0))
    glb.add_mesh_node("Wall_Left", b, mat_wall)
    b = MeshBuilder()
    b.add_box((0.16, ROOM_H, ROOM_D + 0.2), center=(5.08, ROOM_H / 2, 0.0))
    glb.add_mesh_node("Wall_Right", b, mat_wall)
    # Северная стена с круглым проёмом под окно: свет луны проходит только сквозь окно.
    b = MeshBuilder()
    b.add_holed_wall(-(ROOM_W + 0.2) / 2, (ROOM_W + 0.2) / 2, 0.0, ROOM_H,
                     -7.0, -7.16, 0.0, 2.9, 1.05, 32)
    glb.add_mesh_node("Wall_North", b, mat_wall)
    b = MeshBuilder()
    b.add_box((ROOM_W + 0.2, ROOM_H, 0.16), center=(0.0, ROOM_H / 2, 7.08))
    glb.add_mesh_node("Wall_South", b, mat_wall)

    # потолок (тёплые доски) и балки
    b = MeshBuilder()
    b.add_box((ROOM_W + 0.2, 0.12, ROOM_D + 0.2), center=(0.0, ROOM_H + 0.06, 0.0), uv_scale=(0.28, 0.28))
    glb.add_mesh_node("Ceiling", b, mat_ceiling)
    b = MeshBuilder()
    for z in (-5.2, -2.6, 0.0, 2.6, 5.2):
        b.add_box((ROOM_W, 0.18, 0.22), center=(0.0, ROOM_H - 0.18, z), uv_scale=(0.4, 0.4))
    for x in (-2.5, 2.5):
        b.add_box((0.18, 0.16, ROOM_D), center=(x, ROOM_H - 0.34, 0.0), uv_scale=(0.4, 0.4))
    glb.add_mesh_node("Beams", b, mat_wood_dark)

    # дверь за спиной (южная стена) — место будущего расширения
    b = MeshBuilder()
    b.add_box((2.2, 0.16, 0.18), center=(0.0, 3.08, 6.92), uv_scale=(0.6, 0.6))
    for x in (-1.04, 1.04):
        b.add_box((0.16, 3.0, 0.18), center=(x, 1.5, 6.92), uv_scale=(0.6, 0.6))
    b.add_box((0.92, 2.9, 0.10), center=(-0.5, 1.45, 6.90), uv_scale=(0.6, 0.6))
    b.add_box((0.92, 2.9, 0.10), center=(0.5, 1.45, 6.90), uv_scale=(0.6, 0.6))
    for x in (-0.78, -0.22, 0.22, 0.78):
        b.add_box((0.04, 2.6, 0.13), center=(x, 1.45, 6.90), uv_scale=(0.6, 0.6))
    glb.add_mesh_node("Door_South", b, mat_wood_dark)

    # сёдзи на боковых стенах (холодный свет): панели в свободных зонах, вне стеллажей
    frame_b = MeshBuilder()
    paper_b = MeshBuilder()
    for side, zc, width, height, bottom in SHOJI_PANELS:
        sign = -1.0 if side == "left" else 1.0
        xf = sign * 4.90
        xp = sign * 4.945
        yc = bottom + height / 2
        # рама
        for dz in (-width / 2 + 0.04, width / 2 - 0.04):
            frame_b.add_box((0.09, height, 0.09), center=(xf, yc, zc + dz), uv_scale=(0.5, 0.5))
        for dy in (0.04, height - 0.04):
            frame_b.add_box((0.09, 0.09, width), center=(xf, bottom + dy, zc), uv_scale=(0.5, 0.5))
        cols, rows = 4, 5
        for i in range(1, cols):
            z = zc - width / 2 + width * i / cols
            frame_b.add_box((0.035, height - 0.16, 0.03), center=(xf, yc, z), uv_scale=(0.5, 0.5))
        for j in range(1, rows):
            y = bottom + height * j / rows
            frame_b.add_box((0.035, 0.03, width - 0.16), center=(xf, y, zc), uv_scale=(0.5, 0.5))
        # unit_uv: градиент бумаги (emissiveTexture) ровно по панели
        paper_b.add_box((0.012, height - 0.12, width - 0.12), center=(xp, yc, zc), unit_uv=True)
    frame_idx = glb.add_mesh_node("ShojiFrame", frame_b, mat_wood, is_root=False)
    paper_idx = glb.add_mesh_node("ShojiPaper", paper_b, mat_shoji, is_root=False)
    shoji_group = glb.add_node("Shoji", children=[frame_idx, paper_idx])
    glb.root(shoji_group)

    # круглое окно на северной стене + силуэты деревьев
    win_c = (0.0, 2.9, -6.985)
    b = MeshBuilder()
    b.add_disc(1.05, 36, win_c)
    glb.add_mesh_node("WindowSky", b, mat_window)
    b = MeshBuilder()
    b.add_disc(0.18, 20, (-0.32, 3.32, -6.975))
    glb.add_mesh_node("WindowMoon", b, mat_moon)
    b = MeshBuilder()
    # стволы и ветви в зоне окна
    for tx, height, base_y in [(-0.42, 1.55, 1.85), (0.18, 1.85, 1.85), (0.58, 1.25, 1.85)]:
        b.add_box((0.055, height, 0.012), center=(tx, base_y + height / 2, -6.965))
    for tx, y, length, rz in [(-0.42, 3.0, 0.45, 0.55), (-0.42, 2.55, 0.36, -0.6),
                              (0.18, 3.35, 0.5, 0.7), (0.18, 2.75, 0.4, -0.55),
                              (0.58, 2.7, 0.35, 0.5)]:
        b.add_box((length, 0.035, 0.012), center=(tx, y, -6.965), rotation=(0, 0, rz))
    # кроны кластерами 0.12–0.2 м (этап 8)
    for cx, cy, sz in [(-0.55, 3.18, 0.18), (-0.32, 3.08, 0.14), (-0.62, 2.92, 0.13),
                       (0.04, 3.50, 0.18), (0.30, 3.30, 0.15), (0.20, 3.05, 0.13),
                       (0.72, 2.86, 0.16), (0.52, 2.60, 0.12), (-0.08, 2.58, 0.12)]:
        b.add_box((sz, sz * 0.85, 0.012), center=(cx, cy, -6.962))
    glb.add_mesh_node("WindowTrees", b, mat_tree)
    b = MeshBuilder()
    ring_r = 1.08
    seg_n = 28
    for i in range(seg_n):
        a = i / seg_n * math.pi * 2.0
        x = math.cos(a) * ring_r
        y = win_c[1] + math.sin(a) * ring_r
        b.add_box((2 * math.pi * ring_r / seg_n + 0.02, 0.12, 0.11),
                  center=(x, y, -6.94), rotation=(0, 0, a + math.pi / 2))
    # ступица (кольцо r≈0.18) и 8 коротких спиц от кольца к ступице (этап 8)
    hub_r = 0.18
    hub_n = 12
    for i in range(hub_n):
        a = i / hub_n * math.pi * 2.0
        b.add_box((2 * math.pi * hub_r / hub_n + 0.015, 0.07, 0.09),
                  center=(math.cos(a) * hub_r, win_c[1] + math.sin(a) * hub_r, -6.94),
                  rotation=(0, 0, a + math.pi / 2))
    spoke_len = ring_r - hub_r
    spoke_r = (ring_r + hub_r) * 0.5
    for i in range(8):
        ang = i * math.pi / 4.0
        b.add_box((spoke_len, 0.035, 0.05),
                  center=(math.cos(ang) * spoke_r, win_c[1] + math.sin(ang) * spoke_r, -6.945),
                  rotation=(0, 0, ang))
    glb.add_mesh_node("WindowFrame", b, mat_wood_dark)

    # ---- стол с книгой index ----
    table_z = 2.6
    b = MeshBuilder()
    add_solid(b, "Table", (2.4, 0.10, 1.2), (0.0, TABLE_TOP - 0.05, table_z), uv_scale=(0.42, 0.42))
    for dz in (-0.5, 0.5):
        add_solid(b, "Table", (2.12, 0.10, 0.08), (0.0, 0.58, table_z + dz), uv_scale=(0.42, 0.42))
    for dx in (-1.02, 1.02):
        add_solid(b, "Table", (0.08, 0.10, 0.92), (dx, 0.58, table_z), uv_scale=(0.42, 0.42))
    for dx in (-1.0, 1.0):
        for dz in (-0.45, 0.45):
            add_solid(b, "Table", (0.14, 0.60, 0.14), (dx, 0.30, table_z + dz), uv_scale=(0.42, 0.42))
    glb.add_mesh_node("Table", b, mat_planks)

    # ---- архив слева ----
    b = MeshBuilder()
    shelf_x = -4.72
    # боковины/полки архива
    for z in (-2.84, 4.74):
        add_solid(b, "Archive_Shelves", (0.42, 2.55, 0.08), (shelf_x, 1.275, z), uv_scale=(0.5, 0.5))
    for y in (0.12, 0.55, 0.95, 1.35, 1.75, 2.15, 2.52):
        add_solid(b, "Archive_Shelves", (0.42, 0.05, 7.58), (shelf_x, y, 0.95), uv_scale=(0.5, 0.5))
    add_solid(b, "Archive_Shelves", (0.05, 2.55, 7.6), (shelf_x - 0.19, 1.275, 0.95), uv_scale=(0.5, 0.5))
    for z in (-1.2, 0.4, 2.1, 3.4):
        add_solid(b, "Archive_Shelves", (0.40, 2.42, 0.045), (shelf_x, 1.3, z), uv_scale=(0.5, 0.5))
    # подставки-выступы под активными предметами слева (верх = PEDESTAL_TOP)
    for z in (1.6, -2.0):
        add_solid(b, "Archive_Shelves", (0.44, 0.44, 0.56), (-4.30, PEDESTAL_TOP - 0.025 - 0.22, z), uv_scale=(0.5, 0.5))
        add_solid(b, "Archive_Shelves", (0.48, 0.05, 0.60), (-4.30, PEDESTAL_TOP - 0.025, z), uv_scale=(0.5, 0.5))
    glb.add_mesh_node("Archive_Shelves", b, mat_wood_dark)

    # декоративные книги и свитки в архиве (не интерактивные)
    decor = {
        "leather": MeshBuilder(), "cream": MeshBuilder(), "red": MeshBuilder(),
        "green": MeshBuilder(), "gold": MeshBuilder(), "herb": MeshBuilder(), "dry": MeshBuilder(),
    }
    seed = 12345

    def rnd():
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        return seed / 4294967296.0

    shelf_tops = [0.145, 0.575, 0.975, 1.375, 1.775, 2.175, 2.545]
    for shelf_y in shelf_tops:
        z = -2.72
        while z < 4.62:
            w = 0.05 + rnd() * 0.06
            h = 0.22 + rnd() * 0.20
            if shelf_y > 2.4:
                h *= 0.65
            if z + w > 4.68:
                break
            if rnd() < 0.16:
                z += 0.12 + rnd() * 0.15
                continue
            matkey = rnd()
            key = "leather" if matkey < 0.42 else ("cream" if matkey < 0.72 else ("red" if matkey < 0.86 else "green"))
            depth = 0.20 + rnd() * 0.10
            tilt = (rnd() - 0.5) * 0.07  # лёгкий наклон книг ±2° (этап 8)
            decor[key].add_box((depth, h, w), center=(shelf_x - 0.02 + rnd() * 0.04, shelf_y + h / 2, z + w / 2),
                               uv_scale=(1.0, 1.0), rotation=(tilt, 0, 0))
            if key in ("leather", "red") and rnd() < 0.35:
                decor["gold"].add_box((0.01, 0.025, w * 0.7), center=(shelf_x + 0.065, shelf_y + h * 0.72, z + w / 2),
                                      rotation=(tilt, 0, 0))
            z += w + 0.005 + rnd() * 0.012

    # ---- правые полки: травы и хозяйство ----
    b = MeshBuilder()
    right_x = 4.72
    for z in (-4.74, 4.54):
        add_solid(b, "Right_Shelves", (0.42, 2.55, 0.08), (right_x, 1.275, z), uv_scale=(0.5, 0.5))
    for y in (0.12, 0.55, 0.95, 1.35, 1.75, 2.15, 2.52):
        add_solid(b, "Right_Shelves", (0.42, 0.05, 9.36), (right_x, y, -0.10), uv_scale=(0.5, 0.5))
    add_solid(b, "Right_Shelves", (0.05, 2.55, 9.4), (right_x + 0.19, 1.275, -0.10), uv_scale=(0.5, 0.5))
    for z in (-3.4, -1.8, 0.0, 1.9, 3.2):
        add_solid(b, "Right_Shelves", (0.40, 2.42, 0.045), (right_x, 1.3, z), uv_scale=(0.5, 0.5))
    # подставки под активные предметы справа (верх = PEDESTAL_TOP)
    for z in (3.8, -1.4, -4.0):
        add_solid(b, "Right_Shelves", (0.44, 0.44, 0.56), (4.30, PEDESTAL_TOP - 0.025 - 0.22, z), uv_scale=(0.5, 0.5))
        add_solid(b, "Right_Shelves", (0.48, 0.05, 0.60), (4.30, PEDESTAL_TOP - 0.025, z), uv_scale=(0.5, 0.5))
    # щит под лист мероприятий: тонкая плита на передней кромке стеллажа (x 4.45..4.51),
    # лист с доской висит впереди (этап 8: не пересекает полки)
    add_solid(b, "Right_Shelves", (0.06, 0.78, 0.60), (4.48, 1.55, 1.4), uv_scale=(0.5, 0.5))
    # стенд-реестр у входа (верх плиты = REGISTRY_TOP)
    add_solid(b, "Right_Shelves", (0.58, 0.96, 0.44), (1.9, 0.48, 5.05), uv_scale=(0.6, 0.6))
    add_solid(b, "Right_Shelves", (0.64, 0.07, 0.50), (1.9, REGISTRY_TOP - 0.035, 5.05), uv_scale=(0.6, 0.6))
    glb.add_mesh_node("Right_Shelves", b, mat_wood_dark)

    for shelf_y in shelf_tops:
        z = -4.62
        while z < 4.42:
            w = 0.05 + rnd() * 0.07
            h = 0.20 + rnd() * 0.24
            if z + w > 4.48:
                break
            if rnd() < 0.22:
                z += 0.12 + rnd() * 0.2
                continue
            matkey = rnd()
            key = "leather" if matkey < 0.25 else ("cream" if matkey < 0.55 else ("red" if matkey < 0.68 else "green"))
            depth = 0.18 + rnd() * 0.12
            tilt = (rnd() - 0.5) * 0.07  # лёгкий наклон книг ±2°
            decor[key].add_box((depth, h, w), center=(right_x + 0.02 + rnd() * 0.03, shelf_y + h / 2, z + w / 2),
                               uv_scale=(1.0, 1.0), rotation=(tilt, 0, 0))
            z += w + 0.006 + rnd() * 0.02

    # пучки трав и склянки/корзинки справа (декор)
    for zi, tx in [(-1.15, 4.58), (-1.35, 4.62), (-1.62, 4.56), (-1.85, 4.6), (-0.75, 4.6)]:
        length = 0.42 + rnd() * 0.2
        decor["herb" if rnd() < 0.6 else "dry"].add_box(
            (0.03 + rnd() * 0.02, length, 0.03), center=(tx, 1.95 - length / 2, zi),
            rotation=(rnd() * 0.16 - 0.08, 0, rnd() * 0.12 - 0.06))
    for zi in (-3.7, -2.9, -2.1, 0.4, 1.0, 2.6, 3.4):
        matkey = rnd()
        key = "gold" if matkey < 0.25 else ("red" if matkey < 0.5 else "cream")
        w = 0.12 + rnd() * 0.10
        h = 0.16 + rnd() * 0.16
        decor[key].add_box((w, h, w), center=(4.55 + rnd() * 0.12, 0.60 + h / 2, zi), uv_scale=(1.0, 1.0))

    # ---- алтарь, лёд-лотос, боковые подиумы ----
    b = MeshBuilder()
    add_solid(b, "Altar", (4.6, 0.18, 1.8), (0.0, 0.09, -6.05), uv_scale=(0.5, 0.5))
    add_solid(b, "Altar", (3.6, 0.18, 1.3), (0.0, 0.27, -6.15), uv_scale=(0.5, 0.5))
    add_solid(b, "Altar", (2.0, 0.66, 0.86), (0.0, 0.69, -6.15), uv_scale=(0.5, 0.5))
    add_solid(b, "Altar", (2.2, 0.08, 0.98), (0.0, 1.05, -6.15), uv_scale=(0.5, 0.5))
    # подиумы под книги/свитки по сторонам (верх = PODIUM_TOP)
    for x in (-2.0, 2.0):
        add_solid(b, "Altar", (0.78, 0.93, 0.58), (x, PODIUM_TOP - 0.465, -5.6), uv_scale=(0.5, 0.5))
    # низкий лектерн под свиток молитв (верх = LECTERN_TOP)
    add_solid(b, "Altar", (0.78, 0.48, 0.46), (0.0, 0.24, -5.6), uv_scale=(0.5, 0.5))
    add_solid(b, "Altar", (0.86, 0.06, 0.52), (0.0, LECTERN_TOP - 0.03, -5.6), uv_scale=(0.5, 0.5))
    glb.add_mesh_node("Altar", b, mat_wood_dark)

    # каменное основание лотоса и сам лотос (3 кольца лепестков)
    lotus_base = (0.0, 1.09, -6.18)
    b = MeshBuilder()
    add_solid(b, "LotusBase", (0.52, 0.10, 0.52), (0.0, 1.14, -6.18), uv_scale=(0.6, 0.6))
    glb.add_mesh_node("LotusBase", b, mat_stone)

    outer_b, inner_b, core_b = MeshBuilder(), MeshBuilder(), MeshBuilder()
    for i in range(10):
        ang = i / 10 * math.pi * 2.0
        outer_b.add_petal(ang, 0.14, 0.60 + (i % 2) * 0.04, 0.02, 0.22, 0.32, 0.135)
    for i in range(9):
        ang = (i + 0.5) / 9 * math.pi * 2.0
        inner_b.add_petal(ang, 0.09, 0.44, 0.10, 0.32, 0.48, 0.115)
    for i in range(7):
        ang = (i + 0.25) / 7 * math.pi * 2.0
        inner_b.add_petal(ang, 0.05, 0.27, 0.18, 0.40, 0.58, 0.09)
    core_b.add_box((0.12, 0.18, 0.12), center=(0.0, 0.52, 0.0), rotation=(0.0, math.pi / 4, 0.0))
    o_idx = glb.add_mesh_node("LotusOuter", outer_b, mat_lotus_outer, translation=lotus_base, is_root=False)
    i_idx = glb.add_mesh_node("LotusInner", inner_b, mat_lotus_inner, translation=lotus_base, is_root=False)
    c_idx = glb.add_mesh_node("LotusCore", core_b, mat_lotus_core, translation=lotus_base, is_root=False)
    lotus_group = glb.add_node("IceLotus", children=[o_idx, i_idx, c_idx])
    glb.root(lotus_group)
    light_lotus = glb.add_node("LIGHT_lotus", translation=(0.0, 1.55, -6.18), extras={"kind": "cool"})
    glb.root(light_lotus)

    # ---- декоративные книги/узел ----
    decor_mats = {
        "leather": mat_decor_leather, "cream": mat_decor_cream, "red": mat_decor_red,
        "green": mat_decor_green, "gold": mat_gold, "herb": mat_herb, "dry": mat_dry,
    }
    decor_children = []
    for key, builder in decor.items():
        if not builder.pos:
            continue
        idx = glb.add_mesh_node("Decor_" + key, builder, decor_mats[key], is_root=False)
        decor_children.append(idx)
    decor_group = glb.add_node("Decor", children=decor_children)
    glb.root(decor_group)

    # ---- контактные тени (этап 8): мягкие «кляксы» на 1–2 мм над полом/опорами ----
    blob_b = MeshBuilder()

    def add_blob(cx, cz, y, sx, sz):
        hx, hz = sx / 2.0, sz / 2.0
        blob_b.add_quad((cx - hx, y, cz + hz), (cx + hx, y, cz + hz),
                        (cx + hx, y, cz - hz), (cx - hx, y, cz - hz), n=(0.0, 1.0, 0.0))

    for lan in LANTERNS:
        add_blob(lan["pos"][0], lan["pos"][2], 0.004, 0.80, 0.80)
    add_blob(0.0, 2.6, 0.004, 3.1, 1.8)            # стол
    add_blob(1.9, 5.05, 0.004, 1.0, 0.86)          # стенд-реестр
    add_blob(0.0, -5.95, 0.004, 5.2, 2.2)          # основание алтаря
    # на опорах — под активными предметами
    for px, pz in ((-4.30, 1.6), (-4.30, -2.0), (4.30, 3.8), (4.30, -1.4), (4.30, -4.0)):
        add_blob(px, pz, PEDESTAL_TOP + 0.0012, 0.50, 0.62)
    for px in (-2.0, 2.0):
        add_blob(px, -5.6, PODIUM_TOP + 0.0012, 0.84, 0.62)
    add_blob(0.0, -5.6, LECTERN_TOP + 0.0012, 0.92, 0.58)
    add_blob(0.0, 2.6, TABLE_TOP + 0.0012, 0.76, 0.92)
    add_blob(1.9, 5.05, REGISTRY_TOP + 0.0012, 0.82, 0.58)
    glb.add_mesh_node("ShadowBlobs", blob_b, mat_blob)

    # ---- скрытые прокси коллизий COL_* ----
    add_collider_proxies(glb)

    out = os.path.join(TEMPLE_OUT, "room.glb")
    glb.write(out)
    return out


def build_props(cache_dir):
    glb = GLB()
    raw = load_raw_textures(cache_dir)
    img = add_images_to(glb, raw, ["planks_diff", "paper", "leather", "label", "seal", "em_lantern"])
    tex_paper = glb.add_texture(img["paper"], "REPEAT", "paper")
    tex_leather = glb.add_texture(img["leather"], "REPEAT", "leather")
    tex_label = glb.add_texture(img["label"], "CLAMP_TO_EDGE", "label")
    tex_seal = glb.add_texture(img["seal"], "CLAMP_TO_EDGE", "seal")
    tex_wood = glb.add_texture(img["planks_diff"], "REPEAT", "planks_diff")
    tex_em_lantern = glb.add_texture(img["em_lantern"], "CLAMP_TO_EDGE", "em_lantern")

    mat_paper = glb.add_material("book_pages", base_color=[1.0, 1.0, 1.0], roughness=0.92, metallic=0.0,
                                 base_color_tex=tex_paper)
    mat_scroll = glb.add_material("scroll_paper", base_color=[1.0, 0.98, 0.93], roughness=0.9, metallic=0.0,
                                  base_color_tex=tex_paper)
    mat_leather = glb.add_material("book_leather", base_color=[0.85, 0.8, 0.78], roughness=0.58, metallic=0.0,
                                   base_color_tex=tex_leather)
    mat_dark = glb.add_material("book_dark", base_color=color("#2c2024"), roughness=0.55, metallic=0.0)
    mat_white = glb.add_material("book_white", base_color=color("#ece5d8"), roughness=0.55, metallic=0.0)
    mat_green = glb.add_material("book_green", base_color=color("#385443"), roughness=0.62, metallic=0.0)
    mat_redcover = glb.add_material("book_red", base_color=color("#8c2b36"), roughness=0.55, metallic=0.0)
    mat_gold = glb.add_material("book_gold", base_color=color("#FFBD74"), roughness=0.35, metallic=0.45)
    # Тёплые акценты активных предметов (этап 8): лента, этикетка и печать чуть светятся.
    mat_red = glb.add_material("book_ribbon", base_color=color("#922D39"), roughness=0.55, metallic=0.0,
                               emissive=color("#FFBD74", 0.10))
    mat_green_ribbon = glb.add_material("herb_ribbon", base_color=color("#4f8f5a"), roughness=0.6, metallic=0.0)
    mat_label = glb.add_material("book_label", base_color=[1.0, 1.0, 1.0], roughness=0.55, metallic=0.0,
                                 base_color_tex=tex_label, emissive=color("#FFBD74", 0.30))
    mat_seal = glb.add_material("book_seal", base_color=[1.0, 1.0, 1.0], roughness=0.5, metallic=0.0,
                                base_color_tex=tex_seal, emissive=color("#FFBD74", 0.25))
    mat_wood = glb.add_material("lantern_wood", base_color=color("#51342C"), roughness=0.78, metallic=0.0)
    mat_wood_tex = glb.add_material("item_wood", base_color=[0.82, 0.76, 0.72], roughness=0.8, metallic=0.0,
                                    base_color_tex=tex_wood)
    # Бумага андона: тёплый градиент к центру панели (emissiveTexture; яркость/тинт — в main.js).
    mat_lantern_paper = glb.add_material("lantern_paper", base_color=color("#F0E2C5"), roughness=0.86, metallic=0.0,
                                         base_color_tex=tex_paper, emissive=[1.0, 1.0, 1.0],
                                         emissive_tex=tex_em_lantern, double_sided=True)

    def add_children_nodes(slug, pos, builders, names=None, anchor=True, extras=None):
        """builders: dict node-name -> (MeshBuilder, material_idx)."""
        children = []
        for name, (builder, mat) in builders.items():
            if not builder.pos:
                continue
            idx = glb.add_mesh_node(name, builder, mat, is_root=False)
            children.append(idx)
        if anchor:
            anchor_name = "DOC_" + slug
            a_idx = glb.add_node(anchor_name, extras=extras or {"slug": slug})
            children.append(a_idx)
        root = glb.add_node("Item_" + slug, translation=pos, children=children)
        glb.root(root)
        return root

    def add_closed_book(slug, pos, cover_mat, cover_color, pages_mat, trim_mat, accent_mat=None,
                        w=0.40, h=0.13, d=0.52, ribbon_mat=None, seal_mat=None, emboss_mat=None):
        """Закрытая книга. Верхняя крышка `Cover_<slug>` — отдельный узел с pivot на
        корешке (как `Cover` у index), поэтому её можно открыть анимацией осмотра
        (этап 5); `Trim/Label/Seal_<slug>` — её дети. `BackCover_<slug>` — нижняя
        крышка + корешок, `SpineBands_<slug>` — бинты корешка, `Pages_<slug>` — блок."""
        t = 0.018
        # неподвижная часть: нижняя крышка + корешок
        b_back = MeshBuilder()
        b_back.add_box((w, t, d), center=(0.0, -h / 2 + t / 2, 0.0), uv_scale=(2.0, 2.0))
        b_back.add_box((0.024, h, d), center=(-w / 2 + 0.012, 0.0, 0.0), uv_scale=(2.0, 2.0))
        back_idx = glb.add_mesh_node("BackCover_" + slug, b_back, cover_mat, is_root=False)
        # корешковые бинты (остаются на корешке)
        b_bands = MeshBuilder()
        for z in (-d * 0.3, 0.0, d * 0.3):
            b_bands.add_box((0.03, 0.04, 0.022), center=(-w / 2, h / 2 + 0.001, z))
        bands_idx = glb.add_mesh_node("SpineBands_" + slug, b_bands, trim_mat, is_root=False)
        # блок страниц
        b_pages = MeshBuilder()
        b_pages.add_box((w - 0.04, h - 2 * t, d - 0.035), center=(0.012, 0.0, 0.0), uv_scale=(2.0, 2.0))
        pages_idx = glb.add_mesh_node("Pages_" + slug, b_pages, pages_mat, is_root=False)
        # верхняя крышка: pivot (-w/2, h/2 - t, 0), локальные координаты от pivot
        pivot = (-w / 2, h / 2 - t, 0.0)
        b_cover = MeshBuilder()
        b_cover.add_box((w, t, d), center=(w / 2, t / 2, 0.0), uv_scale=(2.0, 2.0))
        cover_idx = glb.add_mesh_node("Cover_" + slug, b_cover, cover_mat,
                                      translation=pivot, is_root=False)
        cover_children = []
        b_trim = MeshBuilder()
        b_trim.add_box((0.008, 0.003, d - 0.07), center=(w - 0.025, t + 0.0015, 0.0))
        b_trim.add_box((0.008, 0.003, d - 0.07), center=(0.035, t + 0.0015, 0.0))
        b_trim.add_box((w - 0.09, 0.003, 0.008), center=(w / 2 + 0.006, t + 0.0015, d / 2 - 0.035))
        b_trim.add_box((w - 0.09, 0.003, 0.008), center=(w / 2 + 0.006, t + 0.0015, -d / 2 + 0.035))
        cover_children.append(glb.add_mesh_node("Trim_" + slug, b_trim, trim_mat, is_root=False))
        if emboss_mat is not None:
            b_label = MeshBuilder()
            b_label.add_box((0.13, 0.004, 0.18), center=(w / 2 + 0.02, t + 0.0025, -d * 0.08), unit_uv=True)
            cover_children.append(glb.add_mesh_node("Label_" + slug, b_label, emboss_mat, is_root=False))
        if seal_mat is not None:
            b_seal = MeshBuilder()
            b_seal.add_box((0.085, 0.005, 0.085), center=(w - 0.10, t + 0.003, d / 2 - 0.10), unit_uv=True)
            cover_children.append(glb.add_mesh_node("Seal_" + slug, b_seal, seal_mat, is_root=False))
        glb.nodes[cover_idx]["children"] = cover_children
        children = [back_idx, bands_idx, pages_idx, cover_idx]
        if ribbon_mat is not None:
            b_ribbon = MeshBuilder()
            b_ribbon.add_box((0.018, 0.004, 0.18), center=(0.10, -0.01, d / 2 + 0.06))
            b_ribbon.add_box((0.018, 0.085, 0.004), center=(0.10, -0.05, d / 2 + 0.15))
            children.append(glb.add_mesh_node("Ribbon_" + slug, b_ribbon, ribbon_mat, is_root=False))
        anchor_idx = glb.add_node("DOC_" + slug, extras={"slug": slug})
        children.append(anchor_idx)
        root = glb.add_node("Item_" + slug, translation=pos, children=children)
        glb.root(root)
        return root

    def add_roll(name, ends_name, center, bar_size, cap_size, cap_centers):
        """Валик свитка: узел с translation=center; наконечники `EndsTop/Bottom_*` —
        дети, движутся вместе с валиком при разворачивании."""
        b = MeshBuilder()
        b.add_box(bar_size, center=(0.0, 0.0, 0.0))
        roll_idx = glb.add_mesh_node(name, b, mat_wood, translation=center, is_root=False)
        b = MeshBuilder()
        for cc in cap_centers:
            b.add_box(cap_size, center=cc)
        cap_idx = glb.add_mesh_node(ends_name, b, mat_gold, is_root=False)
        glb.nodes[roll_idx]["children"] = [cap_idx]
        return roll_idx

    def add_paper_node(paper_name, paper_builder, child_builders):
        """Полотно свитка (pivot в центре, масштабируется при разворачивании);
        печать/эмблемы/лента — дети, масштабируются вместе с полотном."""
        p_idx = glb.add_mesh_node(paper_name, paper_builder, mat_scroll, is_root=False)
        kids = []
        for cname, cb, cmat in child_builders:
            kids.append(glb.add_mesh_node(cname, cb, cmat, is_root=False))
        if kids:
            glb.nodes[p_idx]["children"] = kids
        return p_idx

    # ---- index: детальная книга на столе (Cover/Pages, pivot на корешке) ----
    book_pos = tuple(ITEM_POS["index"])
    b = MeshBuilder()
    b.add_box((0.46, 0.018, 0.64), center=(0.0, 0.009, 0.0), uv_scale=(2.0, 2.0))
    back_idx = glb.add_mesh_node("BackCover", b, mat_leather, is_root=False)
    b = MeshBuilder()
    b.add_box((0.026, 0.132, 0.64), center=(-0.236, 0.066, 0.0), uv_scale=(2.0, 2.0))
    spine_idx = glb.add_mesh_node("Spine", b, mat_leather, is_root=False)
    b = MeshBuilder()
    for y in (0.028, 0.066, 0.104):
        b.add_box((0.03, 0.016, 0.652), center=(-0.238, y, 0.0), uv_scale=(2.0, 2.0))
    bands_idx = glb.add_mesh_node("SpineBands", b, mat_gold, is_root=False)
    b = MeshBuilder()
    layers = 10
    layer_h = 0.095 / layers
    for i in range(layers):
        offx = (((i * 37) % 5) - 2) * 0.0016
        offz = (((i * 53) % 7) - 3) * 0.0015
        sx = 0.414 + (((i * 19) % 5) - 2) * 0.0015
        sz = 0.592 + (((i * 29) % 5) - 2) * 0.0015
        cy = 0.018 + layer_h * (i + 0.5)
        b.add_box((sx, layer_h * 0.94, sz), center=(0.006 + offx, cy, offz), uv_scale=(2.0, 2.0))
    pages_idx = glb.add_mesh_node("Pages", b, mat_paper, is_root=False)
    cover_pivot = (-0.23, 0.114, 0.0)
    b = MeshBuilder()
    b.add_box((0.46, 0.018, 0.64), center=(0.23, 0.009, 0.0), uv_scale=(2.0, 2.0))
    cover_idx = glb.add_mesh_node("Cover", b, mat_leather, translation=cover_pivot, is_root=False)
    b = MeshBuilder()
    b.add_box((0.008, 0.003, 0.58), center=(0.028, 0.0195, 0.0))
    b.add_box((0.008, 0.003, 0.58), center=(0.432, 0.0195, 0.0))
    b.add_box((0.396, 0.003, 0.008), center=(0.23, 0.0195, -0.288))
    b.add_box((0.396, 0.003, 0.008), center=(0.23, 0.0195, 0.288))
    trim_idx = glb.add_mesh_node("CoverTrim", b, mat_gold, is_root=False)
    b = MeshBuilder()
    b.add_box((0.14, 0.004, 0.21), center=(0.24, 0.0205, -0.055), unit_uv=True)
    label_idx = glb.add_mesh_node("CoverLabel", b, mat_label, is_root=False)
    b = MeshBuilder()
    b.add_box((0.07, 0.004, 0.07), center=(0.38, 0.0205, 0.21), unit_uv=True)
    seal_idx = glb.add_mesh_node("CoverSeal", b, mat_seal, is_root=False)
    glb.nodes[cover_idx]["children"] = [trim_idx, label_idx, seal_idx]
    b = MeshBuilder()
    b.add_box((0.018, 0.004, 0.24), center=(0.08, 0.113, 0.34))
    b.add_box((0.018, 0.075, 0.004), center=(0.08, 0.075, 0.46))
    ribbon_idx = glb.add_mesh_node("Ribbon", b, mat_red, is_root=False)
    anchor_idx = glb.add_node("DOC_index", translation=(0.0, 0.15, 0.0), extras={"slug": "index"})
    book_root = glb.add_node("Item_index", translation=book_pos,
                             children=[back_idx, spine_idx, bands_idx, pages_idx, cover_idx, ribbon_idx, anchor_idx])
    glb.root(book_root)

    # ---- ierarhiya: настенный свиток (YZ-плоскость, лицом на +X) ----
    # Этап 8: полотно вынесено на 6 см вперёд (+X), чтобы не врезаться в стеллаж (x ≤ -4.51).
    ix = 0.06
    b_paper = MeshBuilder()
    b_paper.add_box((0.014, 1.25, 0.58), center=(ix, 0.0, 0.0), uv_scale=(1.5, 1.5))
    b_seal = MeshBuilder()
    b_seal.add_box((0.008, 0.12, 0.12), center=(ix + 0.012, -0.18, 0.10), unit_uv=True)
    paper_idx = add_paper_node("Paper_ierarhiya", b_paper, [("Seal_ierarhiya", b_seal, mat_seal)])
    roll_top = add_roll("RollTop_ierarhiya", "EndsTop_ierarhiya", (ix, 0.66, 0.0),
                        (0.055, 0.075, 0.70), (0.065, 0.085, 0.035),
                        [(0.0, 0.0, -0.37), (0.0, 0.0, 0.37)])
    roll_bottom = add_roll("RollBottom_ierarhiya", "EndsBottom_ierarhiya", (ix, -0.66, 0.0),
                           (0.055, 0.075, 0.70), (0.065, 0.085, 0.035),
                           [(0.0, 0.0, -0.37), (0.0, 0.0, 0.37)])
    anchor_idx = glb.add_node("DOC_ierarhiya", extras={"slug": "ierarhiya"})
    root = glb.add_node("Item_ierarhiya", translation=tuple(ITEM_POS["ierarhiya"]),
                        children=[paper_idx, roll_top, roll_bottom, anchor_idx])
    glb.root(root)

    # ---- shramy: тёмный том с печатями ----
    add_closed_book("shramy", tuple(ITEM_POS["shramy"]), mat_dark, None, mat_paper, mat_gold,
                    w=0.42, h=0.13, d=0.54, ribbon_mat=mat_red, seal_mat=mat_seal)

    # ---- lotosy: книга с белым тиснением ----
    add_closed_book("lotosy", tuple(ITEM_POS["lotosy"]), mat_white, None, mat_paper, mat_gold,
                    w=0.42, h=0.13, d=0.54, emboss_mat=mat_label)

    # ---- blagosloveniya: храмовый свиток на подиуме (лежит плашмя, валики вдоль X) ----
    b_paper = MeshBuilder()
    b_paper.add_box((0.62, 0.014, 0.40), center=(0.0, 0.0, 0.0), uv_scale=(1.5, 1.5))
    b_ribbon = MeshBuilder()
    b_ribbon.add_box((0.10, 0.004, 0.40), center=(0.0, 0.009, 0.0))
    b_ribbon.add_box((0.012, 0.02, 0.60), center=(0.18, 0.008, 0.0))
    b_seal = MeshBuilder()
    b_seal.add_box((0.085, 0.008, 0.085), center=(0.24, 0.011, -0.10), unit_uv=True)
    paper_idx = add_paper_node("Paper_blagosloveniya", b_paper,
                               [("Ribbon_blagosloveniya", b_ribbon, mat_red),
                                ("Seal_blagosloveniya", b_seal, mat_seal)])
    roll_top = add_roll("RollTop_blagosloveniya", "EndsTop_blagosloveniya", (0.0, 0.018, 0.225),
                        (0.70, 0.058, 0.058), (0.04, 0.068, 0.068),
                        [(-0.36, 0.0, 0.0), (0.36, 0.0, 0.0)])
    roll_bottom = add_roll("RollBottom_blagosloveniya", "EndsBottom_blagosloveniya", (0.0, 0.018, -0.225),
                           (0.70, 0.058, 0.058), (0.04, 0.068, 0.068),
                           [(-0.36, 0.0, 0.0), (0.36, 0.0, 0.0)])
    anchor_idx = glb.add_node("DOC_blagosloveniya", extras={"slug": "blagosloveniya"})
    root = glb.add_node("Item_blagosloveniya", translation=tuple(ITEM_POS["blagosloveniya"]),
                        children=[paper_idx, roll_top, roll_bottom, anchor_idx])
    glb.root(root)

    # ---- zhalovaniya: счётная книга ----
    add_closed_book("zhalovaniya", tuple(ITEM_POS["zhalovaniya"]), mat_leather, None, mat_paper, mat_gold,
                    w=0.40, h=0.13, d=0.52, ribbon_mat=mat_red, seal_mat=mat_label)

    # ---- meropriyatiya: лист на доске (лицом на -X) ----
    # Этап 8: доска прижата к тонкому щиту (x=4.45) впереди стеллажей, без пересечений.
    b_board, b_sheet, b_seals = MeshBuilder(), MeshBuilder(), MeshBuilder()
    b_board.add_box((0.04, 0.72, 0.52), center=(-0.07, 0.0, 0.0), uv_scale=(1.5, 1.5))
    b_sheet.add_box((0.008, 0.56, 0.38), center=(-0.094, 0.0, 0.0), uv_scale=(1.2, 1.2))
    for dy in (-0.21, 0.21):
        for dz in (-0.14, 0.14):
            b_seals.add_box((0.006, 0.055, 0.055), center=(-0.101, dy, dz), unit_uv=True)
    add_children_nodes("meropriyatiya", tuple(ITEM_POS["meropriyatiya"]), {
        "Board_meropriyatiya": (b_board, mat_wood_tex),
        "Sheet_meropriyatiya": (b_sheet, mat_scroll),
        "Seals_meropriyatiya": (b_seals, mat_seal),
    })

    # ---- travy: гербарий с зелёной лентой ----
    add_closed_book("travy", tuple(ITEM_POS["travy"]), mat_green, None, mat_paper, mat_green_ribbon,
                    w=0.40, h=0.13, d=0.52, ribbon_mat=mat_green_ribbon, emboss_mat=mat_label)

    # ---- molitvy: свиток у алтаря (имена Paper, RollTop, RollBottom — без суффикса) ----
    b_paper = MeshBuilder()
    b_paper.add_box((0.60, 0.56, 0.014), center=(0.0, 0.0, 0.0), uv_scale=(1.5, 1.5))
    b_seal = MeshBuilder()
    b_seal.add_box((0.09, 0.09, 0.008), center=(0.0, -0.15, 0.012), unit_uv=True)
    paper_idx = add_paper_node("Paper", b_paper, [("Seal_molitvy", b_seal, mat_seal)])
    roll_top = add_roll("RollTop", "EndsTop_molitvy", (0.0, 0.315, 0.0),
                        (0.68, 0.065, 0.065), (0.04, 0.075, 0.075),
                        [(-0.36, 0.0, 0.0), (0.36, 0.0, 0.0)])
    roll_bottom = add_roll("RollBottom", "EndsBottom_molitvy", (0.0, -0.315, 0.0),
                           (0.68, 0.065, 0.065), (0.04, 0.075, 0.075),
                           [(-0.36, 0.0, 0.0), (0.36, 0.0, 0.0)])
    anchor_idx = glb.add_node("DOC_molitvy", extras={"slug": "molitvy"})
    root = glb.add_node("Item_molitvy", translation=tuple(ITEM_POS["molitvy"]),
                        children=[paper_idx, roll_top, roll_bottom, anchor_idx])
    glb.root(root)

    # ---- magiya-krovi: запечатанный красный том ----
    add_closed_book("magiya-krovi", tuple(ITEM_POS["magiya-krovi"]), mat_redcover, None, mat_paper, mat_gold,
                    w=0.42, h=0.14, d=0.54, ribbon_mat=mat_red, seal_mat=mat_seal)

    # ---- otnosheniya: свиток с эмблемами (лицом на -X) ----
    b_paper = MeshBuilder()
    b_paper.add_box((0.014, 0.66, 0.56), center=(0.0, 0.0, 0.0), uv_scale=(1.5, 1.5))
    b_emb = MeshBuilder()
    for dy, dz in [(-0.14, -0.14), (-0.14, 0.14), (0.14, -0.14), (0.14, 0.14)]:
        b_emb.add_box((0.008, 0.09, 0.09), center=(-0.012, dy, dz), unit_uv=True)
    b_center = MeshBuilder()
    b_center.add_box((0.008, 0.07, 0.07), center=(-0.012, 0.0, 0.0))
    paper_idx = add_paper_node("Paper_otnosheniya", b_paper,
                               [("Emblems_otnosheniya", b_emb, mat_seal),
                                ("Center_otnosheniya", b_center, mat_green_ribbon)])
    roll_top = add_roll("RollTop_otnosheniya", "EndsTop_otnosheniya", (0.0, 0.36, 0.0),
                        (0.055, 0.075, 0.68), (0.065, 0.085, 0.035),
                        [(0.0, 0.0, -0.36), (0.0, 0.0, 0.36)])
    roll_bottom = add_roll("RollBottom_otnosheniya", "EndsBottom_otnosheniya", (0.0, -0.36, 0.0),
                           (0.055, 0.075, 0.68), (0.065, 0.085, 0.035),
                           [(0.0, 0.0, -0.36), (0.0, 0.0, 0.36)])
    anchor_idx = glb.add_node("DOC_otnosheniya", extras={"slug": "otnosheniya"})
    root = glb.add_node("Item_otnosheniya", translation=tuple(ITEM_POS["otnosheniya"]),
                        children=[paper_idx, roll_top, roll_bottom, anchor_idx])
    glb.root(root)

    # ---- реестр у входа ----
    b_cover, b_pages, b_gold = MeshBuilder(), MeshBuilder(), MeshBuilder()
    b_cover.add_box((0.72, 0.03, 0.50), center=(0.0, -0.025, 0.0))
    b_cover.add_box((0.06, 0.04, 0.50), center=(0.0, 0.0, 0.0))
    for sx in (-1, 1):
        b_pages.add_box((0.31, 0.014, 0.44), center=(sx * 0.165, 0.008, 0.0),
                        rotation=(0, 0, sx * 0.08), uv_scale=(1.5, 1.5))
    for sx in (-1, 1):
        b_gold.add_box((0.012, 0.008, 0.44), center=(sx * 0.325, 0.014, 0.0))
    reg_children = []
    for name, builder, mat in [
        ("RegistryCover", b_cover, mat_dark),
        ("RegistryPages", b_pages, mat_paper),
        ("RegistryTrim", b_gold, mat_gold),
    ]:
        reg_children.append(glb.add_mesh_node(name, builder, mat, is_root=False))
    reg_children.append(glb.add_node("DOC_registry", extras={"slug": "registry"}))
    reg_root = glb.add_node("Item_registry", translation=REGISTRY["object"], children=reg_children)
    glb.root(reg_root)

    # ---- фонари андон ----
    for li, lan in enumerate(LANTERNS, start=1):
        b = MeshBuilder()
        b.add_box((0.46, 0.05, 0.46), center=(0.0, 0.025, 0.0), uv_scale=(2.0, 2.0))
        for dx in (-0.205, 0.205):
            for dz in (-0.205, 0.205):
                b.add_box((0.035, 0.95, 0.035), center=(dx, 0.525, dz), uv_scale=(2.0, 2.0))
        b.add_box((0.46, 0.04, 0.46), center=(0.0, 1.02, 0.0), uv_scale=(2.0, 2.0))
        b.add_box((0.52, 0.03, 0.52), center=(0.0, 1.055, 0.0), uv_scale=(2.0, 2.0))
        for y in (0.17, 0.55, 0.90):
            b.add_box((0.40, 0.025, 0.025), center=(0.0, y, 0.19))
            b.add_box((0.40, 0.025, 0.025), center=(0.0, y, -0.19))
            b.add_box((0.025, 0.025, 0.40), center=(0.19, y, 0.0))
            b.add_box((0.025, 0.025, 0.40), center=(-0.19, y, 0.0))
        frame_idx = glb.add_mesh_node("LanternFrame_" + str(li), b, mat_wood_tex, is_root=False)
        b = MeshBuilder()
        # unit_uv: градиент бумаги андона (emissiveTexture) ровно по каждой панели
        b.add_box((0.36, 0.80, 0.012), center=(0.0, 0.55, 0.187), unit_uv=True)
        b.add_box((0.36, 0.80, 0.012), center=(0.0, 0.55, -0.187), unit_uv=True)
        b.add_box((0.012, 0.80, 0.36), center=(0.187, 0.55, 0.0), unit_uv=True)
        b.add_box((0.012, 0.80, 0.36), center=(-0.187, 0.55, 0.0), unit_uv=True)
        paper_idx = glb.add_mesh_node("LanternPaper_" + str(li), b, mat_lantern_paper, is_root=False)
        # Этап 8: источник перенесён в верхнюю крышку (0.187 м → ~0.65 м до бумаги),
        # intensity снижена в main.js (6.2 → 2.4): бумага больше не выжигается в белый.
        light_idx = glb.add_node(lan["anchor"], translation=(0.0, 1.18, 0.0), extras={"kind": "warm"})
        root = glb.add_node(lan["name"], translation=lan["pos"], children=[frame_idx, paper_idx, light_idx])
        glb.root(root)

    out = os.path.join(TEMPLE_OUT, "props.glb")
    glb.write(out)
    return out


def load_titles():
    titles = {}
    pages_path = os.path.join(REPO, "content", "pages.json")
    if os.path.isfile(pages_path):
        try:
            data = json.load(open(pages_path, encoding="utf-8"))
            for p in data.get("pages", []):
                titles[p["slug"]] = p.get("nav") or p.get("title") or p["slug"]
        except Exception:
            pass
    return titles


def write_manifest():
    titles = load_titles()
    docs = []
    for slug, item_node, obj, approach, kind in ITEMS:
        docs.append({
            "slug": slug,
            "title": titles.get(slug, slug),
            "anchor": "DOC_" + slug,
            "itemNode": item_node,
            "object": obj,
            "approach": approach,
            "kind": kind,
        })
    manifest = {
        "version": 1,
        "room": {"size": [ROOM_W, ROOM_H, ROOM_D], "floorY": 0.0, "northZ": -7.0},
        "start": CAMERA_START,
        "fov": FOV,
        "frames": FRAMES,
        "documents": docs,
        "registry": REGISTRY,
        "lanterns": LANTERNS,
        "colliders": COLLIDERS,
        "window": {"center": [0.0, 2.9, -6.98], "radius": 1.05},
        "playerRadius": 0.28,
        "music": {
            "file": "music.mp3",
            "title": "Eastern Thought",
            "author": "Kevin MacLeod (incompetech.com)",
            "source": "https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100682",
            "license": "CC BY 4.0",
            "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
            "changes": "Оригинальный MP3 без изменений; воспроизведение в цикле (loop), громкость 15%",
        },
        "limits": {"calls": 150, "triangles": 250000, "entryBytes": 12 * 1024 * 1024},
    }
    path = os.path.join(TEMPLE_OUT, "manifest.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", os.path.relpath(path, REPO))
    return manifest


def write_credits():
    credits = {
        "models": [
            {
                "file": "room.glb, props.glb",
                "title": "Процедурные архитектура, алтарь, лёд-лотос, реквизит, 11 документов, реестр и фонари",
                "author": "Yamigiri project",
                "source": "tools/temple/build_scene.py",
                "license": "CC0 / собственная работа проекта",
                "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
                "changes": "Сгенерировано скриптом; текстуры Poly Haven встроены в GLB",
            }
        ],
        "textures": [
            {
                "file": "room.glb (floor_wood)",
                "title": "Old Wooden Floor 02",
                "author": "Poly Haven",
                "source": "https://polyhaven.com/a/old_wooden_floor_02",
                "license": "CC0",
                "licenseUrl": "https://polyhaven.com/license",
                "changes": "1K diffuse/normal GL, roughness упакована в PNG для glTF",
            },
            {
                "file": "room.glb (table_planks), props.glb (item_wood)",
                "title": "Old Planks 02",
                "author": "Poly Haven",
                "source": "https://polyhaven.com/a/old_planks_02",
                "license": "CC0",
                "licenseUrl": "https://polyhaven.com/license",
                "changes": "1K diffuse/normal GL, roughness упакована в PNG для glTF; лёгкая тонировка",
            },
        ],
        "audio": [
            {
                "file": "content/temple/music.mp3",
                "title": "Eastern Thought",
                "author": "Kevin MacLeod (incompetech.com)",
                "source": "https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100682",
                "license": "CC BY 4.0",
                "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
                "changes": "Оригинальный MP3 с incompetech.com без изменений; воспроизведение в цикле (loop), громкость 15%",
            }
        ],
        "libraries": [
            {
                "file": "content/temple/vendor/",
                "title": "three.js 0.187.0",
                "author": "three.js authors",
                "source": "https://threejs.org/",
                "license": "MIT",
                "licenseUrl": "content/temple/vendor/LICENSE",
                "changes": "Только необходимые файлы: three.module.js, three.core.js, GLTFLoader, BufferGeometryUtils, SkeletonUtils",
            }
        ],
    }
    path = os.path.join(TEMPLE_OUT, "credits.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(credits, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", os.path.relpath(path, REPO))


# ------------------------------------------------------------- проверка ---
def read_glb_json(path):
    data = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", data[:12])
    if magic != 0x46546C67 or ver != 2 or total != len(data):
        raise RuntimeError("bad GLB header " + path)
    off = 12
    jl, jt = struct.unpack("<II", data[off:off + 8])
    off += 8
    if jt != 0x4E4F534A:
        raise RuntimeError("bad JSON chunk")
    gltf = json.loads(data[off:off + jl])
    off += jl
    bl, bt = struct.unpack("<II", data[off:off + 8])
    off += 8
    if bt != 0x004E4942 or off + bl != len(data):
        raise RuntimeError("bad BIN chunk")
    bin_data = data[off:off + bl]
    return gltf, bin_data


def world_positions(gltf):
    nodes = gltf["nodes"]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    out = {}
    for i, n in enumerate(nodes):
        x = y = z = 0.0
        cur = i
        while cur is not None:
            tr = nodes[cur].get("translation", [0.0, 0.0, 0.0])
            x += tr[0]
            y += tr[1]
            z += tr[2]
            cur = parent.get(cur)
        out[i] = (x, y, z)
    return out


def glb_mesh_boxes(path):
    """Мировые AABB мешей GLB: (имя узла, [имена предков], min, max). Только translation."""
    gltf, _bin = read_glb_json(path)
    nodes = gltf["nodes"]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    pts = world_positions(gltf)
    out = []
    for i, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        prim = gltf["meshes"][n["mesh"]]["primitives"][0]
        acc = gltf["accessors"][prim["attributes"]["POSITION"]]
        t = pts[i]
        mn = [acc["min"][k] + t[k] for k in range(3)]
        mx = [acc["max"][k] + t[k] for k in range(3)]
        anc = []
        cur = parent.get(i)
        while cur is not None:
            anc.append(nodes[cur].get("name", ""))
            cur = parent.get(cur)
        out.append((n.get("name", ""), anc, mn, mx))
    return out


def verify_glb_and_manifest(manifest, room_path, props_path):
    errors = []
    world = {}
    names = set()
    item_nodes = set()
    for path in (room_path, props_path):
        gltf, bin_data = read_glb_json(path)
        pts = world_positions(gltf)
        for i, n in enumerate(gltf["nodes"]):
            nm = n.get("name", "")
            names.add(nm)
            if nm.startswith("Item_"):
                item_nodes.add(nm)
            if nm.startswith("DOC_"):
                world[nm] = pts[i]
        # accessors/bufferviews sanity
        for bv in gltf["bufferViews"]:
            if bv["byteOffset"] + bv["byteLength"] > len(bin_data):
                errors.append("bufferView out of range in " + path)
        verts = tris = 0
        for m in gltf["meshes"]:
            for p in m["primitives"]:
                pa = gltf["accessors"][p["attributes"]["POSITION"]]
                ia = gltf["accessors"][p["indices"]]
                verts += pa["count"]
                tris += ia["count"] // 3
                if ia["count"] % 3:
                    errors.append("bad index count")
                bv = gltf["bufferViews"][ia["bufferView"]]
                if ia["componentType"] == 5123:
                    idx = struct.unpack("<" + "H" * ia["count"], bin_data[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]])
                else:
                    idx = struct.unpack("<" + "I" * ia["count"], bin_data[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]])
                if idx and max(idx) >= pa["count"]:
                    errors.append("index out of range in " + m.get("name", "?"))
                for attr in p["attributes"].values():
                    if gltf["accessors"][attr]["count"] != pa["count"]:
                        errors.append("attribute count mismatch")
        size_mb = os.path.getsize(path) / 1048576
        print(f"  {os.path.basename(path)}: {size_mb:.2f} MB, "
              f"nodes={len(gltf['nodes'])}, meshes={len(gltf['meshes'])}, verts={verts}, tris={tris}")

    for doc in manifest["documents"]:
        slug = doc["slug"]
        anchor = doc["anchor"]
        item = doc["itemNode"]
        if anchor not in world:
            errors.append("missing anchor " + anchor)
            continue
        if item not in item_nodes:
            errors.append("missing item node " + item)
        pos = world[anchor]
        if any(abs(pos[k] - doc["object"][k]) > 1e-4 for k in range(3)):
            errors.append(f"anchor {anchor} pos {pos} != manifest {doc['object']}")
    reg = manifest["registry"]
    if reg["anchor"] not in world:
        errors.append("missing registry anchor")
    elif any(abs(world[reg["anchor"]][k] - reg["object"][k]) > 1e-4 for k in range(3)):
        errors.append("registry anchor mismatch")

    radius = manifest.get("playerRadius", 0.28)

    def inside(x, z, col, r):
        return col["min"][0] - r < x < col["max"][0] + r and col["min"][1] - r < z < col["max"][1] + r

    for col in manifest["colliders"]:
        if (col["max"][0] - col["min"][0]) <= 0 or (col["max"][1] - col["min"][1]) <= 0:
            errors.append("bad collider " + col["name"])
        if col["name"] not in names:
            errors.append("missing proxy node " + col["name"])
    approach_points = [(doc["slug"], doc["approach"]) for doc in manifest["documents"]]
    if reg.get("approach"):
        approach_points.append((reg.get("slug", "registry"), reg["approach"]))
    else:
        errors.append("registry approach missing")
    for slug, (ax, az) in approach_points:
        if abs(ax) > ROOM_W / 2 or abs(az) > ROOM_D / 2:
            errors.append(f"approach outside room: {slug}")
        for col in manifest["colliders"]:
            if inside(ax, az, col, radius):
                errors.append(f"approach {slug} {ax},{az} blocked by {col['name']}")
    for doc in manifest["documents"]:
        if doc.get("kind") not in DOCUMENT_KINDS:
            errors.append(f"bad kind for {doc.get('slug')}: {doc.get('kind')}")
    music = manifest.get("music") or {}
    if music:
        music_path = os.path.join(TEMPLE_OUT, music.get("file", "music.mp3"))
        if not os.path.isfile(music_path) or os.path.getsize(music_path) < 1024:
            errors.append("music file missing or empty: " + music_path)
    sx, sz = manifest["start"][0], manifest["start"][2]
    for col in manifest["colliders"]:
        if inside(sx, sz, col, radius):
            errors.append(f"start blocked by {col['name']}")
    for fname, f in manifest["frames"].items():
        ex, ez = f["eye"][0], f["eye"][2]
        for col in manifest["colliders"]:
            if inside(ex, ez, col, radius):
                errors.append(f"frame {fname} eye blocked by {col['name']}")

    # --- AABB-проверки этапа 8: пересечения геометрии и посадка предметов ---
    tol = 0.002

    def overlap(a_min, a_max, b_min, b_max, t=tol):
        return all(min(a_max[k], b_max[k]) - max(a_min[k], b_min[k]) > t for k in range(3))

    if not SURFACES:
        errors.append("SURFACES is empty (build_room not run?)")
    mesh_boxes = glb_mesh_boxes(room_path) + glb_mesh_boxes(props_path)
    item_parts = {}
    for name, anc, mn, mx in mesh_boxes:
        for a in anc:
            if a.startswith("Item_"):
                item_parts.setdefault(a[len("Item_"):], []).append((name, mn, mx))
                break
    # активные предметы не пересекают стол/стеллажи/подставки/алтарь (лента свисает намеренно — Ribbon*)
    for slug in sorted(item_parts):
        for name, mn, mx in item_parts[slug]:
            if name.startswith("Ribbon"):
                continue
            for group, smn, smx in SURFACES:
                if overlap(mn, mx, smn, smx):
                    errors.append(f"item part {name} intersects {group}: "
                                  f"x[{mn[0]:.3f},{mx[0]:.3f}] vs [{smn[0]:.3f},{smx[0]:.3f}], "
                                  f"y[{mn[1]:.3f},{mx[1]:.3f}] vs [{smn[1]:.3f},{smx[1]:.3f}], "
                                  f"z[{mn[2]:.3f},{mx[2]:.3f}] vs [{smn[2]:.3f},{smx[2]:.3f}]")
    # посадка: низ предмета (без свисающих лент) = верх опоры
    for slug, top in SEATING.items():
        parts = item_parts.get(slug)
        if not parts:
            errors.append("seating: missing item " + slug)
            continue
        lows = [mn[1] for name, mn, mx in parts if not name.startswith("Ribbon")]
        if lows and abs(min(lows) - top) > 0.0015:
            errors.append(f"seating: {slug} bottom {min(lows):.4f} != support top {top:.4f}")
    # сёдзи не пересекают стеллажи (проверка по AABB панелей против SURFACES)
    for side, zc, width, height, bottom in SHOJI_PANELS:
        sign = -1.0 if side == "left" else 1.0
        pmin = [min(sign * 4.85, sign * 4.96), bottom, zc - width / 2.0]
        pmax = [max(sign * 4.85, sign * 4.96), bottom + height, zc + width / 2.0]
        for group, smn, smx in SURFACES:
            if overlap(pmin, pmax, smn, smx):
                errors.append(f"shoji panel {side} z={zc} intersects {group}")

    if errors:
        print("MANIFEST/GLB VALIDATION ERRORS:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)
    print(f"OK: {len(manifest['documents'])} документов, {len(manifest['colliders'])} коллайдеров, "
          f"якоря совпадают с manifest, точки подхода свободны (радиус {radius} м), "
          f"пересечений предметов/сёдзи с мебелью нет, предметы посажены на опоры.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", default=os.environ.get("YG_TEXTURE_CACHE") or os.path.join(ROOT, "cache"))
    args = parser.parse_args()
    os.makedirs(TEMPLE_OUT, exist_ok=True)
    room_path = build_room(args.cache)
    props_path = build_props(args.cache)
    manifest = write_manifest()
    write_credits()
    verify_glb_and_manifest(manifest, room_path, props_path)


if __name__ == "__main__":
    main()
