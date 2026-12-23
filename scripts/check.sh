#!/usr/bin/env bash
# Everything to run before finishing a change: guardrails, then Blood's checks, lints, and tests.
# Usage: scripts/check.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
scripts/guardrails.sh
if [ -z "$(git ls-files -co --exclude-standard '*package.blood')" ]; then
  echo "No Blood packages yet, so there is nothing else to check."
  exit 0
fi
[ -x .cache/bin/blood ] || scripts/setup-blood.sh
for step in check lint test; do
  echo "blood $step"
  .cache/bin/blood "$step"
done
