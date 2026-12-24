# Contoso Frontier Branch Demo

Three Microsoft Foundry agents for a fictional life insurer — a **Branch Assistant**, a
**Sales Advisor** and an **Underwriting Assistant** — connected to **Foundry IQ** knowledge
bases. The deployment creates empty storage containers; 30 sample documents are included for
you to upload if you want to try the grounded experience.

> Contoso Insurance, its customers, policies and documents are fictional.
> Use this demo only with synthetic data. It does not enforce per-user or per-document access
> control and is not a production insurance system.

## What the demo does

Branch staff at an insurer juggle renewals, customer history, product rules and underwriting
guidelines spread across many documents. This demo gives each role an assistant that answers
from those documents and cites its sources, while people keep the decisions.

| Agent | Helps with | Grounded in |
| --- | --- | --- |
| **Branch Assistant** | Day-to-day branch operations, customer servicing, renewals | Branch ops, customers, servicing, products, funds |
| **Sales Advisor** | Product and fund recommendations within sales-compliance rules | Products, funds, sales compliance |
| **Underwriting Assistant** | Reviewing cases against underwriting guidelines | Underwriting, customers, products |

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="Colored architecture illustration showing Microsoft 365 Copilot and Teams, three Foundry agents, their Foundry IQ knowledge bases, Azure AI Search knowledge sources, and the matching Azure Blob containers." width="100%">
</p>

Documents live in Azure Blob Storage, one container per topic. Azure AI Search turns each
container into a **knowledge source**, and Foundry IQ groups those sources into one
**knowledge base** per agent. Each Foundry agent queries its knowledge base and answers with
citations. Microsoft 365 Copilot and Teams are shown as the channel where staff would use the
agents; connecting them is outside the scope of this repo.

The setup scripts and agents authenticate with Microsoft Entra ID; no keys or secrets are needed.

## Demo video

A four-minute narrated walkthrough of the three assistants in action: source-cited answers and
the points where people make the decision.

