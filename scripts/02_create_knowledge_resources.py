"""Step 3: create Foundry IQ knowledge sources and knowledge bases."""
import json
import sys
import time

from azure.identity import AzureDeveloperCliCredential

from common import ROOT, SearchClient, load_settings


def knowledge_source_definition(source: dict, settings: dict[str, str]) -> dict:
    return {
        "name": source["name"],
        "kind": "azureBlob",
        "description": source["description"],
        "azureBlobParameters": {
            "connectionString": f"ResourceId={settings['STORAGE_ACCOUNT_RESOURCE_ID']}",
            "containerName": source["name"],
            "ingestionParameters": {
                "disableImageVerbalization": True,
                "contentExtractionMode": "minimal",
                "ingestionSchedule": {"interval": "PT5M"},
                "embeddingModel": {
                    "kind": "azureOpenAI",
                    "azureOpenAIParameters": {
                        "resourceUri": settings["FOUNDRY_ENDPOINT"],
                        "deploymentId": settings["EMBEDDING_DEPLOYMENT"],
                        "modelName": settings["EMBEDDING_MODEL"],
                    },
                },
            },
        },
    }


def wait_for_ingestion(search: SearchClient, name: str) -> None:
    deadline = time.monotonic() + 15 * 60
    while time.monotonic() < deadline:
        status = search.request("GET", f"/knowledgesources('{name}')/status")
        last = status.get("lastSynchronizationState") or {}
        if last.get("endTime"):
            processed, failed = last.get("itemsUpdatesProcessed", 0), last.get("itemsUpdatesFailed", 0)
            print(f"{name}: ingested {processed} documents, {failed} failed.", flush=True)
            if failed:
                sys.exit(f"{name}: ingestion failed: {json.dumps(last.get('errors'))}")
            return
        print(f"{name}: ingesting...", flush=True)
        time.sleep(15)
    sys.exit(f"{name}: ingestion did not finish in 15 minutes. Check the knowledge source status in Azure AI Search.")


def knowledge_base_definition(kb: dict, settings: dict[str, str]) -> dict:
    return {
        "name": kb["name"],
        "description": f"Knowledge base for {kb['usedBy']}",
        "knowledgeSources": [{"name": source} for source in kb["knowledgeSources"]],
        "models": [{
            "kind": "azureOpenAI",
            "azureOpenAIParameters": {
                "resourceUri": settings["FOUNDRY_ENDPOINT"],
                "deploymentId": settings["KB_CHAT_DEPLOYMENT"],
                "modelName": settings["KB_CHAT_MODEL"],
            },
        }],
        "retrievalReasoningEffort": {"kind": kb["retrievalReasoningEffort"]},
        "outputMode": "extractiveData",
        "retrievalInstructions": (
            "Prefer the most specific document. For customer questions, always retrieve the "
            "customer's policy schedule, interaction history and any proposal or medical report "
            "by policy or proposal number."
        ),
    }


def main() -> None:
    settings = load_settings(ROOT, (
        "SEARCH_ENDPOINT", "SEARCH_API_VERSION", "STORAGE_ACCOUNT_RESOURCE_ID",
        "FOUNDRY_ENDPOINT", "EMBEDDING_DEPLOYMENT", "EMBEDDING_MODEL",
        "KB_CHAT_DEPLOYMENT", "KB_CHAT_MODEL",
    ))
    sources = json.loads((ROOT / "data" / "knowledge_sources.json").read_text(encoding="utf-8"))
    knowledge_bases = json.loads((ROOT / "data" / "knowledge_bases.json").read_text(encoding="utf-8"))
    with AzureDeveloperCliCredential() as credential:
        search = SearchClient(
            settings["SEARCH_ENDPOINT"],
            settings["SEARCH_API_VERSION"],
            credential,
        )
        for source in sources:
            search.request(
                "PUT",
                f"/knowledgesources('{source['name']}')",
                knowledge_source_definition(source, settings),
            )
            print(f"{source['name']}: knowledge source created.", flush=True)
            wait_for_ingestion(search, source["name"])

        for kb in knowledge_bases:
            search.request(
                "PUT",
                f"/knowledgebases/{kb['name']}",
                knowledge_base_definition(kb, settings),
            )
            print(f"{kb['name']}: knowledge base created.", flush=True)


if __name__ == "__main__":
    main()
