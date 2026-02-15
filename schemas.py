from pydantic import BaseModel

class RepoSchema(BaseModel):

    github_id: int
    name: str
    owner: str


class IssueSchema(BaseModel):

    github_id: int
    title: str
    body: str
    state: str
