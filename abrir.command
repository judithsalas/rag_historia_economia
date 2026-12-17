#!/bin/sh
# macOS: doble clic para abrir la aplicación en el navegador. Para cerrarla, se cierra esta ventana.
cd "$(dirname "$0")" || exit 1
for base in "$HOME/miniforge3" "$HOME/miniconda3" "$HOME/anaconda3" /opt/miniconda3 /opt/anaconda3 /opt/homebrew/Caskroom/mini*/base; do
  if [ -x "$base/envs/rag/bin/python" ]; then
    exec "$base/envs/rag/bin/python" src/5_servir.py --abrir
  fi
done
echo "No encuentro el entorno «rag». Sigue la puesta en marcha del README."
