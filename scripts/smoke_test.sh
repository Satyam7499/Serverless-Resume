#!/usr/bin/env bash
# Verify a deployed stack: every endpoint with the key (200), without the key (403), bad route (403/404).
# Usage: scripts/smoke_test.sh [stack-name]
set -uo pipefail
STACK=${1:-resume-api}
OUT() { aws cloudformation describe-stacks --stack-name "$STACK" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
BASE=$(OUT ApiBaseUrl)
KEY=$(aws apigateway get-api-key --api-key "$(OUT ApiKeyId)" --include-value --query value --output text)
fail=0

check() {  # check <expected-status> <path> [curl args...]
  local expected=$1 path=$2; shift 2
  local got; got=$(curl -s -o /dev/null -w '%{http_code}' "$@" "$BASE$path")
  if [[ $got == "$expected" ]]; then echo "PASS  $got  $path"; else echo "FAIL  $got (wanted $expected)  $path"; fail=1; fi
}

for path in /resume /resume/personal /resume/experience /resume/education /resume/skills /resume/projects; do
  check 200 "$path" -H "x-api-key: $KEY"
done
check 200 "/resume/skills?category=Languages" -H "x-api-key: $KEY"
check 404 "/resume/skills?category=nope"      -H "x-api-key: $KEY"
echo "--- security checks"
check 403 /resume                              # no API key
check 403 /resume -H "x-api-key: wrong-key"    # invalid API key
exit $fail
