#!/bin/sh
# Writes what the application serves of the identity: the favicon and the logotype as they are, the icons
# as bitmaps, and the two typefaces cut down to the characters the interface uses.
#
# Run from the repository root, after build-logo.mjs:
#   CHROME=/path/to/chromium sh brand/tools/export-app-assets.sh [output-dir]
#
# It needs a Chromium to draw the bitmaps, and uv to run fonttools. The output goes to frontend/public
# unless another directory is named.
set -eu

here=$(cd "$(dirname "$0")/.." && pwd)
out=${1:-"$here/../frontend/public"}
: "${CHROME:?set CHROME to a Chromium or Chrome executable}"
mkdir -p "$out/brand" "$out/icons" "$out/fonts"
out=$(cd "$out" && pwd)

cp "$here/logo/favicon.svg" "$out/favicon.svg"
cp "$here/logo/goodfood.svg" "$out/brand/goodfood.svg"

# An icon of a given size, in pixels, drawn from the full-bleed square.
page=$(mktemp --suffix=.html)
trap 'rm -f "$page"' EXIT
for size in 180 192 512; do
    printf '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:transparent}img{display:block}</style><img src="file://%s" width="%s" height="%s">' \
        "$here/logo/icon.svg" "$size" "$size" > "$page"
    "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-color-profile=srgb \
        --allow-file-access-from-files --default-background-color=00000000 --force-device-scale-factor=1 \
        --window-size="$size,$size" --screenshot="$out/icons/icon-$size.png" "file://$page" > /dev/null 2>&1
done

# Basic Latin, Latin-1, dashes, quotation marks, the ellipsis and the euro sign: what Spanish needs.
characters="U+0020-007E,U+00A0-00FF,U+2010-2015,U+2018-201E,U+2026,U+20AC"
subset() { # subset <family folder> <file> <name>
    uv run --quiet --with fonttools --with brotli pyftsubset "$here/fonts/$1/$2" --unicodes="$characters" \
        --flavor=woff2 --layout-features='*' --output-file="$out/fonts/$3.woff2"
    cp "$here/fonts/$1/OFL.txt" "$out/fonts/$3-OFL.txt"
}
subset besley 'Besley[wght].ttf' besley
subset albert-sans 'AlbertSans[wght].ttf' albert-sans

echo "app assets in $out: favicon.svg, brand/goodfood.svg, icons/icon-{180,192,512}.png, fonts/{besley,albert-sans}.woff2"
