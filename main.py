from fastapi import FastAPI
from database import engine, SessionLocal
from models import Base, Repository, Issue
import github_service
import ai_service
import json

app = FastAPI()

# Create tables
Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return {"message": "GitHub AI Assistant running"}


# Fetch and store repos
@app.get("/repos/store")
def store_repos():

    db = SessionLocal()

    repos = github_service.fetch_user_repos()

    saved = []

    for repo in repos:

        exists = db.query(Repository).filter(
            Repository.github_id == repo["id"]
        ).first()

        if not exists:

            new_repo = Repository(
                github_id=repo["id"],
                name=repo["name"],
                owner=repo["owner"]["login"],
                private=repo['private']
            )

            db.add(new_repo)
            db.commit()

            saved.append(repo["name"])

    db.close()

    return {"saved_repos": saved}


# Fetch and store issues
@app.get("/repos/{owner}/{repo}/issues/store")
def store_issues(owner: str, repo: str):

    db = SessionLocal()

    issues = github_service.fetch_repo_issues(owner, repo)

    saved = []

    for issue in issues:

        exists = db.query(Issue).filter(
            Issue.github_id == issue["id"]
        ).first()

        if not exists:

            new_issue = Issue(
                github_id=issue["id"],
                owner=owner,
                repo=repo,
                number=issue["number"],
                title=issue["title"],
                body=issue.get("body", ""),
                state=issue["state"]
            )

            db.add(new_issue)
            db.commit()

            saved.append(issue["title"])

    db.close()

    return {"saved_issues": saved}
