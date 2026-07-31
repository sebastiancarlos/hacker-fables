#!/usr/bin/env bash
set -euo pipefail

uv run --env-file .env hacker-press \
    --extra-css html:templates/novella-html.css \
    --extra-css pdf:templates/novella-pdf.css \
    --extra-filters man:filters/novella-man.lua \
    --extra-filters audio:filters/novella-audio.lua \
    "$@"

# Post-processing: pandoc's texinfo writer mangles the @kurt.shibainu handle
# (drops the period); restore it and rebuild .info.
texi="output-documents/hacker-fables.texi"
if [[ -f "$texi" ]]; then
    sed -i 's/@@kurtshibainu/@@kurt.shibainu/g' "$texi"
    makeinfo "$texi" -o "output-documents/hacker-fables.info"
fi
