#!/bin/bash
mkdir -p output
# Write Helm render to temp file
cat <&0 > /tmp/helm-manifests.yaml
# Substitute environment variable in kustomization before building
export SEMANTIC_ROUTER_MCP_IMAGE="${SEMANTIC_ROUTER_MCP_IMAGE:-semantic-router-configurator-mcp:latest}"
sed -i.bak "s|<my-mcp-image>|${SEMANTIC_ROUTER_MCP_IMAGE}|g" manifests/kustomization.yaml
# Copy Helm render to manifests/ for kustomize to process
cp /tmp/helm-manifests.yaml manifests/helm-render.yaml
# Build and output
kustomize build manifests | tee output/manifests.yaml
# Restore original kustomization
mv manifests/kustomization.yaml.bak manifests/kustomization.yaml