import ast
import os
from src.schemas import RepoSummary
from src.session_cache import SessionCache

IGNORE_DIRS = {".git", "venv", ".venv", "__pycache__", ".pytest_cache", "node_modules", ".cache"}

class RepoScanner:
    """प्रोजेक्टचे कोडबेस एकदाच स्कॅन करून SessionCache मध्ये साठवणारा घटक"""

    def __init__(self, cache: SessionCache):
        self.cache = cache

    def scan(self, repo_path: str) -> RepoSummary:
        # जर आधीच या सेशनमध्ये स्कॅन झाले असेल तर थेट कॅशेमधून परत द्या (टोकन बचत!)
        cached = self.cache.get_repo_summary()
        if cached and cached.repo_name == os.path.basename(os.path.abspath(repo_path)):
            print("⚡ Cached Repo Summary वापरत आहे (पुन्हा स्कॅन करण्याची गरज नाही)...")
            return cached

        print(f"🔍 प्रोजेक्ट स्कॅन करत आहे: {repo_path}")
        file_tree = []
        key_symbols = {}
        core_files_content = {}

        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for file in files:
                rel_path = os.path.relpath(os.path.join(root, file), repo_path).replace("\\", "/")
                file_tree.append(rel_path)

                if file.endswith(".py"):
                    full_path = os.path.join(root, file)
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        code = f.read()

                    symbols = self._extract_python_symbols(code)
                    if symbols:
                        key_symbols[rel_path] = symbols

                    # मुख्य कोड फाईल्स (टेस्ट सोडून) कॉन्टेक्स्टमध्ये साठवा
                    if not file.startswith("test_") and len(code) < 8000:
                        core_files_content[rel_path] = code

        summary = RepoSummary(
            repo_name=os.path.basename(os.path.abspath(repo_path)),
            file_tree=file_tree,
            key_symbols=key_symbols,
            core_files_content=core_files_content,
        )
        self.cache.set_repo_summary(summary)
        return summary

    def _extract_python_symbols(self, code: str) -> list[str]:
        """Python AST वापरून सर्व फंक्शन्स आणि क्लासेसची नावे काढतो"""
        symbols = []
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    args = [a.arg for a in node.args.args]
                    symbols.append(f"def {node.name}({', '.join(args)})")
                elif isinstance(node, ast.ClassDef):
                    symbols.append(f"class {node.name}")
        except SyntaxError:
            pass
        return symbols