#!/bin/bash
# Renders poster/poster.html with headless Chrome.
#   poster/poster.pdf        print file, 610 x 850 mm
#   poster/poster.png        3603 x 5020 px, for the NeurIPS virtual-poster upload
#   poster/thumbnail.png     640 px tall preview
#   poster/build/dom.html    the page after its scripts ran, read by check_numbers.py
# Uses a throwaway Chrome profile so it never touches the normal browser session.
set -euo pipefail
cd "$(dirname "$0")"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROFILE="$(mktemp -d)"
trap 'rm -rf "$PROFILE"' EXIT
URL="file://$PWD/poster.html"
COMMON=(--headless --disable-gpu --hide-scrollbars --user-data-dir="$PROFILE" --virtual-time-budget=20000)
mkdir -p build

"$CHROME" "${COMMON[@]}" --window-size=2306,3213 --dump-dom "$URL" > build/dom.html 2>/dev/null
"$CHROME" "${COMMON[@]}" --no-pdf-header-footer --print-to-pdf="$PWD/poster.pdf" "$URL" 2>/dev/null
"$CHROME" "${COMMON[@]}" --window-size=2306,3213 --force-device-scale-factor=1.5625 \
  --screenshot="$PWD/poster.png" "$URL" 2>/dev/null
sips -Z 640 poster.png --out thumbnail.png >/dev/null

# The page writes its own layout check onto <body data-check="...">.
grep -o 'data-check="[^"]*"' build/dom.html
grep -o 'data-layout="[^"]*"' build/dom.html
