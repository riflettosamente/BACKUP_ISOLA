#!/usr/bin/env bash
# Ciclo di consegna della preview (PREVIEW.md §5), sempre insieme:
#   python3 tools/registro.py   # rigenera registro.json + src/data/registro.ts (+ verifica_pari)
#   npx vite build              # compila la preview in dist/index.html (file unico)
#   cp dist/index.html public/preview.html   # la serve Next su /preview.html
# Poi: npm run build  (build di piattaforma, resta Next)
set -euo pipefail
cd "$(dirname "$0")/.."

export PYTHONDONTWRITEBYTECODE=1
python3 tools/registro.py
npx vite build
mkdir -p public
cp dist/index.html public/preview.html

echo
echo "preview.html: $(stat -c%s public/preview.html) B  (rigenerato $(date '+%H:%M:%S'))"
echo "prossimo passo: npm run build"
