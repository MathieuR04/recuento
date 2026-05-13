import os, re, csv, sys

actas_dir = sys.argv[1] if len(sys.argv) > 1 else 'data/actas'
out_dir   = sys.argv[2] if len(sys.argv) > 2 else 'data'

# Get all mesa IDs from filenames
files = sorted(f for f in os.listdir(actas_dir) if f.startswith('AEPRE') and f.endswith('.pdf'))
mesa_ids = [re.search(r'AEPRE(\d+)', f).group(1) for f in files]

parties = {
    'fuerza_popular':    'FUERZA POPULAR',
    'juntos_por_el_peru': 'JUNTOS POR EL PERÚ',
    'renovacion_popular': 'RENOVACIÓN POPULAR',
}

for slug, name in parties.items():
    path = os.path.join(out_dir, f'manual_{slug}.csv')
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['mesa_id', 'partido', 'votos_acta'])
        for mesa_id in mesa_ids:
            writer.writerow([mesa_id, name, ''])
    print(f"Created {path} ({len(mesa_ids)} rows)")
