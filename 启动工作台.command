#!/bin/zsh
set -eu
cd -- "${0:A:h}"

if [[ ! -x .venv/bin/python ]]; then
  python_bin="$(command -v python3.12 || command -v python3)"
  "$python_bin" -m venv .venv
fi

if ! .venv/bin/python -c 'import langgraph.graph' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r requirements.txt
fi

port="${MEDATLAS_PORT:-8768}"
if .venv/bin/python - "$port" <<'PY'
import json
import sys
from urllib.request import urlopen

try:
    with urlopen(f"http://127.0.0.1:{int(sys.argv[1])}/api/bootstrap", timeout=2) as response:
        data = json.load(response)
    sys.exit(0 if "engineMode" in data and "facts" in data and "institutionEn" in data["brief"] else 1)
except (OSError, ValueError, KeyError, TypeError):
    sys.exit(1)
PY
then
  print "工作台正在本机运行：http://127.0.0.1:$port"
  exit 0
fi

exec .venv/bin/python server.py --port "$port"
