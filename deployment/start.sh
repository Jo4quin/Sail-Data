#!/bin/sh
set -eu
node frontend/scripts/verify_library.mjs --require-maneuvers
exec node frontend/scripts/serve.mjs --dist
