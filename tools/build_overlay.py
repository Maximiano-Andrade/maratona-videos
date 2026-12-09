"""
build_overlay.py — Gera os ícones sobrepostos (.ico) e compila a DLL do Explorer.

Saída: overlay\\build\\  (MaratonaOverlay.dll, concluido.ico, andamento.ico)
Requer: Pillow (só para desenhar os ícones) e o csc.exe do .NET Framework 4,
que já vem instalado no Windows 10/11.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "overlay" / "MaratonaOverlay.cs"
OUT = ROOT / "overlay" / "build"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")

SIZE = 256        # desenha grande e o .ico guarda versões reduzidas
BADGE = 0.46      # o selo ocupa 46% do ícone, no canto inferior esquerdo


def _badge(color: str, glyph: str) -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b = int(SIZE * BADGE)
    x0, y0 = 2, SIZE - b - 2
    x1, y1 = x0 + b, y0 + b
    d.ellipse((x0, y0, x1, y1), fill="white")                     # borda branca
    pad = max(3, b // 11)
    d.ellipse((x0 + pad, y0 + pad, x1 - pad, y1 - pad), fill=color)
    w = max(4, b // 8)

    def pt(fx, fy):
        return (x0 + fx * b, y0 + fy * b)

    if glyph == "check":
        d.line([pt(0.27, 0.52), pt(0.44, 0.68), pt(0.74, 0.34)], fill="white", width=w, joint="curve")
    else:  # relógio: ponteiros
        d.line([pt(0.5, 0.5), pt(0.5, 0.27)], fill="white", width=w)
        d.line([pt(0.5, 0.5), pt(0.69, 0.6)], fill="white", width=w)
        r = w / 2
        cx, cy = pt(0.5, 0.5)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="white")
    return img


def build_icons() -> None:
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (96, 96), (128, 128), (256, 256)]
    _badge("#16a34a", "check").save(OUT / "concluido.ico", sizes=sizes)
    _badge("#f59e0b", "clock").save(OUT / "andamento.ico", sizes=sizes)


def build_dll() -> None:
    if not CSC.exists():
        sys.exit(f"csc.exe não encontrado em {CSC}")
    subprocess.run(
        [str(CSC), "/nologo", "/target:library", "/optimize+", "/platform:anycpu",
         f"/out:{OUT / 'MaratonaOverlay.dll'}", str(SRC)],
        check=True,
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    build_icons()
    build_dll()
    print(f"OK: {OUT}")
