#!/bin/bash
# CI signing material from GitHub secrets, and its removal.
#
#   signing.sh install   writes the API key, imports the distribution or
#                        Developer ID certificate, and Apple's Developer ID
#                        intermediate, into a throwaway keychain, and exports
#                        ASC_KEY_PATH / ASC_KEY_ID / ASC_ISSUER_ID and
#                        SIGNING_KEYCHAIN for later steps
#   signing.sh remove    deletes both (run it even when the job fails)
#
# Reads ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_P8 (the .p8 text),
# DIST_CERT_P12 (base64 of the .p12) and DIST_CERT_PASSWORD.
set -euo pipefail

work="${RUNNER_TEMP:?run inside GitHub Actions}"
keychain="$work/ci-signing.keychain-db"
key_path="$work/AuthKey_${ASC_KEY_ID:-none}.p8"

case "${1:-}" in
  install)
    : "${ASC_KEY_ID:?}" "${ASC_ISSUER_ID:?}" "${ASC_KEY_P8:?}"
    : "${DIST_CERT_P12:?}" "${DIST_CERT_PASSWORD:?}"

    umask 077
    printf '%s\n' "$ASC_KEY_P8" >"$key_path"

    keychain_password="$(uuidgen)"
    security create-keychain -p "$keychain_password" "$keychain"
    security set-keychain-settings -lut 21600 "$keychain"
    security unlock-keychain -p "$keychain_password" "$keychain"
    echo "$DIST_CERT_P12" | base64 --decode >"$work/dist.p12"
    security import "$work/dist.p12" -k "$keychain" -P "$DIST_CERT_PASSWORD" \
      -A -t cert -f pkcs12
    rm "$work/dist.p12"
    # Apple's Developer ID G2 intermediate, so a Developer ID identity chains to Apple's root on a Mac
    # that lacks it. From apple.com/certificateauthority; the hash check catches a corrupted file.
    ca="$(dirname "$0")/DeveloperIDG2CA.cer"
    ca_hash=f16cd3c54c7f83cea4bf1a3e6a0819c8aaa8e4a1528fd144715f350643d2df3a
    echo "$ca_hash  $ca" | shasum -a 256 -c - >/dev/null
    # A .p12 exported with its chain already brought it, and importing it twice fails.
    security find-certificate -a -Z "$keychain" | grep -i "$ca_hash" >/dev/null || security import "$ca" -k "$keychain"
    # codesign may use the key without a prompt.
    security set-key-partition-list -S apple-tool:,apple: -k "$keychain_password" "$keychain" >/dev/null
    # Searched first, the login keychain after it.
    existing=()
    while read -r line; do existing+=("$(echo "$line" | tr -d '"')"); done < <(security list-keychains -d user)
    security list-keychains -d user -s "$keychain" "${existing[@]}"

    {
      echo "ASC_KEY_PATH=$key_path"
      echo "ASC_KEY_ID=$ASC_KEY_ID"
      echo "ASC_ISSUER_ID=$ASC_ISSUER_ID"
      echo "SIGNING_KEYCHAIN=$keychain"
    } >>"$GITHUB_ENV"
    ;;
  remove)
    security delete-keychain "$keychain" 2>/dev/null || true
    rm -f "$work"/AuthKey_*.p8 "$work/dist.p12"
    ;;
  *)
    echo "usage: $0 install|remove" >&2
    exit 64
    ;;
esac
