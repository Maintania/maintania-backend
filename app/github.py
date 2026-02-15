import requests

GITHUB_TOKEN = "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"

headers = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json"

}



def get_repos(username):
    url = f"https://api.github.com/users/{username}/repos"
    response = requests.get(url, headers=headers)
    return response.json()



def get_issues(
    owner,
    repo,
    page=1,
    per_page=30,
    state="all",
    since=None,
    sort="created",        # created, updated, comments
    direction="desc"       # desc = newest first, asc = oldest first
):

    url = f"https://api.github.com/repos/{owner}/{repo}/issues"

    params = {
        "page": page,
        "per_page": per_page,
        "state": state,
        "sort": sort,
        "direction": direction
    }

    if since:
        params["since"] = since

    response = requests.get(
        url,
        headers=headers,
        params=params
    )

    return response.json()


def get_issue_timeline(owner, repo, issue_number):

    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}/timeline"

    headers_with_preview = headers.copy()

    headers_with_preview["Accept"] = "application/vnd.github+json"

    response = requests.get(
        url,
        headers=headers_with_preview
    )

    return response.json()


def get_pr(pr_url):

    response = requests.get(
        pr_url,
        headers=headers
    )

    return response.json()


def get_pr_commits(owner, repo, pr_number):

    url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}/commits"

    response = requests.get(
        url,
        headers=headers
    )

    return response.json()


def get_commit(owner, repo, sha):

    url = f"https://api.github.com/repos/{owner}/{repo}/commits/{sha}"

    response = requests.get(
        url,
        headers=headers
    )

    return response.json()
