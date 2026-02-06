# Semantic Router Configurator MCP Server

This project deploys an MCP server as a sidecar for the semantic router that makes changes to a semantic router configuration YAML file. Provides tools for managing semantic router configurations through the Model Context Protocol.

## Architecture

The server is designed to run in Kubernetes with:
- An **initial configuration** loaded from a ConfigMap (`initial-configuration`)
- A **final configuration** stored in an emptyDir volume (`final-config`) that can be shared with other pods
- Changes are made to the final configuration while preserving the initial configuration.

The MCP server is installed during the semantic router Helm deployment and runs as a sidecar container in the same pod, allowing it to modify the configuration file that the semantic router uses.

The semantic router does not persist a configmap with the configuration anymore. It is the MCP server that is responsible for writing the configuration file that the semantic router will read. This allows the MCP server to manage the configuration lifecycle.

## Local Development

### Prerequisites

- Python 3.11+
- pip


## Kubernetes Deployment

### Deploy with Helm

First, build and push the MCP server image:

```bash
export SEMANTIC_ROUTER_MCP_IMAGE_REPO="[yourimage-repo]"
export SEMANTIC_ROUTER_MCP_IMAGE_TAG="[tag]"
export SEMANTIC_ROUTER_IMAGE_REPO="[yourimage-repo-with-agentgateway-support]"
export SEMANTIC_ROUTER_IMAGE_TAG="[tag-with-agentgateway-support]"
```

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t ${SEMANTIC_ROUTER_MCP_IMAGE_REPO}:${SEMANTIC_ROUTER_MCP_IMAGE_TAG} --push .
```

Then install kustomize if you don't have it. This is needed for the post-renderer to modify the Helm chart before deployment:

```bash
brew install kustomize
```

Deploy the semantic router with the MCP server sidecar:



```bash
helm upgrade -i semantic-router oci://ghcr.io/vllm-project/charts/semantic-router \
--version v0.0.0-latest \
--namespace vllm-semantic-router-system  \
--create-namespace   \
--set image.repository=${SEMANTIC_ROUTER_IMAGE_REPO} \
--set image.tag=${SEMANTIC_ROUTER_IMAGE_TAG} \
--set config.classifier.pii_model.pii_mapping_path="models/pii_classifier_modernbert-base_presidio_token_model/label_mapping.json" \
--set image.pullPolicy=Always \
--post-renderer ./scripts/kustomize-wrapper.sh \
-f ./helm/values.yaml
```

To expose the MCP server as a LoadBalancer service, apply the following manifest:

```bash
kubectl apply -f manifests/semantic-router-mcp-service.yaml
```

### Configuration Volumes

The deployment uses two volumes:

1. **initial-config**: A read-only volume mounted from the `initial-configuration` ConfigMap
   - Path: `/config/initial/semantic-router.yaml`
   - Purpose: Provides the baseline configuration

2. **final-config**: An emptyDir volume for the working configuration
   - Path: `/config/final/semantic-router.yaml`
   - Purpose: Stores modified configuration that can be shared with other pods
   - Can be mounted by other pods in the same deployment to read the updated configuration

### Sharing Configuration with Semantic Router Pod

The MCP server and semantic router are deployed together in the same pod:

## Example Usage

Open a terminal and port-forward the MCP server service or use the Loadbalancer service.

```bash
export SEM_ROUTER_ADDRESS=$(kubectl get svc -n vllm-semantic-router-system semantic-router-mcp -o jsonpath="{.status.loadBalancer.ingress[0]['hostname','ip']}")
echo $SEM_ROUTER_ADDRESS
```

Open npx inspector and connect to the MCP server:

```bash
npx @modelcontextprotocol/inspector --log-level debug --server-url http://$SEM_ROUTER_ADDRESS:8081/mcp
```

Then click on the "Connect" button in the inspector UI to connect to the MCP server. You should see the initial configuration loaded in the inspector.

And then to the Tools tab and click on "List Tools" to see the tools defined in the configuration. Use a tool to update the configuration and see the changes reflected in the Semantic Router pod.
