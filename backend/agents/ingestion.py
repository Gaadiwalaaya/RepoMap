from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
from tools.github_tools import get_file_tree, get_file_content
from dotenv import load_dotenv
import os
import json
import re

load_dotenv()

llm = ChatGroq(
    api_key = os.getenv("GROQ_API_KEY"),
    model = "llama-3.3-70b-versatile"
)

SUPPORTED_EXTENSIONS = [
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".java", ".go", ".rs", ".cpp", ".c",
    ".md", ".json", ".yaml", ".yml", ".toml"
]

SKIP_DIRS = [
    ".github", ".devcontainer", "docs", "examples",
    "tests", "test", "__pycache__", "node_modules",
    "dist", "build", ".pre-commit", ".readthedocs"
]

def should_skip(path: str) -> bool:
    return any(path.startswith(skip) for skip in SKIP_DIRS)

def should_process_file(path : str) -> bool:
    return any(path.endswith(ext) for ext in SUPPORTED_EXTENSIONS)


def extract_imports_with_regex(content: str, file_path: str) -> list:
    imports = []
    if file_path.endswith(".py"):
        patterns = [
            r'^import\s+([\w.]+)',
            r'^from\s+([\w.]+)\s+import'
        ]
    elif file_path.endswith((".js", ".ts", ".jsx", ".tsx")):
        patterns = [
            r'import.*from\s+[\'\"]([\w./]+)[\'\"]',
            r'require\([\'\"]([\w./]+)[\'\"]\)'
        ]
    else:
        return []

    for pattern in patterns:
        matches = re.findall(pattern, content, re.MULTILINE)
        imports.extend(matches)
    return list(set(imports))

def get_purpose(file_path: str, content: str) -> str:
    try:
        response = llm.invoke([HumanMessage(content=f"""
        In ONE sentence, what does this file do?
        File: {file_path}
        Content: {content[:1000]}
        Return only the sentence, nothing else.
        """)])
        return response.content.strip()
    except Exception as e:
        return "Could not analyze"

def analyze_file(repo_url: str, file_path: str) -> dict:
    try:
        content = get_file_content(repo_url, file_path)
        imports = extract_imports_with_regex(content, file_path)
        purpose = get_purpose(file_path, content)
        return {
            "path": file_path,
            "purpose": purpose,
            "imports": imports,
            "exports": [],
            "dependencies": imports
        }
    except Exception as e:
        print(f"ERROR on {file_path}: {str(e)}")
        return {
            "path": file_path,
            "purpose": "Could not analyze",
            "imports": [],
            "exports": [],
            "dependencies": [],
            "error": str(e)
        }
# def analyze_file(repo_url : str, file_path : str) -> dict:
#     try:
#         content = get_file_content(repo_url, file_path)
#         response = llm.invoke([HumanMessage(content=f"""
#                                             Analyze this file and return ONLY a JSON object with these fields :
#                                             - purpose : what this file does in one sentence
#                                             - imports : list of files or modules it imports
#                                             - exports : lost of functions or classes it exposes
#                                             - dependencies : list of internal files it depends on
                                            
#                                             File path : {file_path}
#                                             Content:
#                                             {content[:3000]}
                                            
#                                             Return ONLY valid JSON, nothing else.
#                                             """)])
        
#         # result = json.loads(response.content)
#         # result ["path"] = file_path
#         # return result

#         raw = response.content.strip()
#         if raw.startswith("```"):
#             raw = raw.split("```")[1]
#             if raw.startswith("json"):
#                 raw = raw[4:]
#         raw = raw.strip()

#         result = json.loads(raw)
#         result["path"] = file_path
#         return result

#     except Exception as e:
#         print(f"ERROR on {file_path}: {str(e)}")
#         return {
#             "path" : file_path,
#             "purpose" : "could not analyze",
#             "imports" : [],
#             "exports" : [],
#             "dependencies" : [],
#             "error" : str(e)
#         }
    
def run_ingestion(repo_url : str) -> list:
    print(f"Fetching file tree for {repo_url} ...")
    files = get_file_tree(repo_url)

    processable = [f for f in files if should_process_file(f["path"]) and not should_skip(f["path"])]
    print(f"Found {len(processable)} files to analyze")

    results = []
    for i, file in enumerate(processable):
        print(f"Analyzing {i+1}/{len(processable)}: {file['path']}")        
        analysis = analyze_file(repo_url, file["path"])
        results.append(analysis)

    return results