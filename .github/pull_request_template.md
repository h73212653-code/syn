# Pull request

## Descripción

<!-- Explica en pocas palabras qué cambia y por qué -->

## Tipo de cambio

- [ ] Corrección de error
- [ ] Función nueva
- [ ] Mejora existente
- [ ] Documentación
- [ ] Otro: <!-- describe -->

## Checklist

- [ ] Las pruebas pasan: `.venv/bin/pytest`.
- [ ] `ruff` y `mypy` sin errores (`.venv/bin/ruff check syn tests tools`, `.venv/bin/ruff format --check syn tests tools`, `.venv/bin/mypy syn`).
- [ ] Las pruebas no usan red ni audio real (backend dummy, dependencias externas mockeadas).
- [ ] `CHANGELOG.md` actualizado bajo «Sin publicar».
- [ ] Documentación actualizada si cambia el comportamiento, la CLI o la configuración (README, `config.example.toml`, `docs/`).

## Notas para quien revise

<!-- Contexto adicional, capturas de la TUI si aplica, casos borde considerados -->
