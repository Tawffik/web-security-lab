#!/usr/bin/env bash
# patch-pipeline.sh — one finding in, one report out.
#
#   bash scripts/patch-pipeline.sh --finding s5-bola-order-read
#   bash scripts/patch-pipeline.sh --finding s10-upload-html
#
# It starts its own lab on port 3400 with a throwaway database, runs the seven
# stages, writes reports/<timestamp>-<finding>.md, and exits non-zero if any
# stage fails.
set -u
exec node "$(dirname "$0")/patch-pipeline.js" "$@"
