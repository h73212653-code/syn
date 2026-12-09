#!/usr/bin/env python3
"""Construye el sitio de documentación (GitHub Pages) a partir del Markdown.

Convierte ``README.md``, ``CHANGELOG.md`` y ``docs/*.md`` en HTML sencillo con
un tema oscuro legible. Los enlaces relativos entre páginas Markdown se
reescriben: ``docs/algo.md`` queda dentro del sitio (``algo.html``) y
cualquier otro ``.md`` apunta a su URL en GitHub.

Uso:
    python tools/build_site.py [--salida site]

Requiere el paquete ``markdown`` (lo instala el workflow de Pages).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/h73212653-code/syn/blob/main"

CSS = """
:root { color-scheme: dark; }
body { margin: 0 auto; max-width: 60rem; padding: 1.5rem 1.25rem 4rem;
       background: #101418; color: #e6e6e6; line-height: 1.6;
       font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
nav { border-bottom: 1px solid #2a3138; margin-bottom: 1.5rem; padding-bottom: .75rem; }
a { color: #6ab8ff; }
code { background: #1c2329; padding: .1rem .35rem; border-radius: 4px; }
pre { background: #1c2329; padding: .9rem; border-radius: 8px; overflow-x: auto; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; }
th, td { border: 1px solid #2a3138; padding: .35rem .6rem; }
img { max-width: 100%; }
blockquote { border-left: 3px solid #2a3138; margin-left: 0; padding-left: 1rem;
             color: #b8c0c8; }
"""

NAV = """
<nav>
  <strong>SYN</strong> ·
  <a href="index.html">Inicio</a> ·
  <a href="architecture.html">Arquitectura</a> ·
  <a href="youtube.html">YouTube</a> ·
  <a href="changelog.html">Changelog</a> ·
  <a href="https://github.com/h73212653-code/syn">Repositorio</a>
</nav>
"""


def renderizar(origen: Path, texto: str) -> str:
    """Markdown → HTML, reparando los enlaces relativos según el archivo origen."""

    def enlace(match: re.Match[str]) -> str:
        destino = match.group(1)
        if destino.startswith(("http://", "https://", "#", "mailto:")):
            return match.group(0)
        ruta, _, fragmento = destino.partition("#")
        if not ruta.endswith(".md"):
            return match.group(0)
        relativo = (origen.parent / ruta).resolve()
        try:
            dentro_docs = relativo.relative_to(ROOT / "docs")
            nuevo = dentro_docs.with_suffix(".html").as_posix()
        except ValueError:
            nuevo = f"{REPO_URL}/{ruta.lstrip('./')}"
        return f"]({nuevo}{'#' + fragmento if fragmento else ''})"

    texto = re.sub(r"\]\(([^)\s]+)\)", enlace, texto)
    return markdown.markdown(
        texto, extensions=["tables", "fenced_code", "toc", "sane_lists"]
    )


def pagina(titulo: str, cuerpo: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{titulo}</title>\n<style>{CSS}</style>\n</head>\n"
        f"<body>\n{NAV}\n{cuerpo}\n</body>\n</html>\n"
    )


def construir(salida: Path) -> None:
    documentos: list[tuple[Path, str, str]] = [
        (ROOT / "README.md", "index.html", "SYN · reproductor de música para terminal"),
        (ROOT / "CHANGELOG.md", "changelog.html", "Changelog · SYN"),
    ]
    for md in sorted((ROOT / "docs").glob("*.md")):
        documentos.append((md, f"{md.stem}.html", f"{md.stem} · SYN"))

    salida.mkdir(parents=True, exist_ok=True)
    for origen, nombre, titulo in documentos:
        if not origen.exists():
            print(f"aviso: no existe {origen}", file=sys.stderr)
            continue
        cuerpo = renderizar(origen, origen.read_text(encoding="utf-8"))
        (salida / nombre).write_text(pagina(titulo, cuerpo), encoding="utf-8")
        print(f"escrito {salida / nombre}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=ROOT / "site")
    args = parser.parse_args()
    construir(args.salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
