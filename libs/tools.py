import os
import subprocess
from pathlib import Path
import difflib
from github import Github
from dotenv import load_dotenv
import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
import json

load_dotenv()

def get_issue_body(issue: int, repo: str) -> str:
    github_token = os.getenv("GITHUB_TOKEN")

    if not github_token:
        raise RuntimeError("GITHUB_TOKEN environment variable is not set.")
    
    client = Github(github_token)
    # this new line is just added. now need to do .login
    client.get_user().login 

    try:
        repo_obj = client.get_repo(repo)
        print(f'repo ohj: {repo_obj}')
        resp = repo_obj.get_issue(number=issue)
        title = resp.title or ""
        body = resp.body or ""

        return f"## {title}\n\n{body}"
    except Exception as e:
        raise RuntimeError(f"Failed to fetch GitHub issue: {e}")
    
def vector_search(issue_body: str) -> list:
    load_dotenv()
    # --- EMBEDDINGS ---
    EMBED_MODEL = "text-embedding-3-small"
    embedding_function = OpenAIEmbeddingFunction(api_key=os.getenv("OPENAI_API_KEY"), model_name=EMBED_MODEL)

    # --- SETUP CHROMADB ---
    chroma_client = chromadb.PersistentClient(path="./chromadb", settings=Settings(anonymized_telemetry=False))

    collection = chroma_client.get_or_create_collection("code_chunks", embedding_function=embedding_function)

    results = collection.query(query_texts=[issue_body], n_results=5, include=["documents", "metadatas"])
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    composed_results = []

    for i, metadata in enumerate(metadatas):
        composed_results.append({
            **metadata,
            'documents': documents[i]
        })

    # print(f'composed_results: {composed_results}')
    return results

def apply_patch(changes: list[dict[str, str]], dry_run: bool = False) -> str:
    """
    Apply or preview multiple file changes.
    """
    staged_files, diffs = [], []

    print(f'changes: {changes}')

    for change in changes:
        file_path = Path("./repo" + change["file_path"])
        new_content = change["new_content"]

        print(f'file_path: {file_path}')
        print(f'new_content: {new_content}')

        if not file_path.exists():
            raise FileNotFoundError(f"{file_path} does not exist")

        old_content = file_path.read_text(encoding="utf-8")

        if dry_run:
            # Simulate diff
            diff = difflib.unified_diff(
                old_content.splitlines(),
                new_content.splitlines(),
                fromfile=str(file_path),
                tofile=str(file_path),
                lineterm=""
            )
            diffs.append("\n".join(diff))
        else:
            # Write + stage
            file_path.write_text(new_content, encoding="utf-8")
            subprocess.run(["git", "add", str(file_path)], check=True)
            staged_files.append(str(file_path))

    if not dry_run and staged_files:
        diff_result = subprocess.run(
            ["git", "diff", "--cached"] + staged_files,
            check=True,
            capture_output=True,
            text=True,
        )
        return diff_result.stdout

    return "\n".join(diffs) 