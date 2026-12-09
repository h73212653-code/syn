# Guía de contribución

¡Gracias por tu interés en contribuir a SYN! Esta guía explica cómo preparar el entorno de desarrollo, qué controles de calidad debe superar el código y cómo proponer cambios.

Antes de participar, lee el [Código de Conducta](CODE_OF_CONDUCT.md): se espera que todas las personas que contribuyan al proyecto lo sigan.

## Requisitos

- Python 3.11 o posterior.
- `git`.
- Una terminal. SYN está optimizado para Kitty, pero para contribuir no necesitas una terminal concreta.

## Entorno de desarrollo

Clona el repositorio oficial y crea un entorno virtual con las dependencias de desarrollo y todas las extras opcionales:

```bash
git clone https://github.com/h73212653-code/syn.git ~/syn
cd ~/syn
python -m venv .venv
.venv/bin/pip install -e ".[dev,all]"
```

Las dependencias base son `textual`, `mutagen` y `pygame-ce`. Las extras opcionales son:

| Extra     | Dependencias                                              | Uso                                  |
| --------- | --------------------------------------------------------- | ------------------------------------ |
| `[covers]`| `textual-image` + `pillow`                                | Carátulas en la interfaz             |
| `[logo]`  | `pyfiglet`                                                | Logo ASCII                           |
| `[mpris]` | `jeepney`                                                 | Integración con el escritorio (D-Bus)|
| `[all]`   | las anteriores                                            | Todo junto                           |
| `[dev]`   | `pytest`, `pytest-cov`, `pytest-asyncio`, `ruff`, `mypy`, `build` | Tests, lint, tipos y build |

## Pruebas, lint y tipos

Ejecuta los comandos desde la raíz del repositorio, usando el intérprete del entorno virtual:

```bash
.venv/bin/ruff check syn tests tools
.venv/bin/ruff format --check syn tests tools
.venv/bin/mypy syn
.venv/bin/pytest
```

Para medir la cobertura:

```bash
.venv/bin/pytest --cov=syn --cov-report=term-missing
```

Todo pull request debe pasar los cuatro comandos sin errores.

## Convenciones de código

- Docstrings y comentarios en español.
- `from __future__ import annotations` en todos los módulos.
- `dataclasses` para estructuras de datos simples y `pathlib` para rutas (evitar `os.path`).
- `typing` moderno (`list[str]`, `str | None`, etc.), compatible con `mypy`.
- Líneas de máximo 88 columnas; el formato lo aplica `ruff format`.

## Reglas de pruebas

Las pruebas no deben usar la red ni audio real:

- Usa siempre el backend dummy (`DummyBackend` de `syn.audio`) en lugar de un backend de audio real.
- Mockea cualquier dependencia externa (metadatos, LRCLIB, D-Bus, `ffmpeg`, etc.).
- Usa los fixtures de pytest, en particular `tmp_path`, para los archivos temporales; nunca escribas en la música real del usuario ni en su configuración.

## Flujo de branches y pull requests

1. Crea una rama por cambio, a partir de la rama principal.
2. Mantén cada rama acotada a un único cambio.
3. Antes de abrir el pull request, ejecuta las pruebas, el lint y los tipos.
4. Escribe una descripción clara: qué cambia, por qué y cómo lo has probado.
5. El pull request solo se acepta con las pruebas en verde.

Al abrir el pull request se usa la plantilla del repositorio; complétala entera.

## Versiones, dependencias y migración

- **Versión única**: vive en `syn/__init__.py`; la leen `pyproject.toml`,
  `syn/config.py` y el release workflow. Se actualiza en un commit propio
  («versión X.Y.Z») junto con el CHANGELOG.
- **Versionado**: semántico (`X.Y.Z`). Cada release se publica con la etiqueta
  `vX.Y.Z`; el workflow construye sdist+wheel, genera checksums SHA-256 y
  adjunta las capturas actuales de la interfaz. Si cambias la interfaz,
  actualiza `assets/SYN.png` y `assets/syn2.png` en el mismo pull request.
- **Dependencias**: siempre con rangos acotados y reproducibles
  (`textual>=8.0,<9`); nunca sin límite superior. Las dependencias pesadas
  van a extras (`covers`, `logo`, `mpris`), no al núcleo.
- **PyPI**: el job `publish-pypi` del workflow usa confianza federada
  (trusted publishing). Para activarlo: registra el repositorio en
  https://pypi.org/manage/account/publishing/ y crea el entorno
  `pypi` en GitHub; después fija la variable de repositorio
  `PUBLISH_PYPI=true`.
- **AUR**: al publicar una versión, actualiza `pkgver` y el `sha256sums`
  de `packaging/aur/syn-tui/PKGBUILD` con el checksum del tarball de la
  etiqueta (la CI verifica que `pkgver` coincida con el proyecto).
- **Migración de configuración**: la configuración es compatible hacia
  adelante. Claves desconocidas o de tipo incorrecto se denuncian con
  archivo, clave y tipo esperado (nunca se ignoran en silencio). Todo cambio
  que requiera acción del usuario se documenta en el CHANGELOG con una
  sección «Migración», se refleja en `config.example.toml` y se puede
  comprobar con `syn --check-config`.

## CHANGELOG

Cada cambio relevante (función nueva, corrección, mejora de rendimiento) debe anotarse en `CHANGELOG.md`, bajo la sección «Sin publicar», siguiendo el formato de las entradas existentes.

## Dudas

Abre un issue en el repositorio usando las plantillas disponibles (`bug_report.yml` para errores, `feature_request.yml` para propuestas de mejora).
