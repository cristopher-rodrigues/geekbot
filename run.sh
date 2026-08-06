#!/bin/bash
# Sem argumentos: usa o mês anterior automaticamente.
# Override manual: ./run.sh <month> <year>
cd "$(dirname "$0")"

# Carrega credenciais do .env (GEEKBOT_API_KEY, GEEKBOT_USER_ID)
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

read -r M Y < <(python3 -c "from datetime import date; d=date.today(); m=12 if d.month==1 else d.month-1; y=d.year-1 if d.month==1 else d.year; print(m,y)")
python geekbot-report.py --csv --month "${1:-$M}" --year "${2:-$Y}"
