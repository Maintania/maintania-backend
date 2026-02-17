from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from app.database import Base



class Repo(Base):
    __tablename__ = "repos"
    id = Column(Integer, primary_key=True)
    github_id = Column(Integer, unique=True)
    owner = Column(String, index=True)
    name = Column(String, index=True)
    description = Column(Text)
    private = Column(Boolean)
    created_at = Column(DateTime)


class Issue(Base):
    __tablename__ = "issues"
    id = Column(Integer, primary_key=True)
    github_id = Column(Integer, unique=True)
    number = Column(Integer)
    title = Column(String)
    body = Column(Text)
    state = Column(String)
    user = Column(String)
    comments_count = Column(Integer)
    html_url = Column(String)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    closed_at = Column(DateTime)

    repo_id = Column(Integer, ForeignKey("repos.id"))
    fix_synced = Column(Boolean, default=False, index=True)


class PullRequest(Base):
    __tablename__ = "pull_requests"
    id = Column(Integer, primary_key=True)
    github_id = Column(Integer, unique=True)
    number = Column(Integer)
    title = Column(String)
    body = Column(Text)
    state = Column(String)
    merged = Column(Boolean)
    merged_at = Column(DateTime)
    html_url = Column(String)

    repo_id = Column(Integer, ForeignKey("repos.id"))
    issue_id = Column(Integer, ForeignKey("issues.id"))  # LINK TO ISSUE


class Commit(Base):
    __tablename__ = "commits"
    id = Column(Integer, primary_key=True)
    sha = Column(String, unique=True)
    message = Column(Text)
    author = Column(String)
    created_at = Column(DateTime)

    repo_id = Column(Integer, ForeignKey("repos.id"))
    pr_id = Column(Integer, ForeignKey("pull_requests.id"))  # LINK TO PR


class CommitFile(Base):
    __tablename__ = "commit_files"
    id = Column(Integer, primary_key=True)
    commit_id = Column(Integer, ForeignKey("commits.id"))  # LINK TO COMMIT
    filename = Column(String)
    patch = Column(Text)
    additions = Column(Integer)
    deletions = Column(Integer)
    changes = Column(Integer)


class FixKnowledge(Base):
    __tablename__ = "fix_knowledge"
    id = Column(Integer, primary_key=True)
    issue_id = Column(Integer, ForeignKey("issues.id"))
    issue_title = Column(Text)
    issue_body = Column(Text)
    pr_title = Column(Text)
    commit_message = Column(Text)
    filename = Column(String)
    patch = Column(Text)
    created_at = Column(DateTime)
    repo_id = Column(Integer, ForeignKey("repos.id"))
    embedding = Column(Text)
