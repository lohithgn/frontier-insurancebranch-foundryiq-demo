"""Shared helpers: read the azd environment and call the Azure AI Search REST API."""
import subprocess
import sys
import time
from io import StringIO
from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def load_settings(root: Path, names: tuple[str, ...]) -> dict[str, str]:
    """Return the named values from the current azd environment (`azd env get-values`)."""
    output = subprocess.run(
        ["azd", "env", "get-values"], cwd=root, check=True, capture_output=True, text=True
    ).stdout
    values = dotenv_values(stream=StringIO(output))
    missing = [name for name in names if not values.get(name)]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)} in the azd environment. Run `azd up` first.")
    return {name: values[name] for name in names}


def retry_while_forbidden(action, what: str, minutes: int = 10):
    """New role assignments can take a few minutes to apply; retry on HTTP 403 until then."""
    deadline = time.monotonic() + minutes * 60
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            print(f"{what}: access not granted yet (role assignments propagating); retrying in 30s.", flush=True)
            time.sleep(30)


class SearchClient:
    def __init__(self, endpoint: str, api_version: str, credential):
        self.endpoint = endpoint.rstrip("/")
        self.api_version = api_version
        self.credential = credential

    def request(self, method: str, path: str, body: dict | None = None) -> dict | None:
        def call():
            token = self.credential.get_token("https://search.azure.com/.default").token
            response = requests.request(
                method,
                f"{self.endpoint}{path}",
                params={"api-version": self.api_version},
                headers={"Authorization": f"Bearer {token}"},
                json=body,
                timeout=600,
            )
            if response.status_code == 403:
                raise PermissionError(response.text)
            if not response.ok:
                sys.exit(f"{method} {path} failed: HTTP {response.status_code}: {response.text}")
            return response.json() if response.content else None

        return retry_while_forbidden(call, f"{method} {path}")


def as_dict(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "as_dict"):
        data = value.as_dict()
        if isinstance(data, dict) and data:
            return data
    if hasattr(value, "model_dump"):
        data = value.model_dump(mode="json", exclude_none=True)
        if isinstance(data, dict):
            return data
    return {}
