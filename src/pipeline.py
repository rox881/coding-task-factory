import json
import os
import shutil
import tempfile
from typing import List, Optional, Dict, Any
from git import Repo

from src.llm_router import LLMRouter
from src.session_cache import SessionCache
from src.scanner import RepoScanner
from src.sandbox import DockerSandbox
from src.agents.architect_agent import ArchitectAgent
from src.agents.developer_agent import DeveloperAgent
from src.agents.qa_agent import QAAgent


class TaskFactoryPipeline:
    """End-to-End Coding Task Factory Pipeline (Scan -> Design -> Code/QA -> Docker Verify)"""

    def __init__(self, output_file: str = "outputs/verified_tasks.jsonl"):
        self.output_file = output_file
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        self.router = LLMRouter()
        self.sandbox = DockerSandbox()

    def run(
        self,
        repo_source: str,
        num_tasks: int = 3,
        custom_prompt: Optional[str] = None,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        repo_source: स्थानिक फोल्डरचा मार्ग किंवा GitHub URL (https://github.com/...)
        """
        cache = SessionCache()
        temp_clone_dir = None
        verified_results: List[Dict[str, Any]] = []
        logs: List[str] = []

        try:
            # 1. जर GitHub URL असेल तर तात्पुरत्या फोल्डरमध्ये Clone करा
            if repo_source.startswith("http://") or repo_source.startswith("https://"):
                temp_clone_dir = tempfile.mkdtemp(prefix="tf_clone_")
                logs.append(f"Cloning repository: {repo_source}")
                Repo.clone_from(repo_source, temp_clone_dir, depth=1)
                repo_path = temp_clone_dir
            else:
                repo_path = os.path.abspath(repo_source)
                if not os.path.exists(repo_path):
                    raise FileNotFoundError(f"Repository path not found: {repo_path}")

            # 2. एकदाच Repo Scan करा आणि SessionCache मध्ये साठवा
            scanner = RepoScanner(cache)
            scanner.scan(repo_path)
            logs.append("Repository scanned and cached successfully.")

            architect = ArchitectAgent(self.router, cache)
            developer = DeveloperAgent(self.router, cache)
            qa = QAAgent(self.router, cache)

            # 3. ठरवलेल्या संख्येनुसार वेगवेगळे Tasks तयार करा
            for i in range(1, num_tasks + 1):
                logs.append(f"--- Generating Task {i}/{num_tasks} ---")
                task_spec = architect.create_task(task_index=i, custom_prompt=custom_prompt)
                logs.append(f"Architect proposed: [{task_spec.category}] {task_spec.title}")

                prev_error = None
                is_verified = False

                # 4. Self-Healing Loop (कमाल 3 प्रयत्न)
                for attempt in range(1, max_retries + 1):
                    logs.append(f"Attempt {attempt}/{max_retries}: Generating solution & tests...")
                    solution = developer.implement_solution(task_spec, previous_error_log=prev_error)
                    test_suite = qa.write_tests(task_spec, previous_error_log=prev_error)

                    logs.append(f"Attempt {attempt}/{max_retries}: Running 3-way Docker validation...")
                    val_result = self.sandbox.validate(repo_path, solution, test_suite)

                    if val_result.is_valid:
                        is_verified = True
                        cache.record_task(task_spec.title, task_spec.category)
                        bundle = {
                            "task": task_spec.model_dump(),
                            "solution": solution.model_dump(),
                            "tests": test_suite.model_dump(),
                            "validation": val_result.model_dump(),
                            "attempts_needed": attempt,
                        }
                        self._save_task(bundle)
                        verified_results.append(bundle)
                        logs.append(f"✅ Task {task_spec.task_id} VERIFIED in {attempt} attempt(s)!")
                        break
                    else:
                        prev_error = f"{val_result.error_type}: {val_result.error_log}"
                        cache.record_error_lesson(prev_error)
                        logs.append(f"❌ Attempt {attempt} failed ({val_result.error_type}). Retrying...")

                if not is_verified:
                    logs.append(f"⚠️ Task {task_spec.task_id} discarded after {max_retries} failed attempts.")

            return {
                "status": "completed",
                "total_requested": num_tasks,
                "total_verified": len(verified_results),
                "verified_tasks": verified_results,
                "logs": logs,
            }

        finally:
            cache.clear()
            if temp_clone_dir and os.path.exists(temp_clone_dir):
                shutil.rmtree(temp_clone_dir, ignore_errors=True)

    def _save_task(self, bundle: Dict[str, Any]) -> None:
        with open(self.output_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(bundle, ensure_ascii=False) + "\n")