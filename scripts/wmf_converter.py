# -*- coding: utf-8 -*-
"""
wmf_converter.py
老版 Office 公式编辑器 WMF/EMF 矢量图片 → 高清 PNG 转换器（支持可选公式 OCR → LaTeX 钩子）。

转换后端优先级：
  1. Windows 原生 GDI+ (ctypes.windll.gdiplus) — 零外部依赖，支持把微型公式 WMF 高清白底栅格化；
  2. Pillow (WmfImagePlugin, dpi=192) — 适用于含 WMF 解码器的 Pillow 构建；
  3. 外部 CLI 自动探测 (soffice / magick / inkscape) — 适用于 Linux/macOS 环境。
"""

import ctypes
import io
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, Optional


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def is_wmf_or_emf(blob: bytes) -> bool:
    if not blob or len(blob) < 8:
        return False
    if blob[:4] == b"\xd7\xcd\xc6\x9a":  # APM placeable WMF
        return True
    if blob[:2] in (b"\x01\x00", b"\x02\x00") and blob[2:4] == b"\x09\x00":  # standard WMF
        return True
    if len(blob) >= 44 and blob[40:44] == b" EMF":  # EMF
        return True
    return False


def _render_via_gdiplus(blob: bytes, scale: float = 2.5, min_height: int = 44, max_dim: int = 2400) -> Optional[bytes]:
    if sys.platform != "win32":
        return None
    try:
        gdiplus = ctypes.windll.gdiplus
    except Exception:
        return None

    class GdiplusStartupInput(ctypes.Structure):
        _fields_ = [
            ("GdiplusVersion", ctypes.c_uint32),
            ("DebugEventCallback", ctypes.c_void_p),
            ("SuppressBackgroundThread", ctypes.c_int),
            ("SuppressExternalCodecs", ctypes.c_int),
        ]

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", ctypes.c_uint32),
            ("Data2", ctypes.c_uint16),
            ("Data3", ctypes.c_uint16),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    png_clsid = GUID(
        0x557CF406,
        0x1A04,
        0x11D3,
        (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
    )

    ext = ".emf" if (len(blob) >= 44 and blob[40:44] == b" EMF") else ".wmf"
    fd_in, tmp_in = tempfile.mkstemp(suffix=ext)
    fd_out, tmp_out = tempfile.mkstemp(suffix=".png")
    os.close(fd_out)
    token = ctypes.c_ulonglong(0)
    src_img = ctypes.c_void_p(0)
    dst_bmp = ctypes.c_void_p(0)
    gfx = ctypes.c_void_p(0)

    try:
        with os.fdopen(fd_in, "wb") as fh:
            fh.write(blob)

        si = GdiplusStartupInput(1, None, 0, 0)
        if gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None) != 0:
            return None

        if gdiplus.GdipLoadImageFromFile(ctypes.c_wchar_p(tmp_in), ctypes.byref(src_img)) != 0:
            return None

        raw_w = ctypes.c_uint(0)
        raw_h = ctypes.c_uint(0)
        gdiplus.GdipGetImageWidth(src_img, ctypes.byref(raw_w))
        gdiplus.GdipGetImageHeight(src_img, ctypes.byref(raw_h))
        w = max(1, int(raw_w.value))
        h = max(1, int(raw_h.value))

        # 计算清晰输出尺寸：确保极小行内公式图不失真且有上限保护
        target_w = int(round(w * scale))
        target_h = int(round(h * scale))
        if target_h < min_height:
            ratio = float(min_height) / float(max(1, h))
            target_h = min_height
            target_w = max(1, int(round(w * ratio)))
        if max(target_w, target_h) > max_dim:
            down = float(max_dim) / float(max(target_w, target_h))
            target_w = max(1, int(round(target_w * down)))
            target_h = max(1, int(round(target_h * down)))

        # PixelFormat32bppARGB = 0x26200A
        pixel_fmt_32bpp_argb = 0x26200A
        st_bmp = gdiplus.GdipCreateBitmapFromScan0(
            target_w, target_h, 0, pixel_fmt_32bpp_argb, None, ctypes.byref(dst_bmp)
        )
        if st_bmp != 0:
            # 退化为直接保存原图
            if gdiplus.GdipSaveImageToFile(src_img, ctypes.c_wchar_p(tmp_out), ctypes.byref(png_clsid), None) != 0:
                return None
        else:
            if gdiplus.GdipGetImageGraphicsContext(dst_bmp, ctypes.byref(gfx)) != 0:
                return None
            # 白色背景 + 高质量双三次插值 (InterpolationModeHighQualityBicubic = 7)
            gdiplus.GdipGraphicsClear(gfx, ctypes.c_uint32(0xFFFFFFFF))
            gdiplus.GdipSetInterpolationMode(gfx, 7)
            # SmoothingModeHighQuality = 2
            gdiplus.GdipSetSmoothingMode(gfx, 2)
            st_draw = gdiplus.GdipDrawImageRectI(gfx, src_img, 0, 0, target_w, target_h)
            if st_draw != 0:
                return None
            if gdiplus.GdipSaveImageToFile(dst_bmp, ctypes.c_wchar_p(tmp_out), ctypes.byref(png_clsid), None) != 0:
                return None

        if not os.path.exists(tmp_out):
            return None
        with open(tmp_out, "rb") as fh:
            out_bytes = fh.read()
        return out_bytes if out_bytes.startswith(PNG_SIGNATURE) else None
    except Exception:
        return None
    finally:
        if gfx.value:
            try:
                gdiplus.GdipDeleteGraphics(gfx)
            except Exception:
                pass
        if dst_bmp.value:
            try:
                gdiplus.GdipDisposeImage(dst_bmp)
            except Exception:
                pass
        if src_img.value:
            try:
                gdiplus.GdipDisposeImage(src_img)
            except Exception:
                pass
        if token.value:
            try:
                gdiplus.GdiplusShutdown(token)
            except Exception:
                pass
        for p in (tmp_in, tmp_out):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass


