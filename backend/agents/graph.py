from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth = (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
)

def clear_graph(repo_url : str):
    with driver.session() as session:
        session.run("MATCH (n {repo: $repo}) DETACH DELETE n", repo=repo_url)
    

def create_file_node(tx, file : dict, repo_url : str):
    tx.run("""
           MERGE (f:File { path: $path, repo: $repo})
           SET f.purpose = $purpose,
           f.exports = $exports
        """,
            path = file["path"],
            repo = repo_url,
            purpose = file.get("purpose", ""),
            exports = str(file.get("exports", []))
           )
    

def create_dependency_edge(tx, from_path : str, to_path : str, repo_url = str):
    tx.run("""
           MATCH (a : File {path : $from_path, repo : $repo})
           MATCH (b : File {path : $to_path, repo : $repo})
           MERGE (a)-[:DEPENDS_ON]->(b)
        """,
            from_path = from_path,
            to_path = to_path,
            repo = repo_url
    )
    
def build_graph(repo_url : str, analyzed_files : list):
    print("clearing old graph data...")
    clear_graph(repo_url)

    print("creating file nodes...")
    with driver.session() as session:
        for file in analyzed_files:
            session.execute_write(create_file_node, file, repo_url)

    print("creating dependency edges...")
    file_paths = {f["path"] for f in analyzed_files}
    with driver.session() as session:
        for file in analyzed_files:
            for dep in file.get("dependencies", []):
                if dep in file_paths:
                    session.execute_write(
                        create_dependency_edge,
                        file["path"],
                        dep,
                        repo_url
                    )


    print(f"Graph built with {len(analyzed_files)} nodes")
    return {"nodes " : len(analyzed_files), "repo " : repo_url }
