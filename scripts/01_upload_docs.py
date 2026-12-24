"""Step 2: upload documents in data/<knowledge-source>/ to the matching blob containers."""
import json

from azure.core.exceptions import HttpResponseError
from azure.identity import AzureDeveloperCliCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

from common import ROOT, load_settings, retry_while_forbidden

CONTENT_TYPES = {".pdf": "application/pdf", ".md": "text/markdown"}


def upload(container, path) -> None:
    try:
        with path.open("rb") as data:
            container.upload_blob(
                path.name,
                data,
                overwrite=True,
                content_settings=ContentSettings(content_type=CONTENT_TYPES.get(path.suffix.lower())),
            )
    except HttpResponseError as error:
        if getattr(error, "error_code", None) == "AuthorizationFailure":
            raise SystemExit(
                f"Upload of {path.name} rejected by Azure Storage (AuthorizationFailure). "
                "Check the storage account's effective Public network access and firewall settings; "
                "see the README troubleshooting steps."
            ) from error
        if error.status_code == 403:
            raise PermissionError(str(error)) from error
        raise


def main() -> None:
    settings = load_settings(ROOT, ("STORAGE_BLOB_ENDPOINT",))
    sources = json.loads((ROOT / "data" / "knowledge_sources.json").read_text(encoding="utf-8"))
    with AzureDeveloperCliCredential() as credential, BlobServiceClient(
        settings["STORAGE_BLOB_ENDPOINT"], credential=credential
    ) as blobs:
        for source in sources:
            container = blobs.get_container_client(source["name"])
            files = sorted(
                p for p in (ROOT / "data" / source["name"]).iterdir()
                if p.is_file() and p.suffix.lower() in CONTENT_TYPES and not p.name.startswith(".")
            )
            for path in files:
                retry_while_forbidden(lambda: upload(container, path), f"upload {path.name}")
            print(f"{source['name']}: uploaded {len(files)} documents.", flush=True)


if __name__ == "__main__":
    main()
