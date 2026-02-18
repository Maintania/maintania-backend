from fastapi.responses import JSONResponse, RedirectResponse
import numpy as np
from app.github import *
from app.database import SessionLocal
from app.github_service import comment_on_issue, get_installation_repos, get_installation_token
from app.models import *
from sqlalchemy import func, desc
from fastapi import FastAPI, Depends, Query, APIRouter, Body, Request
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

from sentence_transformers import SentenceTransformer
import json
from app.llm_service import generate_fix

from pydantic import BaseModel


class FixRequest(BaseModel):
    repo_id: int
    title: str
    body: str

embedding_model = SentenceTransformer("all-MiniLM-L6-v2")


app = FastAPI()
router = APIRouter()

models.Base.metadata.create_all(bind=engine)
INSTALLATIONS = {}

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



def cosine_similarity(vec1, vec2):

    v1 = np.array(vec1)
    v2 = np.array(vec2)

    return float(
        np.dot(v1, v2) /
        (np.linalg.norm(v1) * np.linalg.norm(v2))
    )

def find_similar_fixes(db, query_embedding, limit=5):

    from app.models import FixKnowledge

    rows = db.query(FixKnowledge).all()

    results = []

    for row in rows:

        stored_embedding = json.loads(row.embedding)

        score = cosine_similarity(query_embedding, stored_embedding)

        results.append({
            "score": score,
            "data": row
        })

    results.sort(key=lambda x: x["score"], reverse=True)

    return results[:limit]


def create_embedding(text: str):
    """
    Convert text into vector embedding
    """
    embedding = embedding_model.encode(text)

    return embedding.tolist()


@app.get("/rate-limit")
def check_rate_limit():

    url = "https://api.github.com/rate_limit"

    response = requests.get(url, headers=headers)

    return response.json()


@app.get("/")
def root():
    return {"message": "AI GitHub Assistant running"}


@app.get("/login")
def login():
    return  {"message":"you are logined"}


@app.get("/github/callback")
async def github_callback(request: Request):
   print("FULL URL:", request.url)
   print("QUERY:", request.query_params)

   installation_id = request.query_params.get("installation_id")

   if not installation_id:
        return JSONResponse({"error": "missing installation_id"}, status_code=400)

   print("Installation ID:", installation_id)

   installation_id = request.query_params.get("installation_id")

   
   print("Installation ID:", installation_id)

   INSTALLATIONS["current"] = installation_id

   return RedirectResponse("http://localhost:3000/dashboard") 
 

@app.get("/github/repos")
async def list_repos():
 
    installation_id = INSTALLATIONS.get("current")

    if not installation_id:
        return {"error": "No installation found"}

    repos = get_installation_repos(installation_id)

    return repos

@app.post("/github/webhook")
async def github_webhook(request: Request):

    payload = await request.json()

    if payload.get("action") == "opened":

        installation_id = payload["installation"]["id"]
        issue_number = payload["issue"]["number"]
        repo_name = payload["repository"]["name"]
        owner = payload["repository"]["owner"]["login"]

        comment_on_issue(
            installation_id,
            owner,
            repo_name,
            issue_number,
            "Issue received 👀 Maintania will analyze this."
        )

    return {"ok": True}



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
            # time.sleep(sleep_time)

    return {
        "prs": total_pr,
        "commits": total_commits,
        "files": total_files,
        "processed_issues": processed_count
    }


@app.get("/issues/{issue_id}/files")
def get_issue_files(issue_id: int, db: Session = Depends(get_db)):

    files = db.query(CommitFile) \
        .join(Commit, Commit.id == CommitFile.commit_id) \
        .join(PullRequest, PullRequest.id == Commit.pr_id) \
        .filter(PullRequest.issue_id == issue_id) \
        .all()

    return [
        {
            "id": file.id,
            "filename": file.filename,
            "patch": file.patch,
            "additions": file.additions,
            "deletions": file.deletions,
            "changes": file.changes
        }
        for file in files
    ]


