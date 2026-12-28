#!/bin/bash
# Sign $APP with $IDENTITY, notarize it, staple it and zip it to $ZIP; writes sha256 to $GITHUB_OUTPUT.
# Notarizes with the App Store Connect key apple-signing exported (ASC_KEY_PATH, ASC_KEY_ID, ASC_ISSUER_ID).
set -euo pipefail
: "${APP:?}" "${ZIP:?}" "${IDENTITY:?}" "${ASC_KEY_PATH:?run apple-signing first}" "${ASC_KEY_ID:?}" "${ASC_ISSUER_ID:?}"

entitlements=()
[ -n "${ENTITLEMENTS:-}" ] && entitlements=(--entitlements "$ENTITLEMENTS")

# --deep signs nested code inside-out before the bundle; notarization requires the hardened runtime.
# The `+` form: macOS's bash 3.2 calls an empty array unbound under `set -u`.
codesign --force --deep --timestamp --options runtime ${entitlements[@]+"${entitlements[@]}"} --sign "$IDENTITY" "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

# ditto keeps the bundle's symlinks and permissions. The ticket is stapled into the .app, so zip it again after.
ditto -c -k --keepParent "$APP" "$ZIP"
xcrun notarytool submit "$ZIP" --key "$ASC_KEY_PATH" --key-id "$ASC_KEY_ID" --issuer "$ASC_ISSUER_ID" --wait
xcrun stapler staple "$APP"
rm "$ZIP"
ditto -c -k --keepParent "$APP" "$ZIP"
spctl --assess --type execute --verbose=2 "$APP"

echo "sha256=$(shasum -a 256 "$ZIP" | cut -d' ' -f1)" >>"$GITHUB_OUTPUT"
