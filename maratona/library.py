"""
library.py — Varredura da pasta de vídeos e ordenação natural.

"Ordem natural" significa que "Aula 2" vem antes de "Aula 10"
(a ordenação alfabética comum colocaria "Aula 10" antes de "Aula 2").
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# Extensões reconhecidas como vídeo (comparação sem diferenciar maiúsculas).
VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v",
    ".mpg", ".mpeg", ".ts", ".m2ts", ".3gp", ".ogv", ".vob", ".divx",
}

_DIGITS = re.compile(r"(\d+)")


def natural_key(text: str) -> list:
    """Quebra o texto em pedaços de texto e números: 'Aula 10b' -> ['aula ', 10, 'b'].

    re.split com grupo de captura sempre alterna [texto, número, texto, ...],
    então duas chaves podem ser comparadas posição a posição sem misturar tipos.
    """
    parts = _DIGITS.split(text.casefold())
    return [int(p) if i % 2 else p for i, p in enumerate(parts)]


def sort_key(rel_path: str) -> tuple:
    """Chave de ordenação para um caminho relativo ('Módulo 1/Aula 3.mp4').

    Primeiro ordena pelas pastas (ordem natural), depois pelo nome do arquivo.
    Arquivos soltos na raiz aparecem antes das subpastas, e dentro de cada
    pasta os arquivos aparecem antes das sub-subpastas.
    """
    parts = rel_path.split("/")
    folders = tuple(natural_key(p) for p in parts[:-1])
    return (folders, natural_key(parts[-1]))


def is_video(name: str) -> bool:
    return Path(name).suffix.lower() in VIDEO_EXTENSIONS


def scan_videos(root: str | Path, include_subfolders: bool = True) -> list[str]:
    """Retorna a lista de vídeos como caminhos relativos no formato 'pasta/arquivo.ext'
    (sempre com '/'), já em ordem natural."""
    root = Path(root)
    found: list[str] = []

    if include_subfolders:
        # onerror=None ignora pastas sem permissão de leitura.
        for dirpath, dirnames, filenames in os.walk(root, onerror=lambda _e: None):
            # Ignora pastas ocultas/de sistema (.git, $RECYCLE.BIN etc.).
            dirnames[:] = [d for d in dirnames if not d.startswith((".", "$"))]
            for name in filenames:
                if is_video(name):
                    found.append(Path(dirpath, name).relative_to(root).as_posix())
    else:
        try:
            with os.scandir(root) as entries:
                for entry in entries:
                    if entry.is_file() and is_video(entry.name):
                        found.append(entry.name)
        except OSError:
            pass

    found.sort(key=sort_key)
    return found


def display_name(rel_path: str) -> str:
    """Nome amigável para exibir: o nome do arquivo sem a extensão."""
    return Path(rel_path).stem


def group_of(rel_path: str) -> str:
    """Pasta (relativa) onde o vídeo está; '' para a raiz."""
    parent = rel_path.rpartition("/")[0]
    return parent
