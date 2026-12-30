#!/usr/bin/env bash
set -euo pipefail

mkdir work
cd work
cp -R /src/{src,package.blood,LICENSE} .
blood check
blood lint
blood build -o enclos

# The CLI suite checks the unpacked binary's exact output against VERSION.
output=$(./enclos --version)
if [[ ! $output =~ ^enclos\ ([0-9]+\.[0-9]+\.[0-9]+(-dev)?)$ ]]; then
    echo "Unexpected version: $output" >&2
    exit 1
fi
version=${BASH_REMATCH[1]}
if [[ $GITHUB_REF_TYPE == tag && $GITHUB_REF_NAME != "v$version" ]]; then
    echo "Expected tag v$version, got $GITHUB_REF_NAME" >&2
    exit 1
fi

cpu=$(readelf -n enclos | awk -F': ' '/x86 ISA needed:/ {print $NF}')
# Packed relative relocations require glibc 2.36 even with older symbol versions.
glibc=$(readelf --version-info enclos | awk '
    /Name: GLIBC_ABI_DT_RELR / {print "2.36"}
    /Name: GLIBC_[0-9]/ {print substr($3, 7)}
' | sort -V | tail -1)
{
    echo "$output"
    echo "Source: $GITHUB_SHA"
    blood --version
    clang --version | head -1
    echo "Minimum Git: 2.46.0"
    echo "Minimum CPU: ${cpu:?missing x86 ISA note}"
    echo "Minimum glibc: ${glibc:?missing glibc requirements}"
} | tee /dist/metadata.txt

archive="enclos-$version-linux-x64.tar.gz"
tar -czf "/dist/$archive" enclos LICENSE
cd /dist
sha256sum "$archive" > SHA256SUMS
