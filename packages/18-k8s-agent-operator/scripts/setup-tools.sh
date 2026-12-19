#!/bin/sh
set -eu
target="${1:?Pass a private tools directory}"
mkdir -p "$target"
cd "$target"
curl --fail --location --silent --show-error --max-time 90 -o kind "https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-arm64"
# Digest from the v0.33.0 GitHub release asset metadata.
printf '%s  kind\n' '20022bee6cfcd5086cb7234d218e3454e6090022f2a8f55d1fa7fcf42c3867a2' | sha256sum -c -
curl --fail --location --silent --show-error --max-time 90 -o kubectl "https://dl.k8s.io/release/v1.36.4/bin/linux/arm64/kubectl"
curl --fail --location --silent --show-error --max-time 30 -o kubectl.sha256 "https://dl.k8s.io/release/v1.36.4/bin/linux/arm64/kubectl.sha256"
printf '%s  kubectl\n' "$(cat kubectl.sha256)" | sha256sum -c -
chmod 0755 kind kubectl
./kind version
./kubectl version --client
