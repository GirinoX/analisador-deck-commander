#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "Iniciando Lorem Commander Wireframe MVP em http://127.0.0.1:8088 ..."
exec python3 -m uvicorn wireframes_mvp.servidor_mvp:app --host 127.0.0.1 --port 8088
