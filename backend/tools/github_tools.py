from github import Github
from dotenv import load_dotenv
import os

load_dotenv()

def get_github_client():
    token = os.getenv("GITHUB_TOKEN")
    return Github(token)

_repo_cache = {}

def get_repo(repo_url: str):
    if repo_url not in _repo_cache:
        client = get_github_client()
        parts = repo_url.rstrip("/").split("/")
        repo_path = f"{parts[-2]}/{parts[-1]}"
        _repo_cache[repo_url] = client.get_repo(repo_path)
    return _repo_cache[repo_url]

# def get_repo(repo_url : str):
#     client = get_github_client()
#     parts = repo_url.rstrip("/").split("/")
#     repo_path = f"{parts[-2]}/{parts[-1]}"
#     return client.get_repo(repo_path)

def get_file_tree(repo_url : str):
    repo = get_repo(repo_url)
    contents = repo.get_git_tree(sha="main", recursive = True)
    files = []
    for item in contents.tree:
        if item.type == "blob":
            files.append({
                "path" : item.path,
                "size" : item.size,
                "sha" : item.sha,
            })
    
    return files

def get_file_content(repo_url : str , file_path : str):
    repo = get_repo(repo_url)
    content = repo.get_contents(file_path)
    return content.decoded_content.decode("utf-8")

