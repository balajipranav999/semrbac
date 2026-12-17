"""
================================================================================
fetch_aws_actions.py  -  downloads the AWS IAM action catalogue that the AWS
knowledge base is built from.

    python semrbac/generator/fetch_aws_actions.py
    python semrbac/generator/run_scenarios.py --platform aws   (builds the knowledge base on first use)

Reads every action (name, description, access level) of every AWS service from
the public AWS Service Authorization Reference ("Actions, resources, and
condition keys for ..."):

    https://docs.aws.amazon.com/service-authorization/latest/reference/

Read-only, no AWS account needed. The reference describes what each action
does; it does not say which managed policy grants which action, so the file
holds no information about the policies in data/aws (the ground truth). It is
the AWS counterpart of data/azure/knowledge_base/entra_resource_actions.csv:
the whole catalogue of the platform, not only the services of the 20 policies.

Output (sorted by action): data/aws/knowledge_base/aws_service_actions.csv
with columns action, description, service, access_level.
================================================================================
"""

import argparse
import io
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import REPO_ROOT  # noqa: E402

BASE = "https://docs.aws.amazon.com/service-authorization/latest/reference/"
INDEX = BASE + "reference_policies_actions-resources-contextkeys.html"
AWS_KB_DIR = os.path.join(REPO_ROOT, "data", "aws", "knowledge_base")
DEFAULT_OUT = os.path.join(AWS_KB_DIR, "aws_service_actions.csv")
PREFIX = re.compile(r"service prefix:\s*<code[^>]*>([^<]+)</code>")


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (semrbac)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def service_pages():
    return sorted(set(re.findall(r'href="\./(list_[a-z0-9\-]+\.html)"', get(INDEX))))


def service_actions(page):
    """One service page -> rows (action, description, service, access_level)."""
    html = get(BASE + page)
    match = PREFIX.search(html)
    if not match:
        return []
    prefix = match.group(1).strip()
    rows = []
    for table in pd.read_html(io.StringIO(html)):
        if not {"Actions", "Description"} <= set(table.columns):
            continue
        for _, r in table.iterrows():
            name = str(r["Actions"]).split()[0] if pd.notna(r["Actions"]) else ""
            text = " ".join(str(r["Description"]).split()) if pd.notna(r["Description"]) else ""
            if name and text and re.fullmatch(r"[A-Za-z0-9\-_]+", name):
                rows.append({"action": f"{prefix}:{name}", "description": text, "service": prefix,
                             "access_level": r.get("Access level") if pd.notna(r.get("Access level")) else ""})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download the AWS IAM action catalogue")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args(argv)

    pages = service_pages()
    print(f"{len(pages)} service pages")
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(service_actions, pages))
    table = (pd.DataFrame([row for rows in results for row in rows])
             .drop_duplicates(subset=["action"]).sort_values("action").reset_index(drop=True))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    table.to_csv(args.out, index=False, lineterminator="\n")
    print(f"Saved {len(table)} actions of {table['service'].nunique()} services to {args.out}")
    return table


if __name__ == "__main__":
    main()
