#!/bin/bash
# Generates a browser console script to download RESOLUCIÓN PDFs
# for all mesa IDs that are missing post-recount official results.
#
# Usage: bash code/generate_console_script_resoluciones.sh | pbcopy

PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ANALYSIS="$PROJECT/data/recount_analysis.csv"
TEMPLATE="$PROJECT/code/download_resoluciones_template.js"

if [ ! -f "$ANALYSIS" ]; then
  echo "ERROR: No se encontró $ANALYSIS" >&2
  exit 1
fi

if [ ! -f "$TEMPLATE" ]; then
  echo "ERROR: No se encontró $TEMPLATE" >&2
  exit 1
fi

IDS=$(python3 -c "
import pandas as pd

df = pd.read_csv('$ANALYSIS')
df['mesa_id'] = df['mesa_id'].astype(str).str.zfill(6)

# Mesas where any party has missing post-recount votes
missing = df[df['votos_post_recount'].isna()]['mesa_id'].unique()
missing = sorted(set(missing))

print('[\"' + '\",\"'.join(missing) + '\"]')
print(f'Mesas con resultados oficiales pendientes: {len(missing)}', flush=True)
" 2>&1)

JS_IDS=$(echo "$IDS" | head -1)
SUMMARY=$(echo "$IDS" | tail -1)
echo "$SUMMARY" >&2

sed "s|__MESA_IDS__|$JS_IDS|g" "$TEMPLATE"
