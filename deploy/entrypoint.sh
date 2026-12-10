#!/bin/sh
set -eu

DASHBOARD="${1:-soc}"

case "$DASHBOARD" in
    soc|ml|shap)
        ;;
    *)
        echo "Unknown dashboard: $DASHBOARD"
        echo "Available: soc, ml, shap"
        exit 1
        ;;
esac

PORT=""
case "$DASHBOARD" in
    soc) PORT=5001 ;;
    ml)  PORT=5002 ;;
    shap) PORT=5003 ;;
esac

cd /app

exec uv run --no-sync \
    --directory "/app/${DASHBOARD}-dashboard" \
    python -m app