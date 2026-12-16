"""Exercise reconcile.upload against a temporary loopback-only Blob Storage emulator."""
import base64
import os
from pathlib import Path
import secrets
import subprocess
from unittest.mock import patch

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobClient, ContainerClient

import reconcile

# Explicit storage API supported by both the SDK and the emulator.
API_VERSION = "2023-11-03"


def verify(container, upload):
    name = "gold/event_summary.csv"
    # Test transport with public bytes only, even if a private database is present.
    reports = Path(__file__).resolve().parent / "reports"
    original = (reports / "annual.csv").read_bytes()
    upload(original)
    if container.download_blob(name).readall() != original:
        raise AssertionError("First download differs")
    try:
        upload((reports / "concert_ranking.csv").read_bytes())
    except ResourceExistsError as exc:
        if exc.status_code != 409 or exc.error_code != "BlobAlreadyExists":
            raise
    else:
        raise AssertionError("Duplicate upload succeeded")
    if container.download_blob(name).readall() != original:
        raise AssertionError("Original changed after conflict")


def check():
    account = "test" + secrets.token_hex(8)
    key = base64.b64encode(secrets.token_bytes(64)).decode()
    env = dict(os.environ, AZURITE_ACCOUNTS=f"{account}:{key}")
    cmd = ["node_modules/.bin/azurite-blob", "--blobHost", "127.0.0.1",
           "--blobPort", "0", "--inMemoryPersistence", "--disableTelemetry", "--silent"]
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, text=True) as server:
        try:
            prefix = "Azurite Blob service successfully listens on http://127.0.0.1:"
            for line in server.stdout:
                if line.startswith(prefix):
                    port = int(line[len(prefix):])
                    break
            else:
                raise RuntimeError("Azurite failed to start")
            url = f"http://127.0.0.1:{port}/{account}"
            name = secrets.token_hex(12)

            def local_client(*, container_name, blob_name, **kwargs):
                return BlobClient(url, container_name, blob_name,
                                  credential=key, api_version=API_VERSION)

            def send(payload):
                # Substitute only the endpoint and identity. The Azure SDK performs the I/O.
                with patch("azure.identity.DefaultAzureCredential"), \
                     patch("azure.storage.blob.BlobClient", side_effect=local_client):
                    reconcile.upload(account, name, payload)

            with ContainerClient(url, name, credential=key, api_version=API_VERSION) as container:
                container.create_container()
                verify(container, send)
        finally:
            server.terminate()
            server.communicate()
            if server.returncode:
                raise RuntimeError(f"Azurite exited with {server.returncode}")


if __name__ == "__main__":
    check()
    print("PASS: exact bytes, 409 BlobAlreadyExists, original intact")
