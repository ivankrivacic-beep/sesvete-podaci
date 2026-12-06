#!/usr/bin/env bash
# Objavljuje jednu JSON datoteku na granu "data" (jedan jedini commit, bez povijesti).
# Upotreba: scripts/publish.sh out/planes.json
# Ostale datoteke na grani "data" ostaju netaknute.
set -euo pipefail

file="$1"
name="$(basename "$file")"
url="${PUBLISH_URL:-https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git}"
src="$(cd "$(dirname "$file")" && pwd)/$name"

for attempt in 1 2 3 4 5; do
  work="$(mktemp -d)"
  cd "$work"
  git init -q -b data
  git config user.name "data-bot"
  git config user.email "data-bot@users.noreply.github.com"
  git remote add origin "$url"

  lease="--force-with-lease=data:"          # grana još ne postoji
  if git fetch -q --depth=1 origin data 2>/dev/null; then
    git checkout -q FETCH_HEAD
    lease="--force-with-lease=data:$(git rev-parse FETCH_HEAD)"
  fi

  cp "$src" "./$name"
  git checkout -q --orphan publish
  git add -A
  git commit -q -m "Podaci: $name"

  if git push -q $lease origin publish:data; then
    echo "Objavljeno: $name"
    exit 0
  fi
  echo "Sukob pri objavi (pokušaj $attempt), ponavljam..."
  sleep $((attempt * 3))
done
echo "Objava nije uspjela." >&2
exit 1
