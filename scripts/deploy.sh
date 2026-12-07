#!/usr/bin/env bash
# Build and deploy with AWS SAM, then print the API URL and key.   Usage: scripts/deploy.sh [stack-name]
set -euo pipefail
STACK=${1:-resume-api}
cd "$(dirname "$0")/.."

sam validate --lint
sam build
sam deploy --stack-name "$STACK" --resolve-s3 --capabilities CAPABILITY_IAM \
           --no-confirm-changeset --no-fail-on-empty-changeset

OUT() { aws cloudformation describe-stacks --stack-name "$STACK" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
KEY_ID=$(OUT ApiKeyId)
echo "Base URL : $(OUT ApiBaseUrl)"
echo "API key  : $(aws apigateway get-api-key --api-key "$KEY_ID" --include-value --query value --output text)"
echo "Next     : scripts/smoke_test.sh $STACK"
