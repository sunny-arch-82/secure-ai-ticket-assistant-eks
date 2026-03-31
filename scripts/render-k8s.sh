#!/usr/bin/env bash
set -euo pipefail

: "${AWS_REGION:?AWS_REGION is required}"
: "${ECR_IMAGE_URI:?ECR_IMAGE_URI is required}"
: "${IRSA_ROLE_ARN:?IRSA_ROLE_ARN is required}"
: "${DYNAMODB_TABLE:=ai-ticket-history}"
: "${BEDROCK_MODEL_ID:=amazon.nova-lite-v1:0}"

TARGET_DIR="rendered"
mkdir -p "$TARGET_DIR"

sed \
  -e "s|us-east-1|${AWS_REGION}|g" \
  -e "s|ai-ticket-history|${DYNAMODB_TABLE}|g" \
  -e "s|amazon.nova-lite-v1:0|${BEDROCK_MODEL_ID}|g" \
  k8s/configmap.yaml > "$TARGET_DIR/configmap.yaml"

sed \
  -e "s|REPLACE_WITH_IRSA_ROLE_ARN|${IRSA_ROLE_ARN}|g" \
  k8s/serviceaccount.yaml > "$TARGET_DIR/serviceaccount.yaml"

sed \
  -e "s|REPLACE_WITH_ECR_IMAGE_URI|${ECR_IMAGE_URI}|g" \
  k8s/deployment.yaml > "$TARGET_DIR/deployment.yaml"

cp k8s/namespace.yaml "$TARGET_DIR/namespace.yaml"
cp k8s/service.yaml "$TARGET_DIR/service.yaml"
cp k8s/ingress.yaml "$TARGET_DIR/ingress.yaml"
cp k8s/hpa.yaml "$TARGET_DIR/hpa.yaml"
cp k8s/networkpolicy.yaml "$TARGET_DIR/networkpolicy.yaml"

echo "Rendered manifests in ${TARGET_DIR}/"
