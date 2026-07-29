from __future__ import annotations

import binascii
import ctypes
import platform
import struct
import zlib
from ctypes import wintypes


Color = tuple[int, int, int]

BLACK: Color = (6, 7, 9)
BLUE: Color = (0, 63, 166)
FLAG_BLUE: Color = (0, 174, 239)
YELLOW: Color = (255, 214, 0)
WHITE: Color = (238, 239, 236)
INK: Color = (10, 13, 19)
DARK_GREY: Color = (44, 48, 52)
MID_GREY: Color = (128, 132, 134)
LIGHT_GREY: Color = (214, 216, 212)

PLATE_LETTER_MAP = str.maketrans({
    "\u0410": "A",
    "\u0412": "B",
    "\u0421": "C",
    "\u0415": "E",
    "\u041d": "H",
    "\u0406": "I",
    "\u041a": "K",
    "\u041c": "M",
    "\u041e": "O",
    "\u0420": "P",
    "\u0422": "T",
    "\u0425": "X",
})


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class RGBQUAD(ctypes.Structure):
    _fields_ = [
        ("rgbBlue", wintypes.BYTE),
        ("rgbGreen", wintypes.BYTE),
        ("rgbRed", wintypes.BYTE),
        ("rgbReserved", wintypes.BYTE),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", RGBQUAD * 1)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


def generate_plate_image(number: str) -> bytes:
    if platform.system() == "Windows":
        return _generate_plate_image_windows(number)
    return _generate_plate_image_fallback(number)


def _generate_plate_image_windows(number: str) -> bytes:
    width, height = 1280, 520
    gdi32 = ctypes.windll.gdi32
    user32 = ctypes.windll.user32

    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.CreateSolidBrush.argtypes = [wintypes.COLORREF]
    gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
    gdi32.CreatePen.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.COLORREF]
    gdi32.CreatePen.restype = wintypes.HPEN
    gdi32.RoundRect.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.Rectangle.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
    gdi32.SetTextColor.argtypes = [wintypes.HDC, wintypes.COLORREF]
    gdi32.CreateFontW.restype = wintypes.HFONT
    gdi32.TextOutW.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int]
    gdi32.GetTextExtentPoint32W.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(SIZE)]
    user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HBRUSH]

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = width
    bmi.bmiHeader.biHeight = -height
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0

    bits = ctypes.c_void_p()
    hdc = gdi32.CreateCompatibleDC(0)
    bitmap = gdi32.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    old_bitmap = gdi32.SelectObject(hdc, bitmap)

    try:
        _fill_rect_gdi(user32, gdi32, hdc, 0, 0, width, height, BLACK)

        plate_x, plate_y, plate_w, plate_h = 24, 142, 1232, 310
        _round_rect(gdi32, hdc, plate_x - 10, plate_y - 12, plate_x + plate_w + 10, plate_y + plate_h + 12, 38, (12, 13, 15), (74, 76, 77), 2)
        _round_rect(gdi32, hdc, plate_x, plate_y, plate_x + plate_w, plate_y + plate_h, 28, WHITE, (24, 26, 28), 4)
        _round_rect(gdi32, hdc, plate_x + 10, plate_y + 10, plate_x + plate_w - 10, plate_y + plate_h - 10, 20, (242, 242, 238), LIGHT_GREY, 2)

        blue_w = 118
        _fill_rect_gdi(user32, gdi32, hdc, plate_x + 17, plate_y + 17, blue_w, plate_h - 34, BLUE)
        _fill_rect_gdi(user32, gdi32, hdc, plate_x + 38, plate_y + 50, 76, 28, FLAG_BLUE)
        _fill_rect_gdi(user32, gdi32, hdc, plate_x + 38, plate_y + 78, 76, 28, YELLOW)
        _draw_text(gdi32, hdc, "UA", plate_x + 28, plate_y + 194, 62, "Arial", 700, WHITE)

        plate_text = _format_plate_text(number)
        text_rect = (plate_x + blue_w + 44, plate_y + 38, plate_w - blue_w - 64, plate_h - 72)
        _draw_centered_plate_text(gdi32, hdc, plate_text, text_rect)

        _draw_inner_highlights(user32, gdi32, hdc, plate_x, plate_y, plate_w, plate_h, blue_w)

        raw = ctypes.string_at(bits, width * height * 4)
        rgb = bytearray(width * height * 3)
        target = 0
        for source in range(0, len(raw), 4):
            rgb[target] = raw[source + 2]
            rgb[target + 1] = raw[source + 1]
            rgb[target + 2] = raw[source]
            target += 3
        return _png(width, height, bytes(rgb))
    finally:
        gdi32.SelectObject(hdc, old_bitmap)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(hdc)


def _draw_centered_plate_text(gdi32, hdc, text: str, rect: tuple[int, int, int, int]) -> None:
    x, y, w, h = rect
    font = None
    old_font = None
    measured = SIZE()
    for size in range(178, 98, -4):
        candidate = _create_font(gdi32, size, "Arial Black", 900)
        previous = gdi32.SelectObject(hdc, candidate)
        gdi32.GetTextExtentPoint32W(hdc, text, len(text), ctypes.byref(measured))
        gdi32.SelectObject(hdc, previous)
        if measured.cx <= w and measured.cy <= h:
            font = candidate
            break
        gdi32.DeleteObject(candidate)
    if font is None:
        font = _create_font(gdi32, 100, "Arial Black", 900)

    old_font = gdi32.SelectObject(hdc, font)
    gdi32.GetTextExtentPoint32W(hdc, text, len(text), ctypes.byref(measured))
    draw_x = x + (w - measured.cx) // 2
    draw_y = y + (h - measured.cy) // 2 - 2

    gdi32.SetBkMode(hdc, 1)
    _text_out(gdi32, hdc, text, draw_x + 5, draw_y + 5, (82, 84, 84))
    _text_out(gdi32, hdc, text, draw_x - 2, draw_y - 2, (246, 246, 244))
    _text_out(gdi32, hdc, text, draw_x, draw_y, INK)

    gdi32.SelectObject(hdc, old_font)
    gdi32.DeleteObject(font)