▶ **[Watch the demo video (4:14)](https://lohithgn.github.io/frontier-insurancebranch-foundryiq-demo/)** — plays in your browser
· [download the MP4](docs/Contoso_Frontier_Branch_Showcase_Narrated_IN.mp4)

## What gets deployed

Follow the setup steps below to create the demo in a new resource group. Resources are named
`<abbreviation>-<project>-<env>` (see [Naming](#naming)); with the defaults:

| Resource | Name | Purpose |
| --- | --- | --- |
| Resource group | `rg-frntrbrnchdemo-dev` | Holds everything below |
| Storage account | `stfrntrbrnchdemodev` | 8 empty blob containers, one per knowledge source |
| Azure AI Search | `srch-frntrbrnchdemo-dev` | Search service created in step 1; sources and bases added in step 3 |
| Foundry account + project | `aif-frntrbrnchdemo-dev`, `proj-frntrbrnchdemo-dev` | Models and agents (agents created in step 4) |
| Model deployments | `gpt-6.2-sol`, `gpt-6.1-sol`, `text-embedding-3-large` | Agents, knowledge-base reasoning, embeddings |
| Project connections | `conn-kb-*` | Let the agents call the knowledge bases |

### Knowledge bases

| Knowledge base | Knowledge sources | Agent |
| --- | --- | --- |
| `kb-branch-assistant` | branch-ops, customers, servicing, products, funds | `contoso-branch-assistant` |
| `kb-sales-advisor` | products, funds, sales-compliance | `contoso-sales-advisor` |
| `kb-underwriting` | underwriting, customers, products | `contoso-underwriting-assistant` |

An eighth source, onboarding, is created for future use and isn't attached to a knowledge base.

## Prerequisites

- **Owner** (or Contributor + User Access Administrator) at Azure subscription scope: the
  template creates a resource group and assigns roles to users and managed identities
- Quota for the three models (100K TPM each, GlobalStandard) in your chosen region
- [Azure Developer CLI](https://aka.ms/azd-install) (`azd`), Git, and PowerShell 7 on Windows (`pwsh`)
- On macOS/Linux, a POSIX shell and `curl` for the provisioning hook
- A network that can reach Azure and `https://api.ipify.org`; the provisioning hook uses that
  service to discover the public IP address to allow through the storage firewall
- [Python 3.11+](https://www.python.org/downloads/)
- A sandbox subscription or resource group: Azure AI Search Basic and model usage can incur
  charges. Check model availability and quota before provisioning.

## 1. Provision infrastructure

Clone or download the demo and open a terminal in the `contoso-frontier-branch-demo` folder.
If you already have the folder, start there.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

azd auth login
$project = "mybranchdemo"                     # replace with your own 3–16 lowercase letters/digits
azd env new "$project-dev"
azd env set PROJECT_NAME $project
azd env set ENVIRONMENT_TYPE dev               # dev, tst or prd
azd up
```

On macOS/Linux, use `project=mybranchdemo` in place of the PowerShell assignment.

`azd up` then asks for a **subscription** and **region** — pick a region where the models
above are available. It creates the Foundry account and project, model deployments, Search,
storage account and the eight empty containers.
The Python scripts use the same `azd auth login` identity and the currently selected `azd`
environment. If you already provisioned this demo, run `azd env select <name>` and continue
below. Verify the selected target with `azd env list` before running scripts.

## 2. Upload documents

The repo includes 30 sample documents. To upload them to their matching containers, run:

```powershell
python scripts/01_upload_docs.py
```

Or upload your own synthetic documents to the matching containers in the storage account.
The upload script only reads visible `.pdf` and `.md` files directly in each source folder.
Rerunning it overwrites blobs with the same file name; it does not remove obsolete blobs.

## 3. Create knowledge sources and knowledge bases

```powershell
python scripts/02_create_knowledge_resources.py
```

This creates the eight blob knowledge sources and three knowledge bases. Each knowledge source
polls its container every five minutes, so later blob additions are indexed automatically.

## 4. Create agents

Each agent is a folder under `agents/`: `agent.yaml` (name, description, knowledge base, connection) and
`instructions.md` (the system prompt). A numbered script loads both and creates the agent. Run the
ones you want:

```powershell
python scripts/03_1_create_branch_assistant.py
python scripts/03_2_create_sales_advisor.py
python scripts/03_3_create_underwriting_assistant.py
```

Each run creates the agent, or reuses its latest version if it matches. The model defaults to
the `AGENT_DEPLOYMENT` deployment; set `model:` in `agent.yaml` to override it.

## Naming

Every resource is named `<abbreviation>-<project>-<env>`, e.g. `srch-frntrbrnchdemo-dev`
(storage accounts can't contain hyphens, so it becomes `stfrntrbrnchdemodev`).

| Setting | Default | Rules | Change with |
| --- | --- | --- | --- |
| `PROJECT_NAME` | `frntrbrnchdemo` | 3–16 lowercase letters/digits, globally unique | `azd env set PROJECT_NAME myproj` |
| `ENVIRONMENT_TYPE` | `dev` | `dev`, `tst` or `prd` | `azd env set ENVIRONMENT_TYPE tst` |

Storage, Search and Foundry names are global across Azure, so **change `PROJECT_NAME`** —
the default is already taken by the author's deployment.

The azd environment name (`frntrbrnchdemo-dev` above) is only a local label for a set of
settings; naming it `<project>-<env>` keeps things easy to follow. To deploy a second
environment, create another one:

```powershell
azd env new frntrbrnchdemo-tst
azd env set PROJECT_NAME "mybranchdemo"         # use your own project name
azd env set ENVIRONMENT_TYPE tst
azd up
```

Switch between them with `azd env select <name>`. The defaults live in
`infra/main.parameters.json` (`${PROJECT_NAME=frntrbrnchdemo}`) if you prefer to edit them there.

Provisioning takes about 10–15 minutes. New role assignments can take a few minutes to apply;
the upload and knowledge-resource scripts retry access while they propagate. The knowledge-
resource script waits for initial document ingestion to finish.

If a step fails, fix the cause and rerun it against the same environment. Knowledge-resource
setup updates the existing named sources and bases rather than creating duplicates.

**Storage firewall.** The storage account denies public traffic by default. It allows the Search
service and your machine's public IP, which a `preprovision` hook records in `CLIENT_IP_ADDRESS`.
If your IP changes (new network or VPN), run `azd provision` again before uploading documents
or creating knowledge sources.

**Upload fails with `AuthorizationFailure` even though your IP is allowed?** Some networks send
Azure traffic out through a different IP than other traffic, for example a VPN or the Global
Secure Access client. Either connect from a network without that, or, if your organization
allows it, open the storage firewall for **this environment only** (Entra ID sign-in and RBAC are
still required; shared keys and anonymous access stay off):

```powershell
azd env set STORAGE_PUBLIC_ACCESS true
azd up
```

**Still `AuthorizationFailure`?** Your organization may have an Azure Policy
that turns off public network access on new storage accounts. Check the storage account's
effective **Public network access** setting in Azure. If it is **Disabled**, an IP rule or
`STORAGE_PUBLIC_ACCESS=true` alone will not make uploads from your workstation work.
Use an approved network path or ask your Azure administrator. If your organization accepts
a tag as an exemption **and you're allowed to use it in that subscription**, set the tag
for your environment only (it stays in `.azure/`, not in the repo), then run `azd up` again:

```powershell
azd env set POLICY_EXEMPTION_TAG_NAME <TagName>
azd env set POLICY_EXEMPTION_TAG_VALUE <TagValue>
```

## Try the agents

After uploading the bundled sample documents and creating all three agents, run the optional
demo smoke suite. It uses live models and checks expected text and tool activity; it is not an
authorization or citation-correctness test. The generated report includes full responses
and citation URLs. Keep it local.

```powershell
python scripts/04_test_agents.py      # optional: runs the demo scenarios, writes test_report.md
```

The suite sends each prompt twice in quick succession. With the default 100K tokens-per-minute
capacity, an occasional `429 - rate limit exceeded` result is expected; rerun the suite or raise
the model `capacity` in `infra/main.parameters.json`.

Or open [Foundry](https://ai.azure.com), select your project, and chat with the agents in
the playground. To use them in Microsoft 365 Copilot or Teams, publish them from the Foundry
portal.

## Customize

| To change | Edit |
| --- | --- |
| Project name or environment | `azd env set` — see [Naming](#naming) |
| Models, versions or capacity | `infra/main.parameters.json` |
| Tags your organization requires | `tags` in `infra/main.parameters.json` |
| Documents | Add synthetic PDFs or Markdown under `data/<source>/`, then run `python scripts/01_upload_docs.py` |
| Knowledge sources | `data/knowledge_sources.json` (one container per source) |
| Knowledge bases | `data/knowledge_bases.json` |
| Agents | `agents/<agent>/agent.yaml` and `instructions.md`; to add one, copy a folder and a `scripts/03_x_*.py` script |

## Repository layout

```
azure.yaml                 azd project: infrastructure provisioning
infra/main.bicep           resource group and outputs
infra/resources.bicep      storage, search, Foundry, models, connections, roles
infra/main.parameters.json models, capacity, tags
agents/<agent>/            agent.yaml + instructions.md, one folder per agent
data/                      knowledge_sources.json, knowledge_bases.json, one document folder per source
scripts/                   numbered setup steps, shared agent helper, tests
docs/architecture.svg      architecture diagram shown above
docs/Contoso_Frontier_Branch_Showcase_Narrated_IN.mp4   narrated demo walkthrough
docs/index.html            GitHub Pages video player page
```

## Clean up

```powershell
azd down --environment "mybranchdemo-dev"      # use the exact name shown by azd env list
```

This deletes the selected demo environment's resources. Confirm the target before proceeding;
do not run it against a shared resource group. Add `--purge` only if you intend to permanently
purge soft-deleted resources and need to reuse their names.

**Redeploying with the same names?** If the agents then fail with
`A user error occurred while executing a tool call`, the project's Search role may have been
granted to the deleted project's identity. Delete the `Search Index Data Reader` assignment on
the Search service that points to a principal that no longer exists, then run
`azd provision --no-state` to grant it to the current project identity.

## Contributing and security

Found a bug or have an idea? [Open an issue](../../issues). To report a security
vulnerability, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## License

[MIT](LICENSE). The sample documents, customers and Contoso Insurance are fictional.
