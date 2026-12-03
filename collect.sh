#!/usr/bin/env bash
# Export a selected period from the local Ubuntu system journal.

set -euo pipefail
umask 077

if [[ $# -ne 3 ]]; then
    echo "Usage: bash collect.sh SINCE UNTIL OUTPUT.jsonl" >&2
    exit 2
fi

since=$1
until=$2
output=$3

if [[ "$output" != *.jsonl ]]; then
    echo "Error: the output filename must end with .jsonl" >&2
    exit 2
fi

if [[ -e "$output" || -L "$output" ]]; then
    echo "Error: output already exists. Choose a new filename." >&2
    exit 1
fi

mkdir -p -- "$(dirname -- "$output")"

temporary=$(mktemp -- "${output}.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT

echo "Exporting journal entries..."
echo "Since: $since"
echo "Until: $until"

sudo journalctl \
    --since="$since" \
    --until="$until" \
    --output=json \
    --no-pager \
    --quiet > "$temporary"

if [[ ! -s "$temporary" ]]; then
    echo "Error: no entries exported. Check the period and permissions." >&2
    exit 1
fi

records=$(wc -l < "$temporary")

# Publish without overwriting a file created during the export.
if ! ln -- "$temporary" "$output"; then
    echo "Error: could not save the export without overwriting." >&2
    exit 1
fi

echo "Saved: $output"
echo "Exported records: $records"
echo "Format: journalctl JSONL"