def _render_via_pillow(blob: bytes) -> Optional[bytes]:
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(blob))
        try:
            im.load(dpi=192)
        except TypeError:
            im.load()
        buf = io.BytesIO()
        im.save(buf, "PNG")
        out = buf.getvalue()
        return out if out.startswith(PNG_SIGNATURE) else None
    except Exception:
        return None


def _render_via_cli(blob: bytes) -> Optional[bytes]:
    ext = ".emf" if (len(blob) >= 44 and blob[40:44] == b" EMF") else ".wmf"
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    magick = shutil.which("magick")
    inkscape = shutil.which("inkscape")
    if not any((soffice, magick, inkscape)):
        return None

    tmp_dir = tempfile.mkdtemp(prefix="wmf_cli_")
    in_path = os.path.join(tmp_dir, "in" + ext)
    out_path = os.path.join(tmp_dir, "in.png")
    try:
        with open(in_path, "wb") as fh:
            fh.write(blob)
        if magick:
            subprocess.run([magick, "-density", "192", in_path, out_path], check=True, timeout=15)
        elif soffice:
            subprocess.run(
                [soffice, "--headless", "--convert-to", "png", "--outdir", tmp_dir, in_path],
                check=True,
                timeout=30,
            )
        elif inkscape:
            subprocess.run([inkscape, in_path, "--export-type=png", f"--export-filename={out_path}"], check=True, timeout=30)
        if os.path.exists(out_path):
            with open(out_path, "rb") as fh:
                data = fh.read()
            return data if data.startswith(PNG_SIGNATURE) else None
        return None
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def convert_wmf_to_png(
    blob: bytes,
    *,
    scale: float = 2.5,
    min_height: int = 44,
    formula_ocr_hook: Optional[Callable[[bytes], Optional[str]]] = None,
) -> Dict[str, Any]:
    """
    将 WMF/EMF 矢量字节转换为高清 PNG 字节，并可选调用 formula_ocr_hook 生成 LaTeX。
    返回: {"png_bytes": bytes|None, "latex": str|None, "backend": str}
    """
    png_bytes = None
    backend = "none"

    for name, fn in (
        ("win32_gdiplus", lambda b: _render_via_gdiplus(b, scale=scale, min_height=min_height)),
        ("pillow", _render_via_pillow),
        ("cli", _render_via_cli),
    ):
        res = fn(blob)
        if res:
            png_bytes = res
            backend = name
            break

    latex = None
    if png_bytes and formula_ocr_hook is not None:
        try:
            latex = formula_ocr_hook(png_bytes)
        except Exception:
            latex = None

    return {"png_bytes": png_bytes, "latex": latex, "backend": backend}
