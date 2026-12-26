#!/usr/bin/env bash
# Download immutable simulator sources into an isolated, short-lived workspace.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export SIM_ROOT="$work" NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
simulacat=ce66ceb2f05582dd2502f345a5ddd05b2e305618

fetch_scenario() {
    local repo=$1 commit=$2 name=$3 checksum=$4
    curl -fsSL --retry 3 --max-time 120 \
        "https://raw.githubusercontent.com/leynos/$repo/$commit/src/$name.ts" \
        -o "$work/$name.ts"
    echo "$checksum  $work/$name.ts" | sha256sum --check
}

fetch_scenario simulacat-core e39783a34c398c5f217a2ff5aa003c5fb0a35069 release-assets 2bae27720dfdd68a0f59e59bc16600fbd1c45df140271ec22e6a6680d4625a62
(
    cd "$work"
    echo '{"private":true,"dependencies":{"zod":"4.6.7"}}' >package.json
    bun install --ignore-scripts
)
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
uv run --no-project --python 3.13 --with pytest --with plumbum \
    --with "simulacat @ git+https://github.com/leynos/simulacat.git@$simulacat" \
    python -m pytest -c /dev/null -p no:cacheprovider integration "$@"
