#!/bin/bash
echo "============================================"
echo "  Canvas Study Dashboard - first-time setup"
echo "============================================"
echo "Installing dependencies (only takes a moment)..."
PY=python3
if ! command -v $PY >/dev/null 2>&1; then PY=python; fi
$PY -m pip install -r requirements.txt || {
  echo
  echo "Could not run python. Install Python 3 from https://www.python.org/downloads/"
  exit 1
}
echo "Starting..."
$PY canvas_dashboard.py
