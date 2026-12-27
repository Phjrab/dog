#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
npm install --prefix "$work" --ignore-scripts --no-fund --no-audit three@0.180.0 esbuild@0.25.11
NODE_PATH="$work/node_modules" "$work/node_modules/.bin/esbuild" orbit.js --bundle --format=iife --global-name=MomoRig --minify --outfile=../static/orbit.js
NODE_PATH="$work/node_modules" "$work/node_modules/.bin/esbuild" stage.js --bundle --format=iife --global-name=MomoStage --minify --outfile=../static/stage.js
