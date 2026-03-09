#!/usr/bin/env python3
"""
Sync GitHub issues -> Fider posts with pagination.

Features
--------
- Fetches ALL issues via GitHub pagination
- Syncs comments
- Labels -> Fider tags
- Preserves milestone / assignees metadata
- Optional PR import

ENV VARIABLES
-------------
GITHUB_TOKEN
GITHUB_REPO (default: pydantic/pydantic-ai)

FIDER_HOST
FIDER_ADMIN_API_KEY

Optional
--------
MAX_ISSUES=0        # 0 = unlimited
SYNC_PRS=false
"""
import random

from dotenv import load_dotenv
load_dotenv()

import os
import sys
import requests
import time

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPO = os.getenv("GITHUB_REPO", "pydantic/pydantic-ai")

FIDER_HOST = os.getenv("FIDER_HOST", "http://localhost:3000")
FIDER_API_KEY = os.getenv("FIDER_ADMIN_API_KEY")

MAX_ISSUES = int(os.getenv("MAX_ISSUES", "0"))
SYNC_PRS = os.getenv("SYNC_PRS", "false").lower() == "true"

if not FIDER_API_KEY:
    print("Missing FIDER_ADMIN_API_KEY")
    sys.exit(1)

gh_headers = {"Accept": "application/vnd.github+json"}

if GITHUB_TOKEN:
    gh_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

fider_headers = {
    "Authorization": f"Bearer {FIDER_API_KEY}",
    "Content-Type": "application/json"
}

tag_cache = {}
user_cache = {}

# ---------------------------------------------------------
# GitHub helpers
# ---------------------------------------------------------

def gh_paginated(url, params=None):
    """Yield all items across GitHub pagination."""
    while url:

        r = requests.get(url, headers=gh_headers, params=params)
        r.raise_for_status()

        data = r.json()

        for item in data:
            yield item

        url = r.links.get("next", {}).get("url")
        params = None


def gh_issue_comments(number):

    url = f"https://api.github.com/repos/{GITHUB_REPO}/issues/{number}/comments"

    return gh_paginated(url, {"per_page": 100})


# ---------------------------------------------------------
# Fider helpers
# ---------------------------------------------------------

def preload_tags():
    """Load all existing tags into cache."""
    r = requests.get(
        f"{FIDER_HOST}/api/v1/tags",
        headers=fider_headers
    )
    try:
        r.raise_for_status()
    except:
        print(r.text)
        raise

    data = r.json()

    if isinstance(data, list):
        tags = data
    else:
        tags = data.get("tags", [])

    for t in tags:
        tag_cache[t["name"]] = t["id"]

def random_html_color() -> str:
    return "{:06x}".format(random.randint(0, 0xFFFFFF))


def create_tag(name):

    if name in tag_cache:
        return tag_cache[name]

    r = requests.post(
        f"{FIDER_HOST}/api/v1/tags",
        headers=fider_headers,
        json={"name": name, "isPublic": True, "color": random_html_color()}
    )

    if r.status_code not in (200, 201):

        # fallback: refresh tag list
        preload_tags()

        if name in tag_cache:
            return tag_cache[name]
        print(r.text)
        r.raise_for_status()
        # raise RuntimeError(f"Cannot create tag {name}")

    tid = r.json()["id"]
    tag_cache[name] = tid
    return tid


def create_user(login):

    if login in user_cache:
        return user_cache[login]

    payload = {
        "name": login,
        "reference": f"github:{login}"
    }

    r = requests.post(
        f"{FIDER_HOST}/api/v1/users",
        headers=fider_headers,
        json=payload
    )

    r.raise_for_status()

    uid = r.json()["id"]
    user_cache[login] = uid

    return uid


def create_post(number, title, description, tag_ids, user_id):

    headers = dict(fider_headers)
    headers["X-Fider-UserID"] = str(user_id)

    payload = {
        "title": f"Github issue number #{number}",
        "description": f"# {title}\n\n{description}",
        "tagIds": tag_ids
    }

    r = requests.post(
        f"{FIDER_HOST}/api/v1/posts",
        headers=headers,
        json=payload
    )

    try:
        r.raise_for_status()
    except:
        print(payload)
        print(r.text)
        raise
    return r.json()


def add_comment(post_number, body, user_id):

    headers = dict(fider_headers)
    headers["X-Fider-UserID"] = str(user_id)

    r = requests.post(
        f"{FIDER_HOST}/api/v1/posts/{post_number}/comments",
        headers=headers,
        json={"content": body}
    )

    try:
        r.raise_for_status()
    except:
        print(r.text)
        raise


# ---------------------------------------------------------
# Metadata
# ---------------------------------------------------------

def build_metadata(issue):

    assignees = [a["login"] for a in issue.get("assignees", [])]

    milestone = None
    if issue.get("milestone"):
        milestone = issue["milestone"]["title"]

    meta = [
        "",
        "---",
        "GitHub metadata",
        f"repo: {GITHUB_REPO}",
        f"issue: #{issue['number']}",
        f"state: {issue['state']}",
        f"url: {issue['html_url']}"
    ]

    if assignees:
        meta.append(f"assignees: {', '.join(assignees)}")

    if milestone:
        meta.append(f"milestone: {milestone}")

    return "\n".join(meta)


# ---------------------------------------------------------
# Sync logic
# ---------------------------------------------------------

def main():

    print(f"Syncing issues from {GITHUB_REPO}")

    preload_tags()

    url = f"https://api.github.com/repos/{GITHUB_REPO}/issues"

    count = 0

    for issue in gh_paginated(url, {"state": "all", "per_page": 100}):

        if not SYNC_PRS and "pull_request" in issue:
            continue

        if MAX_ISSUES and count >= MAX_ISSUES:
            break

        if int(issue['number'])

        count += 1

        print(f"Importing issue #{issue['number']}")

        uid = create_user(issue["user"]["login"])

        tags = []

        for label in issue["labels"]:
            tags.append(create_tag(f"label:{label["name"]}"))

        tags.append(create_tag(f"state:{issue['state']}"))
        tags.append(create_tag(f"repo:{GITHUB_REPO.split('/')[1]}"))

        body = (issue.get("body") or "") + build_metadata(issue)

        post = create_post(issue['number'], issue["title"], body, tags, uid)

        for comment in gh_issue_comments(issue["number"]):

            cuid = create_user(comment["user"]["login"])

            add_comment(
                post["number"],
                comment.get("body") or "",
                cuid
            )

            time.sleep(0.15)

        time.sleep(0.25)

    print("Sync finished.")


if __name__ == "__main__":
    main()