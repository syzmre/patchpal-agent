from tree_sitter import Node
from typing import List, Dict, Optional

def extract_python_chunks(root_node: Node, source_code: bytes, rel_path: str) -> List[Dict]:
    """
    Recursively walk Tree-sitter syntax tree and extract Python chunks.
    Supports function, class, and module-level declarations.
    """
    chunks = []

    module_chunk = extract_module_level_chunk(root_node, source_code)
    if module_chunk:
        module_chunk["path"] = rel_path
        chunks.append(module_chunk)

    def walk(node: Node):
        if node.type in ("function_definition", "class_definition"):
            
            chunk = {
                "type": node.type,
                "path": rel_path,
                "name": extract_name(node, source_code),
                "params": extract_params(node, source_code),
                "decorators": extract_decorators(node, source_code),
                "return_type": extract_return_type(node, source_code),
                "calls": extract_calls(node, source_code),
                "docstring": extract_docstring(node, source_code),
                "start_byte": node.start_byte,
                "end_byte": node.end_byte,
                "line_start": node.start_point[0] + 1,
                "line_end": node.end_point[0] + 1,
                "code": source_code[node.start_byte:node.end_byte].decode("utf8"),
            }
            chunks.append(chunk)

        for child in node.children:
            walk(child)

    walk(root_node)
    return chunks

def extract_module_level_chunk(root_node: Node, source_code: bytes) -> Optional[Dict]:
    """
    Extracts module-level top statements: imports, assignments, expressions.
    """
    top_level_statements = []
    for child in root_node.children:
        if child.type in (
            "import_statement",
            "import_from_statement",
            "assignment",
            "expression_statement",
        ):
            top_level_statements.append(child)

    if not top_level_statements:
        return None

    start_byte = top_level_statements[0].start_byte
    end_byte = top_level_statements[-1].end_byte

    return {
        "type": "module",
        "name": "__module__",
        "code": source_code[start_byte:end_byte].decode("utf8"),
        "start_byte": start_byte,
        "end_byte": end_byte,
        "line_start": top_level_statements[0].start_point[0] + 1,
        "line_end": top_level_statements[-1].end_point[0] + 1,
        "calls": [],
        "params": [],
        "decorators": [],
        "return_type": "",
        "docstring": "",
    }


def extract_name(node: Node, source_code: bytes) -> str:
    for child in node.children:
        if child.type == "identifier":
            return source_code[child.start_byte:child.end_byte].decode("utf8")
    return ""


def extract_params(node: Node, source_code: bytes) -> List[str]:
    params = []
    if node.type != "function_definition":
        return params

    for child in node.children:
        if child.type == "parameters":
            for sub in child.children:
                if sub.type == "identifier":
                    name = source_code[sub.start_byte:sub.end_byte].decode("utf8")
                    params.append(name)
    return params


def extract_decorators(node: Node, source_code: bytes) -> List[str]:
    decorators = []
    for child in node.children:
        if child.type == "decorator":
            for sub in child.children:
                if sub.type == "identifier":
                    decorators.append(source_code[sub.start_byte:sub.end_byte].decode("utf8"))
    return decorators


def extract_return_type(node: Node, source_code: bytes) -> str:
    for child in node.children:
        if child.type == "type":
            return source_code[child.start_byte:child.end_byte].decode("utf8")
    return ""


def extract_calls(node: Node, source_code: bytes) -> List[str]:
    calls = []

    def find_calls(n: Node):
        if n.type == "call":
            for child in n.children:
                if child.type in ("identifier", "attribute"):
                    calls.append(source_code[child.start_byte:child.end_byte].decode("utf8"))
        for child in n.children:
            find_calls(child)

    for child in node.children:
        find_calls(child)

    return calls


def extract_docstring(node: Node, source_code: bytes) -> str:
    for child in node.children:
        if child.type == "block":
            for grandchild in child.children:
                if grandchild.type == "expression_statement":
                    str_node = grandchild.children[0] if grandchild.children else None
                    if str_node and str_node.type == "string":
                        return source_code[str_node.start_byte:str_node.end_byte].decode("utf8")
                break
    return ""
