# # test_github.py
# from tools.github_tools import get_file_tree

# repo_url = "https://github.com/pallets/flask"  # public repo for testing

# files = get_file_tree(repo_url)
# for f in files[:10]:  # just print first 10 files
#     print(f["path"])

from agents.ingestion import run_ingestion

results = run_ingestion("https://github.com/pallets/flask")
for r in results:
    print(r["path"], "->", r["purpose"])


from agents.graph import build_graph

graph_result = build_graph("https://github.com/pallets/flask", results)
print(graph_result)


from agents.history import run_history_agent

file_paths = [r["path"] for r in results]
run_history_agent("https://github.com/pallets/flask", file_paths)


from agents.maintenance import run_maintenance

report = run_maintenance("https://github.com/pallets/flask")
print("\n=== MAINTENANCE REPORT ===")
print(f"Dead code found: {len(report['dead_code'])}")
print(f"PRs opened: {len(report['documentation_prs'])}")
for pr in report['documentation_prs']:
    print(f"  → {pr['file']}: {pr['result']}")