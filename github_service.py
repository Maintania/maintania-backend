import requests
from config import GITHUB_HEADERS


def fetch_user_repos():

    url = "https://api.github.com/user/repos"

    response = requests.get(url, headers=GITHUB_HEADERS)

    return response.json()


def fetch_repo_issues(owner, repo):

    url = f"https://api.github.com/repos/{owner}/{repo}/issues"

    response = requests.get(url, headers=GITHUB_HEADERS)

    return response.json()
