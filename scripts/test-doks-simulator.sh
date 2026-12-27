#!/usr/bin/env bash
# Exercise this checkout's DOKS module with a pinned DigitalPuddle test runner.
set -euo pipefail
cd "$(dirname "$0")/.."
revision=acca8d486af025682a4530da9b6691e8a7549aa8
module="$PWD/infra/modules/doks"
mkdir -p target
runner=$(mktemp -d "$PWD/target/doks.XXXXXXXX")
trap 'rm -rf -- "$runner"' EXIT
git init --bare --quiet "$runner/source.git"
git -C "$runner/source.git" fetch --quiet --depth=1 \
  https://github.com/leynos/digitalpuddle.git "$revision"
test "$(git -C "$runner/source.git" rev-parse FETCH_HEAD)" = "$revision"
git -C "$runner/source.git" archive "$revision" | tar -x -C "$runner"
cd "$runner"
bun install --production --frozen-lockfile --ignore-scripts
DRIVER="${DOKS_DRIVER:-fixture}" bash scripts/doks-acceptance.sh "$module"
