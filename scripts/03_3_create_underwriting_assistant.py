"""Step 3: create the Contoso Insurance Underwriting Assistant agent from agents/underwriting-assistant/."""
import yaml

from agent_helper import create_agent
from common import ROOT, load_settings

AGENT_DIR = ROOT / "agents" / "underwriting-assistant"

if __name__ == "__main__":
    agent = yaml.safe_load((AGENT_DIR / "agent.yaml").read_text(encoding="utf-8"))
    instructions = (AGENT_DIR / "instructions.md").read_text(encoding="utf-8")
    env = load_settings(ROOT, ("PROJECT_ENDPOINT", "SEARCH_ENDPOINT", "SEARCH_API_VERSION", "AGENT_DEPLOYMENT"))

    create_agent(
        project_endpoint=env["PROJECT_ENDPOINT"],
        name=agent["name"],
        description=agent["description"],
        model=agent.get("model") or env["AGENT_DEPLOYMENT"],
        instructions=instructions,
        knowledge_base_url=(
            f"{env['SEARCH_ENDPOINT'].rstrip('/')}/knowledgebases/{agent['knowledge_base']}"
            f"/mcp?api-version={env['SEARCH_API_VERSION']}"
        ),
        connection=agent["connection"],
    )
