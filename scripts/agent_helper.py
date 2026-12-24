"""Shared helper: create a Foundry prompt agent grounded on one Foundry IQ knowledge base.

The helper reads nothing itself. Each scripts/03_x_create_<agent>.py loads its agent's
configuration and passes every value in.
"""
import time

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.identity import AzureDeveloperCliCredential

from common import as_dict


def allowed_tools(tool: dict):
    value = tool.get("allowed_tools")
    if isinstance(value, dict) and value.keys() == {"tool_names"}:
        return value["tool_names"]
    return value


def definition_matches(existing, expected: PromptAgentDefinition) -> bool:
    actual = as_dict(getattr(existing, "definition", None))
    expected_dict = expected.as_dict()
    if actual.get("model") != expected_dict.get("model") or actual.get("instructions") != expected_dict.get("instructions"):
        return False
    actual_tools = actual.get("tools") or []
    expected_tools = expected_dict.get("tools") or []
    required = ("type", "server_label", "server_url", "require_approval", "project_connection_id")
    return len(actual_tools) == len(expected_tools) and all(
        allowed_tools(actual_tool) == allowed_tools(expected_tool)
        and all(actual_tool.get(key) == expected_tool.get(key) for key in required)
        for actual_tool, expected_tool in zip(actual_tools, expected_tools)
    )


def matching_version(agents, name: str, description: str, definition: PromptAgentDefinition):
    try:
        latest = next(iter(agents.list_versions(
            agent_name=name, limit=1, order="desc", include_drafts=False
        )), None)
        if latest is not None and latest.description == description and definition_matches(latest, definition):
            return latest
    except HttpResponseError as error:
        if error.status_code != 404:
            raise
    return None


def create_agent(
    *,
    project_endpoint: str,
    name: str,
    description: str,
    model: str,
    instructions: str,
    knowledge_base_url: str,
    connection: str,
) -> None:
    """Create the agent, or reuse its latest version if it matches.

    knowledge_base_url is the knowledge base's MCP endpoint; connection is the Foundry
    project connection that authenticates to it.
    """
    tool = MCPTool(
        server_label="knowledge-base",
        server_url=knowledge_base_url,
        require_approval="never",
        allowed_tools=["knowledge_base_retrieve"],
        project_connection_id=connection,
    )
    definition = PromptAgentDefinition(model=model, instructions=instructions, tools=[tool])

    with AzureDeveloperCliCredential() as credential, AIProjectClient(
        endpoint=project_endpoint, credential=credential, allow_preview=True
    ) as project:
        # A newly provisioned project can take a few minutes to reach the agent service.
        deadline = time.monotonic() + 5 * 60
        while True:
            try:
                existing = matching_version(project.agents, name, description, definition)
                if existing:
                    print(f"Reusing {name} version {existing.version}.", flush=True)
                else:
                    created = project.agents.create_version(agent_name=name, definition=definition, description=description)
                    print(f"Created {name} version {created.version}.", flush=True)
                return
            except ResourceNotFoundError as error:
                if "project not found" not in str(error).lower() or time.monotonic() > deadline:
                    raise
                print(f"{name}: project not available yet (newly provisioned); retrying in 30s.", flush=True)
                time.sleep(30)