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

tag_cache = {}  # name -> {"id": id, "slug": slug}
user_cache = {}

# ---------------------------------------------------------
# GitHub helpers
# ---------------------------------------------------------

def gh_paginated(url, params=None):
    """Yield all items across GitHub pagination with rate-limit handling."""
    while url:
        r = requests.get(url, headers=gh_headers, params=params)
        
        if r.status_code == 403:
            reset_time = r.headers.get("X-RateLimit-Reset")
            if reset_time:
                wait_sec = max(int(reset_time) - int(time.time()), 0) + 2
                logger.warning(f"Rate limit hit! Waiting {wait_sec}s until reset...")
                time.sleep(wait_sec)
                continue # Retry this same URL
        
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
        tag_cache[t["name"]] = {"id": t["id"], "slug": t["slug"]}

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
    slug = r.json()["slug"]
    tag_cache[name] = {"id": tid, "slug": slug}
    return tag_cache[name]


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

    title_full = f"Github issue number #{number}"
    payload = {
        "title": title_full,
        "description": f"# {title}\n\n{description}",
        "tagIds": tag_ids
    }

    r = requests.post(
        f"{FIDER_HOST}/api/v1/posts",
        headers=headers,
        json=payload
    )

    if r.status_code == 400 and "already been posted before" in r.text:
        logger.info(f"Post with title '{title_full}' already exists. Finding it...")
        existing = find_post_by_title(title_full)
        if existing:
            return existing
        else:
            logger.error(f"Fider says duplicate exists but search failed for '{title_full}'")
            r.raise_for_status()

    try:
        r.raise_for_status()
    except Exception as e:
        logger.error(f"Failed to create post: {r.text}")
        raise
    return r.json()


def find_post_by_title(title):
    """Search for a post by title in the Fider API.
    Fider doesn't have a direct 'getByTitle' API, so we list and filter.
    """
    # We could use a search query if Fider supports it, but listing works for small/medium sets
    # or we can use the search endpoint if available
    r = requests.get(f"{FIDER_HOST}/api/v1/posts", headers=fider_headers)
    r.raise_for_status()
    posts = r.json()
    for p in posts:
        if p["title"] == title:
            return p
    return None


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


def delete_post(post_number):
    r = requests.delete(
        f"{FIDER_HOST}/api/v1/posts/{post_number}",
        headers=fider_headers
    )
    r.raise_for_status()


def assign_tag_to_post(post_number, tag_slug):
    r = requests.post(
        f"{FIDER_HOST}/api/v1/posts/{post_number}/tags/{tag_slug}",
        headers=fider_headers
    )
    # 409 Conflict = already tagged
    if r.status_code not in (200, 201, 409):
        r.raise_for_status()


def add_vote(post_number, user_id):
    headers = dict(fider_headers)
    headers["X-Fider-UserID"] = str(user_id)
    r = requests.post(
        f"{FIDER_HOST}/api/v1/posts/{post_number}/votes",
        headers=headers
    )
    # 409 Conflict = already voted
    if r.status_code not in (200, 201, 409):
        r.raise_for_status()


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


REACTION_MAP = {
    "+1": "👍", "-1": "👎", "laugh": "😄", "confused": "😕",
    "heart": "❤️", "hooray": "🎉", "rocket": "🚀", "eyes": "👀"
}


def gh_reactions(url):
    try:
        raw = list(gh_paginated(url, {"per_page": 100}))
        counts = {}
        for r in raw:
            c = r["content"]
            counts[c] = counts.get(c, 0) + 1
        return counts
    except Exception as e:
        logger.warning(f"Failed to fetch reactions from {url}: {e}")
        return {}


