from neo4j import GraphDatabase
from tools.github_tools import get_repo
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth = (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
)

def get_file_commits(repo_url : str, file_path : str, max_commits : int = 10) -> list:
    repo = get_repo(repo_url)
    commits = repo.get_commits(path = file_path)
    result = []
    for i,  commit in enumerate(commits):
        if i >= max_commits:
            break
        result.append({
            "sha" : commit.sha[:7],
            "message" : commit.commit.message.split("\n")[0],
            "author" : commit.commit.author.name,
            "date" : commit.commit.author.date.isoformat()
        })
    return result

def attach_history_to_node(tx, file_path : str, repo_url : str, commits: list):
    params = {
            "path" : file_path,
            "repo" : repo_url,
            "last_commit" : commits[0]["message"] if commits else "",
            "last_author" : commits[0]["author"] if commits else "",
            "last_date" : commits[0]["date"] if commits else "",
            "commit_count" : len(commits),
            "commit_history" : str(commits)
        }
    
    tx.run("""
           MATCH (f: File {path : $path, repo : $repo})
           SET f.last_commmit = $last_commit,
           f.last_author = $last_author,
           f.last_date = $last_date,
           f.commit_count = $commit_count,
           f.commit_history = $commit_history
        """,params)
    
def run_history_agent( repo_url : str, file_paths : list):
    print(f"Fetching commit history for {len(file_paths)} files...")
    with driver.session() as session:
        for i, path in enumerate(file_paths):
            print(f"History {i+1}/{len(file_paths)} : {path}")
            try:
                commits = get_file_commits(repo_url, path)
                session.execute_write(
                    attach_history_to_node,
                    path,
                    repo_url,
                    commits
                )
            except Exception as e:
                print(f"Error on {path} : {str(e)}")

    print("History agent done")

