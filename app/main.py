from app.github import *
from app.database import SessionLocal
from app.models import *
from sqlalchemy import func, desc
from fastapi import FastAPI, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime
from app.database import engine, get_db
from app import models
from app.models import Issue, PullRequest, Commit, CommitFile
from app.github import (
    get_issue_timeline,
    get_pr_commits,
    get_commit
)
import time


app = FastAPI()

models.Base.metadata.create_all(bind=engine)

def parse_github_date(date_str):

    if not date_str:
        return None

    return datetime.strptime(
        date_str,
        "%Y-%m-%dT%H:%M:%SZ"
    )

def to_github_iso(dt):

    if not dt:
        return None

    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def get_latest_issue_timestamp(db: Session):

    latest = db.query(
        func.max(Issue.updated_at)
    ).scalar()

    return latest



@app.get("/rate-limit")
def check_rate_limit():

    url = "https://api.github.com/rate_limit"

    response = requests.get(url, headers=headers)

    return response.json()


@app.get("/")
def root():
    return {"message": "AI GitHub Assistant running"}

@app.get("/repos/{username}")
def fetch_and_store_repos(username: str, db: Session = Depends(get_db)):

    # Step 1: Fetch repos from GitHub
    github_repos = get_repos(username)

    stored = 0
    skipped = 0

    for r in github_repos:

        # Skip if repo already exists
        existing = db.query(Repo).filter(
            Repo.github_id == r["id"]
        ).first()

        if existing:
            skipped += 1
            continue

        new_repo = Repo(
            github_id=r["id"],
            owner=r["owner"]["login"],
            name=r["name"],
            description=r.get("description"),
            private=r.get("private", False),
            created_at=datetime.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ")
        )

        db.add(new_repo)
        stored += 1

    db.commit()

    return {
        "fetched": len(github_repos),
        "stored": stored,
        "skipped": skipped
    }



@app.get("/repos/{owner}/{repo}/issues/store")
def store_issues(
    owner: str,
    repo: str,

    per_page: int = Query(100, le=100),
    max_pages: int = Query(10),

    state: str = Query("all"),

    sort: str = Query("created"),
    direction: str = Query("desc"),

    use_db_since: bool = Query(True),

    db: Session = Depends(get_db)
):

    total_stored = 0
    total_skipped = 0

    # STEP 1: Get latest timestamp from DB
    since = None

    # if use_db_since:

    #     latest_timestamp = get_latest_issue_timestamp(db)

    #     since = to_github_iso(latest_timestamp)

    #     print("Using since:", since)

    page = 1

    for _ in range(max_pages):

        issues = get_issues(
            owner=owner,
            repo=repo,
            page=page,
            per_page=per_page,
            state=state,
            since=since,
            sort=sort,
            direction=direction
        )

        if not issues:
            print('no data found')
            break

        for issue in issues:

            if "pull_request" in issue:
                continue

            existing = db.query(Issue).filter(
                Issue.github_id == issue["id"]
            ).first()

            if existing:
                total_skipped += 1
                continue

            new_issue = Issue(
                github_id=issue["id"],
                number=issue["number"],
                title=issue["title"],
                body=issue.get("body"),
                state=issue["state"],
                user=issue["user"]["login"],
                comments_count=issue["comments"],
                html_url=issue["html_url"],
                created_at=parse_github_date(issue["created_at"]),
                updated_at=parse_github_date(issue["updated_at"]),
                closed_at=parse_github_date(issue["closed_at"])
                if issue.get("closed_at")
                else None
            )

            db.add(new_issue)
            total_stored += 1

        db.commit()

        print(f"Processed page {page}")

        page += 1

    return {
        "stored": total_stored,
        "skipped": total_skipped,
        "since_used": since
    }


@app.get("/repos/{owner}/{repo}/sync-fixes")
def sync_fixes(
    owner: str,
    repo: str,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    batch_size = 10  # number of issues to process before sleeping

    # Correct filter for SQLite/SQLAlchemy
    issues = db.query(Issue).filter(
        Issue.state == "closed",
        (Issue.fix_synced == False) | (Issue.fix_synced == None)
    ).order_by(desc(Issue.updated_at)).limit(limit).all()

    print(f"Processing {len(issues)} issues...")

    sleep_time = 600 # seconds to sleep (10 minutes)
    processed_count = 1
    total_pr = 0
    total_commits = 0
    total_files = 0

    for issue in issues:

        timeline = get_issue_timeline(owner, repo, issue.number)

        for event in timeline:

            if event.get("event") != "cross-referenced":
                continue

            source = event.get("source")
            if not source:
                continue

            pr_data = source.get("issue")
            if not pr_data or "pull_request" not in pr_data:
                continue

            pr_number = pr_data["number"]

            # Check if PR already exists
            existing_pr = db.query(PullRequest).filter(
                PullRequest.github_id == pr_data["id"]
            ).first()
            if existing_pr:
                continue

            # CREATE PR linked to Issue
            pr = PullRequest(
                github_id=pr_data["id"],
                number=pr_number,
                title=pr_data["title"],
                body=pr_data.get("body"),
                state=pr_data["state"],
                html_url=pr_data["html_url"],
                repo_id=issue.repo_id,
                issue_id=issue.id  # LINK PR → ISSUE
            )

            db.add(pr)
            db.commit()
            db.refresh(pr)

            total_pr += 1

            # FETCH commits for PR
            commits = get_pr_commits(owner, repo, pr_number)
            for c in commits:

                commit_detail = get_commit(owner, repo, c["sha"])

                # CREATE commit linked to PR
                commit = Commit(
                    sha=c["sha"],
                    message=c["commit"]["message"],
                    author=c["commit"]["author"]["name"],
                    repo_id=issue.repo_id,
                    pr_id=pr.id  # LINK COMMIT → PR
                )

                db.add(commit)
                db.commit()
                db.refresh(commit)

                total_commits += 1

                # SAVE commit files linked to commit
                for file in commit_detail.get("files", []):
                    commit_file = CommitFile(
                        commit_id=commit.id,  # LINK FILE → COMMIT
                        filename=file["filename"],
                        patch=file.get("patch"),
                        additions=file["additions"],
                        deletions=file["deletions"],
                        changes=file["changes"]
                    )

                    db.add(commit_file)
                    total_files += 1

                db.commit()

        # Mark issue as synced
        issue.fix_synced = True
        db.commit()      
        print('processed:',issue.id,':',processed_count)
        processed_count=processed_count+1
        if processed_count % batch_size == 0:
            print(f"Processed {processed_count} issues. Sleeping for {sleep_time} seconds to avoid API limits...")
            time.sleep(sleep_time)

    return {
        "prs": total_pr,
        "commits": total_commits,
        "files": total_files,
        "processed_issues": processed_count

    }


