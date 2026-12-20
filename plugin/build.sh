#!/bin/bash
# Compila rbcustoms y lo instala SOLO en el PPSSPP de laboratorio (customs/lab).
set -e
export PSPDEV=/opt/pspdev; export PATH=$PSPDEV/bin:$PATH
cd "$(dirname "$0")"
make clean >/dev/null; make 2>&1 | grep -E "error|warning" || true
DEST="../lab/ppsspp/memstick/PSP/PLUGINS/rbcustoms"
mkdir -p "$DEST"
cp rbcustoms.prx plugin.ini "$DEST/"
ls -la "$DEST"
