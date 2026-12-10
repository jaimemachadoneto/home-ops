#!/usr/bin/env bash
# Unit tests of the backup alerts: the Postgres (CNPG) alerts of
# kubernetes/components/cnpg/base and the NAS alerts of kube-prometheus-stack.
# The script renders the rules, puts the cluster name obsidian-mcp in place of
# ${CNPG_NAME:=${APP}} (Flux does that in the cluster), and runs
# `promtool test rules` with the tests in tests/backup-alerts. It does not
# connect to the cluster. Run it by hand or with `just test-backup-alerts`.
# Needs: kustomize, yq and promtool (nix shell nixpkgs#prometheus.cli).
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

# A component cannot be built alone: a kustomization that only uses it can.
# kustomize refuses an absolute path to a component.
mkdir -p "${work}/cnpg"
component="$(realpath --relative-to="${work}/cnpg" "${root}/kubernetes/components/cnpg/base")"
cat >"${work}/cnpg/kustomization.yaml" <<EOF
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
components:
  - ${component}
EOF
# shellcheck disable=SC2016 # The text ${...} is literal: Flux replaces it.
kustomize build --load-restrictor LoadRestrictionsNone "${work}/cnpg" |
  yq 'select(.kind == "PrometheusRule") | .spec' |
  sed 's/\${CNPG_NAME:=\${APP}}/obsidian-mcp/g' >"${work}/cnpg.rules.yaml"

yq '.spec' "${root}/kubernetes/apps/observability/kube-prometheus-stack/app/prometheusrules/nas.yaml" \
  >"${work}/nas.rules.yaml"

cp "${root}"/tests/backup-alerts/*.test.yaml "${work}/"
cd "${work}"
promtool check rules cnpg.rules.yaml nas.rules.yaml
promtool test rules ./*.test.yaml
