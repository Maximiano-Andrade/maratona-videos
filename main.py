"""Ponto de entrada do app (é este arquivo que o PyInstaller empacota)."""

import sys

from maratona.cli import main

if __name__ == "__main__":
    sys.exit(main())
