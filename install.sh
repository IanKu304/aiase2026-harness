#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALLER_PY="${SCRIPT_DIR}/install.py"

find_python() {
    local candidate
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
                echo "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

PYTHON_EXE=""
if ! PYTHON_EXE="$(find_python)"; then
    echo "[ERROR] Python 3.10+ not found. Please install Python 3.10 or newer." >&2
    exit 1
fi

exec "$PYTHON_EXE" "$INSTALLER_PY" "$@"
