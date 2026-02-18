import jwt
import time
import requests
from dotenv import load_dotenv
import os
load_dotenv()

GITHUB_APP_PRIVATE_KEY=os.getenv("GITHUB_APP_PRIVATE_KEY")
GITHUB_APP_ID=os.getenv("GITHUB_APP_ID")


def generate_jwt():
    payload = {
        "iat": int(time.time()),
        "exp": int(time.time()) + (10 * 60),
        "iss": GITHUB_APP_ID,
    }

    return jwt.encode(payload, GITHUB_APP_PRIVATE_KEY, algorithm="RS256")

def get_installation_token(installation_id: str):
    jwt_token = generate_jwt()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Accept": "application/vnd.github+json",
    }

    res = requests.post(
        f"https://api.github.com/app/installations/{installation_id}/access_tokens",
        headers=headers,
    )
    data = res.json()

    if "token" not in data:
       return {"message":" Failed to get token"}
    return data["token"]


def get_installation_repos(installation_id):

    token =get_installation_token(installation_id)
    url = "https://api.github.com/installation/repositories"

    res = requests.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json"
        }
    )

    return res.json()

def comment_on_issue(installation_id, owner, repo, issue_number, comment_body):

    token = get_installation_token(installation_id)

    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}/comments"

    res = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json"
        },
        json={
            "body": comment_body
        }
    )

    return res.json()