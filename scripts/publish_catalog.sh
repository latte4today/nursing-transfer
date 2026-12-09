#!/usr/bin/env bash
set -euo pipefail

git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git add site/data
if git diff --cached --quiet; then
    echo 'changed=false' >> "$GITHUB_OUTPUT"
    exit 0
fi
git commit -m 'Refresh verified admissions data and record collection status'
git pull --rebase origin main
git push origin HEAD:main
echo 'changed=true' >> "$GITHUB_OUTPUT"
