from neo4j import GraphDatabase
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
from tools.github_tools import get_repo, get_file_content
from dotenv import load_dotenv
import os
import json

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth = (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
)

llm = ChatGroq(
    api_key = os.getenv("GROQ_API_KEY"),
    model = "llama-3.3-70b-versatile"
)


# Dead code detection
def find_dead_code_candidates(repo_url : str) -> list:
    """Find files with zero incoming edges - nothing depends on them"""
    with driver.session() as session:
        result = session.run("""
                             MATCH (f:File {repo : $repo})
                             WHERE NOT (f) <- [:DEPENDS_ON]-()
                             AND NOT f.path CONTAINS 'README'
                             AND NOT f.path CONTAINS '__intit__'
                             AND NOT f.path CONTAINS 'main'
                             AND NOT f.path CONTAINS 'config'
                             RETURN f.path as path, f.purpose as purpose
                             """, repo = repo_url)
        records = result.data()
        return [{"path" : r["path"], "purpose" : r["purpose"]} for r in records]
    
def verify_dead_code(repo_url : str, file_path : str, purpose : str) -> dict:
    """Ask LLM to verify if this file is truly dead or has hidden usage"""
    try:
        content = get_file_content(repo_url, file_path)
        response = llm.invoke([HumanMessage(content = f"""
                                            Analyze this file and determine if it is dead code.
                                            Dead code means : not imported anywhere, not an entry poitn , not a config file,
                                            not a test file, and serves no active purpose.
                                            
                                            File path : {file_path}
                                            File purpose : {purpose}
                                            File content : {content[:2000]}

                                            Return ONLY a JSON object:
                                            {{
                                                "is_dead" : true or false,
                                                "confidence" : "high" or "medium" or "low",
                                                "reason" : "one sentence explanation"
                                            }}

                                            """)])
        raw = response.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw - raw[4:]

        return  json.loads(raw.strip())
    except Exception as e:
        return {"is_dead" : False, "confidence" : "low", "reason" : str(e)}


# Criticak Path documentation 

def find_critical_files(repo_url : str) -> list:
    """Find most depended-upon files - highest incoming edges"""
    with driver.session() as session:
        result = session.run("""
                            MATCH (f: File {repo : $repo}) <-[:DEPENDS_ON]-(dependent)
                            RETURN f.path as path, f.purpose as purpose,
                                count(dependent) as dependents
                            ORDER BY dependents DESC
                            LIMIT 5
                        """, repo = repo_url)
        records = result.data()
    return [{"path" : r["path"], "purpose" : r["purpose"], "dependents" : r["dependents"]} for r in records]
    

def generate_documentation(repo_url : str, file_path : str, purpose : str, dependents : int) -> str:
    """Generate targeted documentation for critical diles"""
    try:
        content = get_file_content(repo_url, file_path)
        response = llm.invoke([HumanMessage( content = f"""
                                            Write clear technical documentation for this file.
                                            This file is critical - {dependents} other files depend on it.

                                            File : {file_path}
                                            Purpose : {purpose}
                                            Content : {content[:3000]}

                                            Write documentation that includes:
                                            -What this file does
                                            -Key functions/classes and what they do
                                            -How other files should use it
                                            -Any important warning or gotchas

                                            Write in markdown format. Be concise but complete.
                                        """)])
        return response.content
    except Exception as e:
        return f"could not generate documentation : {str(e)}"
    

#PR creation

def create_documentation_pr(repo_url : str, file_path : str, documentation : str):
    """Commit documentation and open a PR"""
    try:
        repo = get_repo(repo_url)
        doc_file_path = f"docs/repomap/{file_path.replace('/','_')}.md"
        commit_message = f"docs : add RepoMap documentation for {file_path}"
        pr_title = f"[RepoMap] Add documentation for { file_path }"
        pr_body = f"""
## RepoMap Autonomous Documentation

This PR was automatically generated by RepoMap's Maintenance Agent.

**File documented:** `{file_path}`
**Reason:** This is a critical file with multiple dependents in the codebase.

### Generated Documentation

{documentation[:500]}...

---
*Generated by RepoMap — AI-powered codebase maintenance*

"""
        #branch
        main_branch = repo.get_branch("main")
        branch_name = f"repomap/docs-{file_path.replace('/','-').replace('.','-')}"

        repo.create_git_ref(
            ref = f"refs/heads/{branch_name}",
            sha = main_branch.commit.sha
        )

        # file creation
        repo.create_file(
            path = doc_file_path,
            message = commit_message,
            content = documentation,
            branch = branch_name
        )

        # open PR
        pr = repo.create_pull(
            tittle = pr.tittle,
            body = pr.body,
            head = branch_name,
            base = "main"
        )

        return {"pr_url" : pr.html_url, "branch" : branch_name}
    except Exception as e:
        return {"error" : str(e)}
    

# Maintainance

def run_maintenance(repo_url : str) -> dict:
    report = {
        "dead_code" : [],
        "documentation_prs" : [],
        "critical_files" : []
    }

    print("\n Scanning dead code...")
    candidates = find_dead_code_candidates(repo_url)
    print(f"Found {len(candidates)} condidates to verify")

    for candidate in candidates:
        verification = verify_dead_code(
            repo_url,
            candidate["path"],
            candidate["purpose"]
        )
        if verification["is_dead"] and verification["confidence"] == "high":
            print(f" Dead code found : {candidate['path']} - {verification['reason']}")
            report["dead_code"].append({
                "path" : candidate["path"],
                "reason" : verification["reason"]
            })

        else:
            print(f"active  : {candidate['path']}")

    
    print("\n Finding critical files...")
    critical_files = find_critical_files(repo_url)
    report["critical_files"] = critical_files

    for file in critical_files:
        print("f Generating docs for {file['path']} ({file['dependents']} dependents)...")
        documentation = generate_documentation(
            repo_url,
            file["path"],
            file["purpose"],
            file["dependence"]
        )

        print(f" Opening PR for {file["path"]}...")
        pr_result = create_documentation_pr(repo_url, file["path"], documentation)
        report["documentation_prs"].append({
            "file" : file["path"],
            "result" : pr_result
        })

    return report