def _draw_inner_highlights(user32, gdi32, hdc, x: int, y: int, w: int, h: int, blue_w: int) -> None:
    _fill_rect_gdi(user32, gdi32, hdc, x + blue_w + 20, y + h - 24, w - blue_w - 44, 2, (186, 190, 194))
    _fill_rect_gdi(user32, gdi32, hdc, x + 22, y + 19, w - 44, 2, (255, 255, 255))
    _fill_rect_gdi(user32, gdi32, hdc, x + 22, y + h - 22, w - 44, 2, (92, 96, 99))


def _format_plate_text(value: str) -> str:
    cleaned = _sanitize_plate_text(value)
    if len(cleaned) == 8 and cleaned[:2].isalpha() and cleaned[2:6].isdigit() and cleaned[6:].isalpha():
        return f"{cleaned[:2]} {cleaned[2:6]} {cleaned[6:]}"
    if len(cleaned) == 7 and cleaned[:2].isalpha() and cleaned[2:5].isdigit() and cleaned[5:].isalpha():
        return f"{cleaned[:2]} {cleaned[2:5]} {cleaned[5:]}"
    return cleaned


def _sanitize_plate_text(value: str) -> str:
    normalized = value.upper().translate(PLATE_LETTER_MAP)
    cleaned = "".join(ch for ch in normalized if ch.isdigit() or ("A" <= ch <= "Z"))
    return cleaned or "0000"


def _create_font(gdi32, size: int, face: str, weight: int):
    return gdi32.CreateFontW(
        -size,
        0,
        0,
        0,
        weight,
        0,
        0,
        0,
        1,
        4,
        0,
        5,
        0,
        face,
    )


def _draw_text(gdi32, hdc, text: str, x: int, y: int, size: int, face: str, weight: int, color: Color) -> None:
    font = _create_font(gdi32, size, face, weight)
    old_font = gdi32.SelectObject(hdc, font)
    gdi32.SetBkMode(hdc, 1)
    _text_out(gdi32, hdc, text, x, y, color)
    gdi32.SelectObject(hdc, old_font)
    gdi32.DeleteObject(font)


def _text_out(gdi32, hdc, text: str, x: int, y: int, color: Color) -> None:
    gdi32.SetTextColor(hdc, _rgb(color))
    gdi32.TextOutW(hdc, x, y, text, len(text))


def _round_rect(gdi32, hdc, left: int, top: int, right: int, bottom: int, radius: int, fill: Color, outline: Color, outline_width: int) -> None:
    brush = gdi32.CreateSolidBrush(_rgb(fill))
    pen = gdi32.CreatePen(0, outline_width, _rgb(outline))
    old_brush = gdi32.SelectObject(hdc, brush)
    old_pen = gdi32.SelectObject(hdc, pen)
    gdi32.RoundRect(hdc, left, top, right, bottom, radius, radius)
    gdi32.SelectObject(hdc, old_pen)
    gdi32.SelectObject(hdc, old_brush)
    gdi32.DeleteObject(pen)
    gdi32.DeleteObject(brush)


def _fill_rect_gdi(user32, gdi32, hdc, x: int, y: int, w: int, h: int, color: Color) -> None:
    rect = wintypes.RECT(x, y, x + w, y + h)
    brush = gdi32.CreateSolidBrush(_rgb(color))
    user32.FillRect(hdc, ctypes.byref(rect), brush)
    gdi32.DeleteObject(brush)


def _rgb(color: Color) -> int:
    r, g, b = color
    return r | (g << 8) | (b << 16)


def _generate_plate_image_fallback(number: str) -> bytes:
    width, height = 1280, 520
    pixels = bytearray(BLACK * width * height)
    plate_x, plate_y, plate_w, plate_h = 24, 142, 1232, 310
    _fill_rect(pixels, width, plate_x, plate_y, plate_w, plate_h, WHITE)
    _fill_rect(pixels, width, plate_x, plate_y, plate_w, 8, INK)
    _fill_rect(pixels, width, plate_x, plate_y + plate_h - 8, plate_w, 8, INK)
    _fill_rect(pixels, width, plate_x, plate_y, 8, plate_h, INK)
    _fill_rect(pixels, width, plate_x + plate_w - 8, plate_y, 8, plate_h, INK)
    _fill_rect(pixels, width, plate_x + 18, plate_y + 18, 118, plate_h - 36, BLUE)
    _fill_rect(pixels, width, plate_x + 40, plate_y + 56, 74, 28, FLAG_BLUE)
    _fill_rect(pixels, width, plate_x + 40, plate_y + 84, 74, 28, YELLOW)
    return _png(width, height, bytes(pixels))


def _fill_rect(pixels: bytearray, width: int, x: int, y: int, w: int, h: int, color: Color) -> None:
    for yy in range(max(0, y), max(0, y + h)):
        start = (yy * width + max(0, x)) * 3
        end = (yy * width + max(0, x + w)) * 3
        pixels[start:end] = bytes(color) * ((end - start) // 3)


def _png(width: int, height: int, rgb: bytes) -> bytes:
    raw = b"".join(b"\x00" + rgb[y * width * 3 : (y + 1) * width * 3] for y in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
