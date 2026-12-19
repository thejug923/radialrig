#!/bin/sh
# Sign one file with the owner's Azure Artifact Signing certificate, on
# Linux. The counterpart of sign.ps1, for an installer cross-built there.
#
# The bundler calls this with one file path, once for each file it
# signs. Run it alone the way the bundler runs it, from app/src-tauri:
#
#   sh installer/sign.sh <file>
#
# Jsign signs, against the account, certificate profile and endpoint in
# signing.json. It has no login of its own, so this script asks the
# Azure CLI's login for a short-lived access token and hands it over in
# Jsign's environment, never on a command line and never printed.
#
# A refusal writes one sentence to standard error and exits 1, which
# fails the build.

stop() {
    echo "$1" >&2
    exit 1
}

[ $# -eq 1 ] || stop "Name one file to sign: sh installer/sign.sh <file>."

metadata="$(dirname "$0")/signing.json"
[ -f "$metadata" ] || stop "No signing.json beside this script at $metadata."

field() {
    sed -n "s/.*\"$1\": *\"\([^\"]*\)\".*/\1/p" "$metadata"
}
endpoint=$(field Endpoint)
account=$(field CodeSigningAccountName)
profile=$(field CertificateProfileName)
[ -n "$endpoint" ] && [ -n "$account" ] && [ -n "$profile" ] ||
    stop "signing.json must state Endpoint, CodeSigningAccountName and CertificateProfileName."

command -v jsign >/dev/null ||
    stop "No jsign on PATH: install Jsign 7 or later, which signs through Azure."
command -v az >/dev/null ||
    stop "No Azure CLI on PATH: install it and run 'az login' as an account that holds the Artifact Signing Certificate Profile Signer role."

JSIGN_ACCESS=$(az account get-access-token \
    --resource https://codesigning.azure.net \
    --query accessToken --output tsv) && [ -n "$JSIGN_ACCESS" ] ||
    stop "The Azure CLI gave no access token: run 'az login' as an account that holds the Artifact Signing Certificate Profile Signer role."
export JSIGN_ACCESS

# SHA-256 both ways, and the Microsoft timestamp server. The certificate
# lives three days; the timestamp is what keeps the signature valid after
# it expires. --replace because SignTool, on Windows, replaces too.
jsign --storetype TRUSTEDSIGNING --keystore "${endpoint#https://}" \
    --storepass env:JSIGN_ACCESS --alias "$account/$profile" \
    --alg SHA-256 --tsaurl http://timestamp.acs.microsoft.com \
    --tsmode RFC3161 --replace "$1" ||
    stop "Jsign failed signing $1: the lines above say why."
