#!/bin/sh
set -eu

DASHBOARD="${1:-soc}"

case "$DASHBOARD" in
    soc|ml|shap)
        ;;
    *)
        echo "Unknown dashboard: $DASHBOARD" >&2
        echo "Available: soc, ml, shap" >&2
        exit 1
        ;;
esac

cd /app

exec uv run --no-sync \
    --directory "/app/${DASHBOARD}-dashboard" \
    python -m app