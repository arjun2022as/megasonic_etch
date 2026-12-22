#!/bin/bash
# Set B1 (Schlichting F1 + F3 streaming in the resolved cell): submit cases of cases_streaming.csv matching a pattern.
#   bash submit_streaming.sh '^B1_R15_flat$' --setup-only   # smoke test first (1 h), results/B1_R15_flat_test
#   bash submit_streaming.sh '^B1_'                         # all four cases
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs
PATTERN=${1:?usage: bash submit_streaming.sh <pattern> [run_streaming.py args]}
shift
tail -n +2 cases_streaming.csv | while IFS=, read -r case walltime _; do
    [[ "$case" =~ $PATTERN ]] || continue
    if [[ " $* " == *" --setup-only "* ]]; then walltime=01:00:00; fi
    sbatch --job-name="$case" --time="$walltime" run_streaming.slurm "$case" "$@"
done
