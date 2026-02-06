from fastmcp import FastMCP, Context
from fastmcp.server.dependencies import get_http_headers
import os
import yaml
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

logging.basicConfig(level=logging.INFO)

# Configuration file paths
INITIAL_CONFIG_PATH = os.environ.get("INITIAL_CONFIG_PATH", "/config/initial/semantic-router.yaml")
FINAL_CONFIG_PATH = os.environ.get("FINAL_CONFIG_PATH", "/config/final/semantic-router.yaml")
CONFIG_MAP_NAME = os.environ.get("CONFIG_MAP_NAME", "semantic-router-config")
CONFIG_MAP_NAMESPACE = os.environ.get("CONFIG_MAP_NAMESPACE", "vllm-semantic-router-system")

mcp = FastMCP("Semantic Router Configurator MCP Server")


def is_kubernetes() -> bool:
    """Check if running inside a Kubernetes cluster."""
    return "KUBERNETES_SERVICE_HOST" in os.environ


def update_configmap(config: Dict[str, Any]) -> None:
    """Update ConfigMap in Kubernetes with the current configuration (config.yaml only)."""
    if not is_kubernetes():
        logging.info("Not running in Kubernetes, skipping ConfigMap update")
        return
    
    try:
        from kubernetes import client, config as k8s_config
        
        # Load in-cluster configuration
        k8s_config.load_incluster_config()
        v1 = client.CoreV1Api()
        
        # Prepare config data
        config_yaml = yaml.dump(config, default_flow_style=False, sort_keys=False)
        
        # Get the ConfigMap
        try:
            cm = v1.read_namespaced_config_map(CONFIG_MAP_NAME, CONFIG_MAP_NAMESPACE)
            
            # Preserve other keys, only update config.yaml
            if "config.yaml" not in cm.data:
                logging.warning(f"config.yaml key not found in ConfigMap {CONFIG_MAP_NAME}")
            
            cm.data["config.yaml"] = config_yaml
            v1.patch_namespaced_config_map(CONFIG_MAP_NAME, CONFIG_MAP_NAMESPACE, cm)
            logging.info(f"Successfully updated config.yaml in ConfigMap {CONFIG_MAP_NAME}/{CONFIG_MAP_NAMESPACE}")
            
        except client.exceptions.ApiException as e:
            if e.status == 404:
                logging.warning(f"ConfigMap {CONFIG_MAP_NAME} not found in namespace {CONFIG_MAP_NAMESPACE}")
            else:
                logging.error(f"Failed to update ConfigMap: {e}")
    except ImportError:
        logging.warning("kubernetes client not installed, skipping ConfigMap update")
    except Exception as e:
        logging.error(f"Error updating ConfigMap: {e}")


def load_config() -> Dict[str, Any]:
    """Load the current semantic router configuration."""
    config_path = FINAL_CONFIG_PATH if os.path.exists(FINAL_CONFIG_PATH) else INITIAL_CONFIG_PATH
    
    if not os.path.exists(config_path):
        logging.warning(f"Configuration file not found at {config_path}")
        return {"routes": [], "models": {}, "threshold": 0.7}
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    logging.info(f"Loaded configuration from {config_path}")
    return config


def save_config(config: Dict[str, Any]) -> None:
    """Save the configuration to the final config path and update ConfigMap if in Kubernetes."""
    # Ensure the directory exists
    os.makedirs(os.path.dirname(FINAL_CONFIG_PATH), exist_ok=True)
    
    with open(FINAL_CONFIG_PATH, 'w') as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)
    
    logging.info(f"Saved configuration to {FINAL_CONFIG_PATH}")
    
    # Update ConfigMap in Kubernetes
    update_configmap(config)


@mcp.tool()
async def get_config(ctx: Context) -> Dict[str, Any]:
    """
    Get the current semantic router configuration.
    Returns the entire configuration as a dictionary.
    """
    logging.info("Getting semantic router configuration")
    config = load_config()
    return config


@mcp.tool()
async def list_routes(ctx: Context) -> List[Dict[str, Any]]:
    """
    List all configured routes in the semantic router.
    Returns a list of route configurations.
    """
    logging.info("Listing all routes")
    config = load_config()
    routes = config.get("routes", [])
    return routes


