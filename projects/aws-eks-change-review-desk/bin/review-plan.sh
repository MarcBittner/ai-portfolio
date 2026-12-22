#!/bin/sh
# Pipeline gate: terraform show -json tfplan | bin/review-plan.sh <account> [region] [tier]
# Exit 0 approve, 1 blocked or changes requested, 2 the review could not run.
set -eu
url=${REVIEW_URL:-http://localhost:8080}
account=${1:?usage: review-plan.sh <account> [region] [tier]}
out=$(curl -sS --fail-with-body -H 'Content-Type: application/json' --data-binary @- \
  "$url/api/review?account=$account&region=${2:-us-east-1}&tier=${3:-1}") || { printf '%s\n' "$out" >&2; exit 2; }
printf '%s\n' "$out" | jq -r .comment
[ "$(printf '%s' "$out" | jq -r .verdict)" = Approve ]
