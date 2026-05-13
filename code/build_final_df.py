"""
build_final_df.py
=================
Merges manual vote counts (pre-recount) with official results (post-recount)
to produce the final analysis dataset.

Run: python3 build_final_df.py
"""

import pandas as pd
from pathlib import Path

# ── Load manual CSVs (pre-recount, from actas de escrutinio) ──────────────────
manual_files = [
    'data/manual_fuerza_popular.csv',
    'data/manual_juntos_por_el_peru.csv',
    'data/manual_renovacion_popular.csv',
]

manual = pd.concat([pd.read_csv(f) for f in manual_files], ignore_index=True)
manual['mesa_id'] = manual['mesa_id'].astype(str).str.zfill(6)
manual['votos_acta'] = pd.to_numeric(manual['votos_acta'], errors='coerce')
manual = manual.rename(columns={'partido': 'partido_nombre', 'votos_acta': 'votos_pre_recount'})

# ── Load official results (post-recount) from parquet ────────────────────────
PARTIES = ['FUERZA POPULAR', 'JUNTOS POR EL PERÚ', 'RENOVACIÓN POPULAR']
mesa_ids = manual['mesa_id'].unique().tolist()

official = pd.read_parquet(
    '/Users/mathieurojas/Documents/datapol/peru/actas/actas_resultados.parquet',
    filters=[
        ('id_eleccion', '=', 10),
        ('partido_nombre', 'in', PARTIES),
        ('codigo_mesa', 'in', mesa_ids),
    ]
)
official = official[['codigo_mesa', 'partido_nombre', 'votos']].copy()
official = official.rename(columns={
    'codigo_mesa':   'mesa_id',
    'votos':         'votos_post_recount',
})

# ── Merge ─────────────────────────────────────────────────────────────────────
df = manual.merge(official, on=['mesa_id', 'partido_nombre'], how='left')

# ── Compute delta ─────────────────────────────────────────────────────────────
df['delta'] = df['votos_post_recount'] - df['votos_pre_recount']
df['delta_pct'] = (df['delta'] / df['votos_pre_recount'].replace(0, float('nan'))) * 100

# ── Save ──────────────────────────────────────────────────────────────────────
out = 'data/recount_analysis.csv'
df.to_csv(out, index=False, encoding='utf-8')
print(f"Saved {len(df)} rows → {out}")
print(f"\nCoverage: {df['votos_pre_recount'].notna().sum()}/{len(df)} pre-recount filled")
print(f"          {df['votos_post_recount'].notna().sum()}/{len(df)} post-recount available")

# ── Quick summary ─────────────────────────────────────────────────────────────
print("\n── Mean delta by party ──")
print(df.groupby('partido_nombre')['delta'].agg(['mean','median','sum','count']).round(2))

print("\n── Mesas where delta != 0 ──")
changed = df[df['delta'] != 0].sort_values('delta', ascending=False)
print(changed[['mesa_id','partido_nombre','votos_pre_recount','votos_post_recount','delta']].to_string(index=False))
