#!/usr/bin/env bash
# Step 1: create the project's virtual env, install dependencies, and prove the
# harness works offline. Safe to re-run.
#
#   ./scripts/setup.sh            # set up and run the checks
#   ./scripts/setup.sh --no-checks
set -euo pipefail

cd "$(dirname "$0")/.."
VENV=.venv
MIN_MINOR=10   # Python 3.10+ (the code uses X | Y type unions)

pick_python() {
  for py in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$py" >/dev/null 2>&1 &&
       "$py" -c "import sys; sys.exit(0 if sys.version_info >= (3, $MIN_MINOR) else 1)" 2>/dev/null; then
      echo "$py"; return 0
    fi
  done
  return 1
}

PY=$(pick_python) || { echo "Need Python 3.$MIN_MINOR or newer (python3 --version)." >&2; exit 1; }

if [ ! -x "$VENV/bin/python" ]; then
  echo "Creating $VENV with $("$PY" --version)"
  "$PY" -m venv "$VENV"
else
  echo "Using existing $VENV ($("$VENV/bin/python" --version))"
fi

"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -r requirements.txt
echo "Dependencies installed."

if [ "${1:-}" = "--no-checks" ]; then
  echo "Skipped checks. Activate with: source $VENV/bin/activate"
  exit 0
fi

echo "Running tests..."
"$VENV/bin/python" -m pytest -q -p no:cacheprovider

echo "Running the harness self-check (R-000) in a clean environment..."
./scripts/run-clean python -m harness.repro run R-000

cat <<MSG

Step 1 done. Next:
  source $VENV/bin/activate
  ./scripts/run-clean python -m harness.viewer --demo     # mock replay -> replay.html
Real models run only in the container (step 2): see "Reproduce one attack on a real model" in README.md.
MSG
