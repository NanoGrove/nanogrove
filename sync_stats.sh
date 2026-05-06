#!/bin/bash
cd /home/jphuber/nanogrove-data || exit 1
/home/jphuber/garden-env/bin/python /home/jphuber/generate_stats.py
if ! git diff --quiet stats.json 2>/dev/null; then
    git add stats.json
    git commit -m "sync $(date -u +%H:%M)"
    git push
    echo "Pushed"
else
    echo "No changes"
fi
