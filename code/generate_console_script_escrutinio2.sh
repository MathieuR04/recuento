#!/bin/bash
PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CSV1="$PROJECT/data/processed/table_id_with_acta.csv"
CSV2="$PROJECT/data/processed/table_id2_with_acta.csv"
ACTAS_DIR="$PROJECT/data/actas"
TEMPLATE="$PROJECT/code/download_actas_escrutinio_template.js"

for f in "$CSV1" "$CSV2" "$TEMPLATE"; do
  if [ ! -f "$f" ]; then
    echo "ERROR: No se encontró $f" >&2
    exit 1
  fi
done

IDS=$(python3 -c "
import pandas as pd, os, re

# IDs already downloaded (from filenames)
actas_dir = '$ACTAS_DIR'
downloaded = set()
for fname in os.listdir(actas_dir):
    m = re.match(r'AEPRE(\d{6})_ONPE\.pdf', fname)
    if m:
        downloaded.add(m.group(1))

# IDs from both CSVs
all_ids = set()
for csv_path in ['$CSV1', '$CSV2']:
    df = pd.read_csv(csv_path)
    if 'acta_id' in df.columns:
        ids = df['acta_id'].dropna().astype(str).str.strip()
        ids = ids[ids != '']
        all_ids.update(ids.str.zfill(6).tolist())

missing = sorted(all_ids - downloaded)
print('[\"' + '\",\"'.join(missing) + '\"]')
print(f'Total IDs: {len(all_ids)} | Already downloaded: {len(downloaded)} | To download: {len(missing)}', flush=True)
" 2>&1)

# Split the summary line from the JS array
JS_IDS=$(echo "$IDS" | head -1)
SUMMARY=$(echo "$IDS" | tail -1)
echo "$SUMMARY" >&2

sed "s|__MESA_IDS__|$JS_IDS|g" "$TEMPLATE"
