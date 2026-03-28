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
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPO = os.getenv("GITHUB_REPO", "pydantic/pydantic-ai")

FIDER_HOST = os.getenv("FIDER_HOST", "http://localhost:3000")
FIDER_API_KEY = os.getenv("FIDER_ADMIN_API_KEY")

MAX_ISSUES = int(os.getenv("MAX_ISSUES", "0"))
SYNC_PRS = os.getenv("SYNC_PRS", "false").lower() == "true"
PLAN_FILE = os.getenv("PLAN_FILE", "sync_plan.json")
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "5"))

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
    except Exception as e:
        logger.error(f"Failed to create post: {r.text}")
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
# Helper functions for plan handling
# ---------------------------------------------------------

def load_plan():
    if os.path.exists(PLAN_FILE):
        with open(PLAN_FILE, 'r') as f:
            return json.load(f)
    return {"issues": []}


def save_plan(plan):
    with open(PLAN_FILE, 'w') as f:
        json.dump(plan, f, indent=2)


def generate_sync_plan():
    """Fetch all issues from GitHub and build a master plan."""
    logger.info(f"Generating sync plan from {GITHUB_REPO}")
    url = f"https://api.github.com/repos/{GITHUB_REPO}/issues"
    existing_plan = load_plan()
    done_issues = {i["number"] for i in existing_plan["issues"] if i.get("status") == "done"}
    new_issues = []
    count = 0
    for issue in gh_paginated(url, {"state": "all", "per_page": 100}):
        if not SYNC_PRS and "pull_request" in issue:
            continue
        if MAX_ISSUES and count >= MAX_ISSUES:
            break
        status = "done" if issue["number"] in done_issues else "pending"
        new_issues.append({
            "number": issue["number"],
            "title": issue["title"],
            "user": issue["user"]["login"],
            "labels": [l["name"] for l in issue["labels"]],
            "state": issue["state"],
            "html_url": issue["html_url"],
            "body": issue.get("body") or "",
            "status": status
        })
        count += 1
    plan = {"issues": new_issues}
    save_plan(plan)
    logger.info(f"Sync plan saved with {len(new_issues)} issues ({len(done_issues)} already done).")
    return plan


def execute_sync_plan(plan):
    """Process each issue in the plan."""
    pending = [i for i in plan["issues"] if i.get("status") != "done"]
    if not pending:
        logger.info("No pending tasks in plan.")
        return True
    logger.info(f"Executing plan: {len(pending)} tasks remaining.")
    for issue_entry in plan["issues"]:
        if issue_entry.get("status") == "done":
            continue
        issue_number = issue_entry["number"]
        logger.info(f"Syncing issue #{issue_number}")
        post_to_cleanup = None
        try:
            uid = create_user(issue_entry["user"])
            tags = []
            for label_name in issue_entry["labels"]:
                tags.append(create_tag(f"label:{label_name}"))
            tags.append(create_tag(f"state:{issue_entry['state']}"))
            tags.append(create_tag(f"repo:{GITHUB_REPO.split('/')[1]}"))
            metadata = build_metadata({
                "number": issue_number,
                "state": issue_entry["state"],
                "html_url": issue_entry["html_url"],
                "assignees": [],
                "milestone": None
            })
            body = issue_entry["body"] + metadata
            post = create_post(issue_number, issue_entry["title"], body, tags, uid)
            post_to_cleanup = post["number"]
            for comment in gh_issue_comments(issue_number):
                cuid = create_user(comment["user"]["login"])
                add_comment(post["number"], comment.get("body") or "", cuid)
                time.sleep(0.15)
            issue_entry["status"] = "done"
            save_plan(plan)
            post_to_cleanup = None
            logger.info(f"Successfully synced issue #{issue_number}")
            time.sleep(0.25)
        except Exception as e:
            logger.error(f"Failed to sync issue #{issue_number}: {e}")
            if post_to_cleanup:
                logger.info(f"Rolling back: Deleting partial Fider post {post_to_cleanup}")
                try:
                    delete_post(post_to_cleanup)
                except Exception:
                    logger.warning(f"Rollback failed for post {post_to_cleanup}")
            save_plan(plan)
            raise
    return True

# ---------------------------------------------------------
# Main sync loop
# ---------------------------------------------------------

def main():
    logger.info(f"Starting sync loop (up to {MAX_ITERATIONS} iterations)")
    preload_tags()
    for iteration in range(1, MAX_ITERATIONS + 1):
        logger.info(f"--- Iteration {iteration} ---")
        plan = load_plan()
        pending = [i for i in plan["issues"] if i.get("status") != "done"]
        if not pending:
            plan = generate_sync_plan()
            pending = [i for i in plan["issues"] if i.get("status") != "done"]
            if not pending:
                logger.info("All issues are in sync – exiting.")
                break
        else:
            logger.info(f"Resuming existing plan with {len(pending)} pending issues.")
        try:
            execute_sync_plan(plan)
        except Exception as e:
            logger.error(f"Iteration {iteration} failed – will resume on next run: {e}")
            sys.exit(1)
    logger.info("Sync process completed.")

if __name__ == "__main__":
    main()