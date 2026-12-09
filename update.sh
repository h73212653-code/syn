#!/usr/bin/env bash
# Actualización segura de SYN.
#
# Garantías:
#   • No toca cambios locales: si hay modificaciones sin commitear, aborta.
#   • Copia de seguridad: crea un snapshot del repositorio y del venv antes
#     de tocar nada, en ~/.local/state/syn/backups/.
#   • Rollback: ./update.sh --rollback restaura el snapshot anterior.
#   • Pull exclusivo «fast-forward»: nunca crea commits de fusión por su cuenta.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/syn/backups"

die() {
    echo "error: $*" >&2
    exit 1
}

info() {
    echo "==> $*"
}

# ------------------------------------------------------------------ rollback
rollback() {
    local latest
    # Nombres controlados (syn-<fecha>); ls ordena por mtime.
    # shellcheck disable=SC2012
    latest="$(ls -1dt "$BACKUP_DIR"/syn-* 2>/dev/null | head -n 1 || true)"
    [ -n "$latest" ] || die "no hay ninguna copia de seguridad en $BACKUP_DIR"

    info "Restaurando copia de seguridad: $latest"
    rm -rf "$ROOT"
    cp -a "$latest/repo" "$ROOT"

    if [ -d "$latest/venv" ]; then
        info "Restaurando entorno virtual"
        rm -rf "$ROOT/.venv"
        cp -a "$latest/venv" "$ROOT/.venv"
    fi
    info "Rollback completado. SYN quedó como estaba en la copia anterior."
}

# ------------------------------------------------------------ snapshot previo
backup() {
    mkdir -p "$BACKUP_DIR"
    local snapshot
    snapshot="$BACKUP_DIR/syn-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$snapshot"

    info "Creando copia de seguridad en $snapshot"
    # El repositorio sin .git objetos grandes: basta un clon local completo.
    cp -a "$ROOT" "$snapshot/repo"

    if [ -d "$ROOT/.venv" ]; then
        info "Copiando el entorno virtual"
        cp -a "$ROOT/.venv" "$snapshot/venv"
    fi

    # Conserva solo las 5 copias más recientes.
    # Nombres controlados (syn-<fecha>); ls ordena por mtime.
    # shellcheck disable=SC2012
    ls -1dt "$BACKUP_DIR"/syn-* 2>/dev/null | tail -n +6 | while read -r viejo; do
        rm -rf "$viejo"
    done || true

    echo "$snapshot" >"$BACKUP_DIR/ultimo"
}

# ------------------------------------------------------------------- ayuda
usage() {
    cat <<EOF
Uso: update.sh [--rollback] [--no-venv]

  (sin opciones)  Actualiza SYN: verifica que no haya cambios locales,
                  crea una copia de seguridad y hace «git pull --ff-only».
  --rollback      Restaura la última copia de seguridad creada.
  --no-venv       Omite la copia/restauración del entorno virtual.
EOF
}

# ------------------------------------------------------------------- main
COPIAR_VENV=1
case "${1:-}" in
    --rollback)
        rollback
        exit 0
        ;;
    --no-venv)
        COPIAR_VENV=0
        ;;
    --help | -h)
        usage
        exit 0
        ;;
    "")
        ;;
    *)
        usage
        die "opción desconocida: $1"
        ;;
esac

cd "$ROOT"
git rev-parse --git-dir >/dev/null 2>&1 || die "$ROOT no es un repositorio git"

# 1) Ningún cambio sin commitear puede sobrescribirse.
if [ -n "$(git status --porcelain)" ]; then
    echo "Hay cambios locales sin commitear en $ROOT:" >&2
    git status --short >&2
    die "commitea o guarda tus cambios (git stash) antes de actualizar."
fi

RAMA_ANTERIOR="$(git rev-parse HEAD)"

# 2) Copia de seguridad completa antes de tocar nada.
if [ "$COPIAR_VENV" -eq 1 ]; then
    backup
else
    mkdir -p "$BACKUP_DIR"
    snapshot="$BACKUP_DIR/syn-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$snapshot"
    info "Creando copia de seguridad (sin venv) en $snapshot"
    cp -a "$ROOT" "$snapshot/repo"
    echo "$snapshot" >"$BACKUP_DIR/ultimo"
fi

# 3) Actualización fast-forward: si la rama se desvió, nada se toca.
info "Descargando cambios (solo fast-forward)..."
if ! git pull --ff-only; then
    die "no se pudo hacer «pull --ff-only» (¿commits locales o la rama se desvió?). No se ha modificado nada."
fi

RAMA_NUEVA="$(git rev-parse HEAD)"
if [ "$RAMA_ANTERIOR" = "$RAMA_NUEVA" ]; then
    info "SYN ya está en la última versión."
else
    info "SYN actualizado: $RAMA_ANTERIOR → $RAMA_NUEVA"
fi

# 4) Dependencias.
if [ -x "$ROOT/.venv/bin/python" ]; then
    info "Asegurando dependencias..."
    "$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt" --quiet
elif command -v python3 >/dev/null; then
    info "No hay .venv; instala las dependencias con: python3 -m pip install -r requirements.txt"
fi

info "¡Actualización completada!"
info "Si algo falla después, recupera la versión anterior con: ./update.sh --rollback"