@app.post("/fix-knowledge/build")
def build_fix_knowledge(limit: int = 100, db: Session = Depends(get_db)):

    processed_issue_ids = db.query(FixKnowledge.issue_id).distinct().subquery()

    issues = db.query(Issue).filter(
        Issue.state == "closed",
        Issue.fix_synced == 1,
        ~Issue.id.in_(processed_issue_ids)
    ).limit(limit).all()
    print(len(issues))
    total = 1

    for issue in issues:
        print(f"{total}. started for issue: {issue.id}")
        prs = db.query(PullRequest).filter(
            PullRequest.issue_id == issue.id
        ).all()

        for pr in prs:

            commits = db.query(Commit).filter(
                Commit.pr_id == pr.id
            ).all()

            for commit in commits:

                files = db.query(CommitFile).filter(
                    CommitFile.commit_id == commit.id
                ).all()

                for file in files:

                    if not file.patch:
                        continue

                    exists = db.query(FixKnowledge).filter(
                        FixKnowledge.issue_id == issue.id,
                        FixKnowledge.filename == file.filename,
                        FixKnowledge.patch == file.patch
                    ).first()

                    if exists:
                        continue

                    # Create text for embedding
                    text = f"""
                    Issue: {issue.title}
                    {issue.body}

                    PR: {pr.title}

                    Commit: {commit.message}

                    File: {file.filename}

                    Patch:
                    {file.patch}
                    """

                    # Generate embedding
                    embedding = embedding_model.encode(text).tolist()

                    fix = FixKnowledge(
                        issue_id=issue.id,
                        issue_title=issue.title,
                        issue_body=issue.body,
                        pr_title=pr.title,
                        commit_message=commit.message,
                        filename=file.filename,
                        patch=file.patch,
                        repo_id=issue.repo_id,
                        embedding=json.dumps(embedding),
                        created_at=datetime.utcnow()
                    )

                    db.add(fix)
                    total += 1

    db.commit()

    return {
        "fixes_created": total
    }


@app.post("/ai/similar-fix")
def suggest_fix(
    issue_title: str = Body(...),
    issue_body: str = Body(...),
    db: Session = Depends(get_db)
):

    # Step 1: create query embedding
    query_text = f"{issue_title}\n{issue_body}"

    query_embedding = embedding_model.encode(query_text).tolist()

    # Step 2: load all FixKnowledge rows
    rows = db.query(FixKnowledge).all()

    similarities = []

    for row in rows:

        if not row.embedding:
            continue

        stored_embedding = json.loads(row.embedding)

        score = cosine_similarity(query_embedding, stored_embedding)

        similarities.append({
            "score": score,
            "row": row
        })

    # Step 3: sort by similarity
    similarities.sort(key=lambda x: x["score"], reverse=True)

    # Step 4: take top 5
    top_matches = similarities[:5]

    # Step 5: prepare response
    results = []

    for item in top_matches:

        row = item["row"]

        results.append({
            "similarity": round(item["score"], 4),
            "issue_title": row.issue_title,
            "commit_message": row.commit_message,
            "filename": row.filename,
            "patch": row.patch,
            "pr_title": row.pr_title
        })

    return {
        "query": issue_title,
        "matches": results
    }



@app.post("/ai/suggest-fix")
def suggest_fix(request: FixRequest, db: Session = Depends(get_db)):

    # Step 1: Create embedding for NEW issue
    text = f"{request.title}\n{request.body}"
    query_embedding = create_embedding(text)

    # Step 2: Load knowledge base
    fixes = db.query(FixKnowledge).filter(
        FixKnowledge.repo_id == request.repo_id
    ).all()

    # Step 3: Find best matches
    scored = []
    print(f"fixes found : {len(fixes)}")
    for fix in fixes:

        emb = json.loads(fix.embedding)

        score = cosine_similarity(query_embedding, emb)

        scored.append((score, fix))

    scored.sort(key=lambda x: x[0], reverse=True)

    best_fixes = [x[1] for x in scored[:3]]

    # Step 4: Prepare context
    context = ""

    for fix in best_fixes:

        context += f"""
Issue: {fix.issue_title}
Fix: {fix.commit_message}
File: {fix.filename}
Patch:
{fix.patch}
"""

    # Step 5: Call LLM

    issue_obj = type("IssueObj", (), {
        "title": request.title,
        "body": request.body
    })
    print('called generate_fix')
    result = generate_fix(issue_obj, "", context)

    return {
        "suggested_fix": result,
        "references": [
            {
                "id": fix.id,
                "issue": fix.issue_title,
                "file": fix.filename
            }
            for fix in best_fixes
        ]
    }