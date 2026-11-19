#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALLER_PY="${SCRIPT_DIR}/install.py"

find_python() {
    local candidate
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

PYTHON_EXE=""
if ! PYTHON_EXE="$(find_python)"; then
    echo "[ERROR] Python 3.10+ not found. Please install Python 3.10 or newer." >&2
    exit 1
fi

PY_VER="$("$PYTHON_EXE" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
PY_MAJOR="${PY_VER%%.*}"
PY_MINOR="${PY_VER#*.}"

if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
    echo "[ERROR] Python 3.10+ is required (found ${PY_VER})." >&2
    exit 1
fi

exec "$PYTHON_EXE" "$INSTALLER_PY" "$@"
