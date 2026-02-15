import requests
from config import GITHUB_HEADERS


def fetch_user_repos():

    url = "https://api.github.com/user/repos"

    response = requests.get(url, headers=GITHUB_HEADERS)

    return response.json()


def fetch_repo_issues(owner, repo, state, per_page, page, max_pages):

    all_issues = []

    current_page = page

    while current_page < page + max_pages:
        print(f'{current_page} in while')
        url = f"https://api.github.com/repos/{owner}/{repo}/issues"

        params = {
            "state": state,
            "per_page": per_page,
            "page": current_page,
            "direction": "asc"

        }

        response = requests.get(
            url,
            headers=GITHUB_HEADERS,
            params=params
        )
        print(response.json())
        if response.status_code != 200:
            print("GitHub API error:", response.text)
            break
        issues = response.json()

        if not issues:
            print('in not issues')
            break

        all_issues.extend(issues)
        print(f'{current_page} in while')

        current_page += 1

    return all_issues