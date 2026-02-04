# Semantic Router Configurator MCP Server

This project deploys an MCP server that makes changes to a semantic router configuration YAML file. It is based on the [mcp-httpbin example](https://github.com/antonioberben/kagent-examples/tree/main/mcp-servers/mcp-httpbin) and provides tools for managing semantic router configurations through the Model Context Protocol.

## Features

The MCP server exposes the following tools for managing semantic router configurations:

- **get_config()**: Get the current semantic router configuration
- **list_routes()**: List all configured routes
- **add_route(name, description, utterances, handler)**: Add a new route
- **update_route(name, description, utterances, handler)**: Update an existing route
- **delete_route(name)**: Delete a route
- **update_model_config(model_type, provider, model)**: Update embedding or LLM model configuration
- **set_threshold(threshold)**: Set the similarity threshold for route matching
- **reset_to_initial_config()**: Reset configuration to initial state

## Architecture

The server is designed to run in Kubernetes with:
- An **initial configuration** loaded from a ConfigMap (`initial-configuration`)
- A **final configuration** stored in an emptyDir volume (`final-config`) that can be shared with other pods
- Changes are made to the final configuration while preserving the initial configuration

## Local Development

### Prerequisites

- Python 3.11+
- pip

### Run Locally

1. Create and activate a virtualenv:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -U pip
   pip install -r requirements.txt
   ```

3. (Optional) Set custom configuration paths:
   ```bash
   export INITIAL_CONFIG_PATH="/path/to/initial/semantic-router.yaml"
   export FINAL_CONFIG_PATH="/path/to/final/semantic-router.yaml"
   ```

4. Start the MCP server:
   ```bash
   python main.py
   ```

The server will run on `http://localhost:8080`. The MCP endpoint is available at `http://localhost:8080/mcp`.

### Test the Server

Use the MCP inspector to test the server:

```bash
npx @modelcontextprotocol/inspector --log-level debug --server-url http://localhost:8080/mcp
```

## Docker

### Build the Image

```bash
export MY_REPO_NAME=[your-docker-repo]
docker buildx build --platform linux/amd64,linux/arm64 -t ${MY_REPO_NAME}/semantic-router-configurator-mcp:latest --push .
```

### Run with Docker

```bash
docker run --rm -p 8080:8080 ${MY_REPO_NAME}/semantic-router-configurator-mcp:latest
```

## Kubernetes Deployment

The `manifest/` folder contains Kubernetes resources for deploying the MCP server.

### Deploy to Kubernetes

1. Apply the ConfigMap with the initial configuration:
   ```bash
   kubectl apply -f manifest/configmap.yaml
   ```

2. Deploy the MCP server:
   ```bash
   kubectl apply -f manifest/deployment.yaml
   ```

3. Create the Service:
   ```bash
   kubectl apply -f manifest/service.yaml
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

### Sharing Configuration with Other Pods

To share the configuration with another pod, you can:

1. Use a shared emptyDir volume in a multi-container pod
2. Use a PersistentVolumeClaim instead of emptyDir for persistence
3. Mount the same volume in multiple containers

Example multi-container pod configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: semantic-router-system
spec:
  containers:
  - name: mcp-server
    image: semantic-router-configurator-mcp:latest
    volumeMounts:
    - name: final-config
      mountPath: /config/final
  - name: semantic-router
    image: your-semantic-router:latest
    volumeMounts:
    - name: final-config
      mountPath: /config
      readOnly: true
  volumes:
  - name: final-config
    emptyDir: {}
```

## Example Usage

### Adding a New Route

Using the MCP server, you can add a new route:

```json
{
  "tool": "add_route",
  "arguments": {
    "name": "customer_support",
    "description": "Handle customer service inquiries",
    "utterances": [
      "I need help with my account",
      "How do I reset my password?",
      "I have a billing question"
    ],
    "handler": "support_function"
  }
}
```

### Updating Model Configuration

Update the embedding model:

```json
{
  "tool": "update_model_config",
  "arguments": {
    "model_type": "embedding",
    "provider": "openai",
    "model": "text-embedding-3-large"
  }
}
```

## License

Apache 2.0
