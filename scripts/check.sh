#!/usr/bin/env bash
# Everything to run before finishing a change: guardrails, Blood's checks, lints and tests, the examples in the docs, then the samples.
# Usage: scripts/check.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
scripts/guardrails.sh
scripts/setup-blood.sh # Does nothing new when the pinned compiler is there already.
# Packages pinned in package.lock are fetched on first use, as in a fresh clone.
.cache/bin/blood pkg fetch
for step in check lint test; do
  echo "blood $step"
  .cache/bin/blood "$step"
done
echo "examples in the docs"
scripts/docs_examples.sh
echo "samples"
.cache/bin/blood build check_samples.main -o .cache/bin/check-samples
.cache/bin/check-samples samples
