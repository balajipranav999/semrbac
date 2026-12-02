"""
================================================================================
fetch_entra_actions.py  -  downloads the Microsoft Entra action catalogue that
the bundled Azure knowledge base is built from.

    az login                                   # any account in any tenant
    python semrbac/generator/fetch_entra_actions.py

Reads every resource action (name and description) of every Entra resource
namespace from Microsoft Graph:

    GET /roleManagement/directory/resourceNamespaces
    GET /roleManagement/directory/resourceNamespaces/{id}/resourceActions

Read-only. The list is Microsoft's global catalogue, with one exception: the
actions managePermissionGrantsForAll.{policy} and
managePermissionGrantsForSelf.{policy} are listed once per permission grant
policy of the signed-in tenant, including the tenant's own custom policies,
whose ids can name the organisation. Only Microsoft's built-in policies (ids
starting with "microsoft-") are kept, so the file is the same from every tenant.
No role definitions or role assignments are read, so the file holds no
information about which role has which action.

The access token comes from GRAPH_TOKEN, else from the Azure CLI
(`az account get-access-token --resource-type ms-graph`).

Output (sorted by action): data/azure/knowledge_base/entra_resource_actions.csv
with columns action, description, namespace, privileged.
Then rebuild the knowledge base: python semrbac/generator/main.py build-kb
================================================================================
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request

import pandas as pd

from config import KB_DIR

GRAPH = "https://graph.microsoft.com/v1.0/roleManagement/directory/resourceNamespaces"
DEFAULT_OUT = os.path.join(KB_DIR, "entra_resource_actions.csv")
# Actions on a tenant-defined permission grant policy (built-in policy ids start with "microsoft-").
TENANT_POLICY = re.compile(r"managePermissionGrantsFor(All|Self)\.(?!microsoft-)")


def is_tenant_specific(action):
    return bool(TENANT_POLICY.search(action or ""))


def access_token():
    token = os.environ.get("GRAPH_TOKEN")
    if token:
        return token
    az = shutil.which("az") or shutil.which("az.cmd")
    if not az:
        raise SystemExit("Set GRAPH_TOKEN or install the Azure CLI and run 'az login'.")
    result = subprocess.run([az, "account", "get-access-token", "--resource-type", "ms-graph",
                             "--query", "accessToken", "-o", "tsv"], capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"Could not get a Microsoft Graph token: {result.stderr.strip()}")
    return result.stdout.strip()


def pages(url, token):
    while url:
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.load(response)
        yield from data.get("value", [])
        url = data.get("@odata.nextLink")


def fetch(token):
    rows = []
    for namespace in pages(f"{GRAPH}?$select=id", token):
        quoted = urllib.parse.quote(namespace["id"], safe="")
        for action in pages(f"{GRAPH}/{quoted}/resourceActions", token):
            rows.append({"action": action.get("name"), "description": (action.get("description") or "").strip(),
                         "namespace": namespace["id"], "privileged": action.get("isPrivileged")})
    table = pd.DataFrame(rows).dropna(subset=["action"])
    table = table[table["description"] != ""].drop_duplicates("action")
    table = table[~table["action"].map(is_tenant_specific)]
    return table.sort_values("action").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Download the Microsoft Entra action catalogue")
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()
    table = fetch(access_token())
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    table.to_csv(args.out, index=False, lineterminator="\n")
    print(f"Saved {len(table)} actions from {table['namespace'].nunique()} namespaces to {args.out}")


if __name__ == "__main__":
    main()