def format_reactions(counts):
    if not counts:
        return ""
    lines = [f"{REACTION_MAP[k]} {v}" for k, v in counts.items() if k in REACTION_MAP]
    if not lines:
        return ""
    return "\n\n" + " | ".join(lines)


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
    """Fetch all issues from GitHub and build/resume a master plan."""
    logger.info(f"Generating sync plan from {GITHUB_REPO}")
    url = f"https://api.github.com/repos/{GITHUB_REPO}/issues"
    
    plan = load_plan()
    existing_issues = {i["number"]: i for i in plan.get("issues", [])}
    new_issues_list = []
    
    count = 0
    for issue in gh_paginated(url, {"state": "all", "per_page": 100}):
        if not SYNC_PRS and "pull_request" in issue:
            continue
        if MAX_ISSUES and count >= MAX_ISSUES:
            break
        
        number = issue["number"]
        
        # Check if we already have this issue and if it has details
        if number in existing_issues:
            existing = existing_issues[number]
            if existing.get("details_fetched") or existing.get("status") == "done":
                new_issues_list.append(existing)
                count += 1
                continue

        status = "pending"
        issue_data = {
            "number": number,
            "title": issue["title"],
            "user": issue["user"]["login"],
            "labels": [l["name"] for l in issue["labels"]],
            "state": issue["state"],
            "html_url": issue["html_url"],
            "body": issue.get("body") or "",
            "status": status,
            "steps_done": [],
            "details_fetched": False
        }

        # Fetch details
        logger.info(f"Fetching details for issue #{number} ({count+1})")
        
        # Fetch issue reactions
        react_url = f"https://api.github.com/repos/{GITHUB_REPO}/issues/{number}/reactions"
        issue_data["reactions"] = gh_reactions(react_url)

        # Fetch comments with their reactions
        comments = []
        for comment in gh_issue_comments(number):
            c_data = {
                "id": comment["id"],
                "user": comment["user"]["login"],
                "body": comment.get("body") or ""
            }
            c_react_url = f"https://api.github.com/repos/{GITHUB_REPO}/issues/comments/{comment['id']}/reactions"
            c_data["reactions"] = gh_reactions(c_react_url)
            comments.append(c_data)
        
        issue_data["comments"] = comments
        issue_data["details_fetched"] = True
        
        new_issues_list.append(issue_data)
        count += 1
        
        # Save plan incrementally every 5 issues
        if count % 5 == 0:
            plan["issues"] = new_issues_list + [existing_issues[n] for n in existing_issues if n not in {i["number"] for i in new_issues_list}]
            save_plan(plan)
            logger.info(f"Checkpoint: Plan saved with {len(new_issues_list)} issues fetched.")

    plan["issues"] = new_issues_list
    save_plan(plan)
    logger.info(f"Sync plan complete with {len(new_issues_list)} issues.")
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
        
        steps = issue_entry.get("steps_done", [])
        fider_post_number = issue_entry.get("fider_post_number")

        try:
            # Step 1: Create Post
            if "post_created" not in steps:
                uid = create_user(issue_entry["user"])
                metadata = build_metadata({
                    "number": issue_number,
                    "state": issue_entry["state"],
                    "html_url": issue_entry["html_url"],
                    "assignees": [],
                    "milestone": None
                })
                # Add reactions to post body
                react_text = format_reactions(issue_entry.get("reactions", {}))
                body = issue_entry["body"] + react_text + metadata
                
                # create_post takes tag_ids but they are ignored, we'll assign them in step 2
                post = create_post(issue_number, issue_entry["title"], body, [], uid)
                fider_post_number = post["number"]
                issue_entry["fider_post_number"] = fider_post_number
                steps.append("post_created")
                issue_entry["steps_done"] = steps
                save_plan(plan)
                logger.info(f"Post created: Fider #{fider_post_number}")

            # Step 2: Assign Tags
            if "tags_assigned" not in steps:
                label_tags = []
                for label_name in issue_entry["labels"]:
                    label_tags.append(create_tag(f"label:{label_name}"))
                label_tags.append(create_tag(f"state:{issue_entry['state']}"))
                label_tags.append(create_tag(f"repo:{GITHUB_REPO.split('/')[1]}"))
                
                for t_obj in label_tags:
                    assign_tag_to_post(fider_post_number, t_obj["slug"])
                
                steps.append("tags_assigned")
                issue_entry["steps_done"] = steps
                save_plan(plan)
                logger.info(f"Tags assigned to Fider #{fider_post_number}")

            # Step 3: Issue reactions as Votes (backward compatibility with original plan)
            # and initial subscription of author if they didn't already
            if "votes_synced" not in steps:
                # We skip individual votes for emojis now since we embed them as text,
                # but we still want the author to be "subscribed" (voted)
                author_uid = create_user(issue_entry["user"])
                add_vote(fider_post_number, author_uid)
                
                steps.append("votes_synced")
                issue_entry["steps_done"] = steps
                save_plan(plan)

            # Step 4: Comments and Commenter Subscriptions
            if "comments_synced" not in steps:
                voted_users = {issue_entry["user"]} # Author already voted
                for comment in issue_entry.get("comments", []):
                    cuid = create_user(comment["user"])
                    
                    # Add reactions to comment body
                    c_react_text = format_reactions(comment.get("reactions", {}))
                    c_body = comment["body"] + c_react_text
                    
                    add_comment(fider_post_number, c_body, cuid)
                    
                    # Auto-subscribe first time commenters
                    if comment["user"] not in voted_users:
                        add_vote(fider_post_number, cuid)
                        voted_users.add(comment["user"])
                    
                    time.sleep(0.1)
                
                steps.append("comments_synced")
                issue_entry["steps_done"] = steps
                issue_entry["status"] = "done"
                save_plan(plan)
                logger.info(f"Successfully synced issue #{issue_number}")
                time.sleep(0.2)
                
        except Exception as e:
            logger.error(f"Failed to sync issue #{issue_number}: {e}")
            # If we just created the post and failed immediately, try to rollback
            if steps == ["post_created"] and fider_post_number:
                logger.info(f"Rolling back partial post #{fider_post_number}")
                try:
                    delete_post(fider_post_number)
                    issue_entry["steps_done"] = []
                    issue_entry["fider_post_number"] = None
                    save_plan(plan)
                except Exception as re:
                    logger.warning(f"Rollback failed: {re}")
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