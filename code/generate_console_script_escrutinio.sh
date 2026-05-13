#!/bin/bash
PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CSV="$PROJECT/data/processed/table_id_with_acta.csv"
TEMPLATE="$PROJECT/code/download_actas_escrutinio_template.js"

if [ ! -f "$CSV" ]; then
  echo "ERROR: No se encontró $CSV" >&2
  exit 1
fi

IDS=$(python3 -c "
import pandas as pd
df = pd.read_csv('$CSV')
ids = df['acta_id'].dropna().astype(str).str.zfill(6).tolist()
print('[\"' + '\",\"'.join(ids) + '\"]')
")

sed "s|__MESA_IDS__|$IDS|g" "$TEMPLATE"