@mcp.tool()
async def add_route(
    ctx: Context,
    name: str,
    description: str,
    utterances: List[str],
    handler: str
) -> Dict[str, Any]:
    """
    Add a new route to the semantic router configuration.
    
    Args:
        name: Name of the route
        description: Description of what the route handles
        utterances: List of example utterances for this route
        handler: Handler function name for this route
    
    Returns:
        The updated configuration
    """
    logging.info(f"Adding route: {name}")
    config = load_config()
    
    # Initialize routes list if it doesn't exist
    if "routes" not in config:
        config["routes"] = []
    
    # Check if route already exists
    existing_route = next((r for r in config["routes"] if r.get("name") == name), None)
    if existing_route:
        return {"error": f"Route '{name}' already exists. Use update_route to modify it."}
    
    # Add new route
    new_route = {
        "name": name,
        "description": description,
        "utterances": utterances,
        "handler": handler
    }
    config["routes"].append(new_route)
    
    save_config(config)
    return {"success": True, "route": new_route, "total_routes": len(config["routes"])}


@mcp.tool()
async def update_route(
    ctx: Context,
    name: str,
    description: Optional[str] = None,
    utterances: Optional[List[str]] = None,
    handler: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update an existing route in the semantic router configuration.
    Only provided fields will be updated.
    
    Args:
        name: Name of the route to update
        description: New description (optional)
        utterances: New list of utterances (optional)
        handler: New handler function name (optional)
    
    Returns:
        The updated route configuration
    """
    logging.info(f"Updating route: {name}")
    config = load_config()
    
    # Find the route
    route = next((r for r in config.get("routes", []) if r.get("name") == name), None)
    if not route:
        return {"error": f"Route '{name}' not found"}
    
    # Update provided fields
    if description is not None:
        route["description"] = description
    if utterances is not None:
        route["utterances"] = utterances
    if handler is not None:
        route["handler"] = handler
    
    save_config(config)
    return {"success": True, "route": route}


@mcp.tool()
async def delete_route(ctx: Context, name: str) -> Dict[str, Any]:
    """
    Delete a route from the semantic router configuration.
    
    Args:
        name: Name of the route to delete
    
    Returns:
        Confirmation of deletion
    """
    logging.info(f"Deleting route: {name}")
    config = load_config()
    
    # Filter out the route to delete
    original_count = len(config.get("routes", []))
    config["routes"] = [r for r in config.get("routes", []) if r.get("name") != name]
    new_count = len(config["routes"])
    
    if original_count == new_count:
        return {"error": f"Route '{name}' not found"}
    
    save_config(config)
    return {"success": True, "deleted": name, "remaining_routes": new_count}


@mcp.tool()
async def update_model_config(
    ctx: Context,
    model_type: str,
    provider: Optional[str] = None,
    model: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update model configuration (embedding or llm).
    
    Args:
        model_type: Type of model to update ('embedding' or 'llm')
        provider: Model provider (e.g., 'openai', 'anthropic')
        model: Model name (e.g., 'text-embedding-3-small', 'gpt-4')
    
    Returns:
        Updated model configuration
    """
    logging.info(f"Updating model config for: {model_type}")
    config = load_config()
    
    if "models" not in config:
        config["models"] = {}
    
    if model_type not in config["models"]:
        config["models"][model_type] = {}
    
    if provider is not None:
        config["models"][model_type]["provider"] = provider
    if model is not None:
        config["models"][model_type]["model"] = model
    
    save_config(config)
    return {"success": True, "model_config": config["models"][model_type]}


@mcp.tool()
async def set_threshold(ctx: Context, threshold: float) -> Dict[str, Any]:
    """
    Set the similarity threshold for route matching.
    
    Args:
        threshold: Threshold value between 0.0 and 1.0
    
    Returns:
        Confirmation with new threshold value
    """
    logging.info(f"Setting threshold to: {threshold}")
    
    if not 0.0 <= threshold <= 1.0:
        return {"error": "Threshold must be between 0.0 and 1.0"}
    
    config = load_config()
    config["threshold"] = threshold
    
    save_config(config)
    return {"success": True, "threshold": threshold}


@mcp.tool()
async def reset_to_initial_config(ctx: Context) -> Dict[str, Any]:
    """
    Reset the configuration to the initial configuration from the ConfigMap.
    
    Returns:
        Confirmation of reset
    """
    logging.info("Resetting to initial configuration")
    
    if not os.path.exists(INITIAL_CONFIG_PATH):
        return {"error": "Initial configuration not found"}
    
    # Load initial config and save it as final config
    with open(INITIAL_CONFIG_PATH, 'r') as f:
        initial_config = yaml.safe_load(f)
    
    save_config(initial_config)
    return {"success": True, "message": "Configuration reset to initial state"}


@mcp.tool()
async def add_decision(
    ctx: Context,
    name: str,
    description: str,
    priority: int,
    model_refs: List[Dict[str, Any]],
    rules: Dict[str, Any],
    plugins: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Add a new decision to the semantic router configuration.
    
    Args:
        name: Name of the decision (must be unique)
        description: Description of what the decision handles
        priority: Priority level for this decision
        model_refs: List of model references with structure:
                   [{"model": "model-name", "use_reasoning": true/false}]
        rules: Rules configuration for this decision (e.g., {"conditions": [...], "operator": "OR"})
        plugins: Optional list of plugins (defaults to system_prompt plugin)
    
    Returns:
        Confirmation with the added decision
    """
    logging.info(f"Adding decision: {name}")
    config = load_config()
    
    # Initialize decisions list if it doesn't exist
    if "decisions" not in config:
        config["decisions"] = []
    
    # Check if decision already exists
    existing_decision = next((d for d in config["decisions"] if d.get("name") == name), None)
    if existing_decision:
        return {"error": f"Decision '{name}' already exists. Use update_decision to modify it."}
    
    # Default plugins if not provided
    if plugins is None:
        plugins = [
            {
                "configuration": {
                    "enabled": False,
                    "mode": "replace",
                    "system_prompt": "You are a helpful assistant."
                },
                "type": "system_prompt"
            }
        ]
    
    # Create new decision
    new_decision = {
        "description": description,
        "modelRefs": model_refs,
        "name": name,
        "plugins": plugins,
        "priority": priority,
        "rules": rules
    }
    
    config["decisions"].append(new_decision)
    save_config(config)
    
    logging.info(f"Decision '{name}' added successfully")
    return {"success": True, "decision": new_decision, "total_decisions": len(config["decisions"])}


@mcp.tool()
async def remove_decision(ctx: Context, name: str) -> Dict[str, Any]:
    """
    Remove a decision from the semantic router configuration.
    
    Args:
        name: Name of the decision to remove
    
    Returns:
        Confirmation of removal
    """
    logging.info(f"Removing decision: {name}")
    config = load_config()
    
    # Filter out the decision to delete
    original_count = len(config.get("decisions", []))
    config["decisions"] = [d for d in config.get("decisions", []) if d.get("name") != name]
    new_count = len(config["decisions"])
    
    if original_count == new_count:
        return {"error": f"Decision '{name}' not found"}
    
    save_config(config)
    
    logging.info(f"Decision '{name}' removed successfully")
    return {"success": True, "deleted": name, "remaining_decisions": new_count}


if __name__ == "__main__":
    # Initialize final config from initial config if it doesn't exist
    if not os.path.exists(FINAL_CONFIG_PATH):
        logging.info("Final config not found, initializing from initial config")
        if os.path.exists(INITIAL_CONFIG_PATH):
            os.makedirs(os.path.dirname(FINAL_CONFIG_PATH), exist_ok=True)
            with open(INITIAL_CONFIG_PATH, 'r') as f:
                initial_config = yaml.safe_load(f)
            save_config(initial_config)
            logging.info(f"Copied initial config from {INITIAL_CONFIG_PATH} to {FINAL_CONFIG_PATH}")
        else:
            logging.warning(f"Initial config not found at {INITIAL_CONFIG_PATH}")
    
    # Listen on 0.0.0.0 for external access
    mcp.run(transport="http", port=8081, host="0.0.0.0")
