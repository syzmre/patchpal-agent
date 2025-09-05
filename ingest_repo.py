import os
from pathlib import Path
import shutil
import tempfile
from git import Repo
import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from typing import List, Optional
from dotenv import load_dotenv
import tree_sitter_python as tspython
from tree_sitter import Language, Parser
from python_chunk_extractor import extract_python_chunks

load_dotenv()
PY_LANGUAGE = Language(tspython.language())
parser = Parser(PY_LANGUAGE)

# --- EMBEDDINGS ---
EMBED_MODEL = "text-embedding-3-small"
embedding_function = OpenAIEmbeddingFunction(api_key=os.getenv("OPENAI_API_KEY"), model_name=EMBED_MODEL)

# --- SETUP CHROMADB ---
chroma_client = chromadb.PersistentClient(path="./chromadb", settings=Settings(anonymized_telemetry=False))
try:
    chroma_client.delete_collection("code_chunks")
except:
    pass
collection = chroma_client.get_or_create_collection("code_chunks", embedding_function=embedding_function)

# --- INGEST REPO ---
def ingest_repo(repo_url):
    tmpdir = './repo'
    repo_name = repo_url.rstrip("/").split("/")[-1].removesuffix(".git")
    target_dir = os.path.join(tmpdir, repo_name)

    try:
        Repo.clone_from(repo_url, target_dir)
    except ValueError:
        print("Fail to clone.")
    else:
        print("Cloning successful.")

    all_chunks = []
    chunk_map = {}
    
    for root, _, files in os.walk(tmpdir):
        for file in files:
            ext = os.path.splitext(file)[1]

            if ext == ".py":
              path = os.path.join(root, file)
              with open(path, "rb") as f:
                  source_code = f.read()

              try:
                  tree = parser.parse(source_code)
                  root_node = tree.root_node
                  rel_path = repo_name + path.split(repo_name)[-1] 

                  chunks = extract_python_chunks(root_node, source_code, rel_path)

                  for chunk in chunks:
                      all_chunks.append(chunk)
                      if chunk["name"]:
                          chunk_map[chunk["name"]] = chunk
              except Exception as e:
                  print(f"Failed to parse {path}: {e}")

    # Add to ChromaDB
    def sanitize_metadata(chunk: dict) -> dict:
    #   sanitized_path = chunk.get("path", "")
      return {
          "name": chunk["name"],
          "path": chunk["path"],
          "type": chunk["type"],
          "line_start": chunk["line_start"],
          "line_end": chunk["line_end"],
          "params": ", ".join(chunk["params"]) if isinstance(chunk["params"], list) else chunk["params"],
          "calls": ", ".join(chunk["calls"]) if isinstance(chunk["calls"], list) else chunk["calls"],
          "decorators": ", ".join(chunk["decorators"]) if isinstance(chunk["decorators"], list) else chunk["decorators"],
          "docstring": chunk["docstring"],
          "start_byte": chunk["start_byte"],
          "end_byte": chunk["end_byte"],
          "return_type": chunk["return_type"]
      }
    
    for chunk in all_chunks:
        metadatas = sanitize_metadata(chunk)
        print(f"metadatas: {metadatas["path"]}")
        print(f"metadatas: {metadatas}")
        print(f"-" *20)

        collection.add(
            documents=[chunk["code"]],
            ids=[chunk["name"]],
            metadatas=[metadatas]
        )

    # shutil.rmtree(tmpdir)
    print("✅ Ingestion complete!")

# --- TOOL: RETRIEVE CODE CHUNKS ---
def retrieve_code_chunks(
    query: str,
    calls: Optional[List[str]] = None,
    params: Optional[List[str]] = None,
    types: Optional[List[str]] = None,
    decorators: Optional[List[str]] = None,
    depended_by: Optional[List[str]] = None
):
    """Retrieve relevant code chunks with optional metadata filters."""
    results = collection.query(query_texts=[query], n_results=10, include=["documents", "metadatas"])
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    filtered = []
    for doc, meta in zip(documents, metadatas):
        if calls and not any(c in meta.get("calls", []) for c in calls):
            continue
        if params and not any(p in meta.get("params", []) for p in params):
            continue
        if types and not any(t in meta.get("types", []) for t in types):
            continue
        if decorators and not any(d in meta.get("decorators", []) for d in decorators):
            continue
        if depended_by and not any(d in meta.get("depended_by", []) for d in depended_by):
            continue
        filtered.append({"file": meta["file"], "name": meta["name"], "code": doc, "metadata": meta})
    return filtered

# --- CLI ENTRYPOINT ---
if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python ingest_repo.py <github_repo_url>")
    else:
        ingest_repo(sys.argv[1])

