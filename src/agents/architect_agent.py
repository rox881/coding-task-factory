import json
from typing import Optional
from src.agents.base_agent import BaseAgent
from src.schemas import TaskSpec

class ArchitectAgent(BaseAgent):
    """Repository Summary वाचून नवीन आणि वैविध्यपूर्ण कोडिंग टास्क तयार करणारा एजंट"""

    def __init__(self, router, cache):
        super().__init__(role="architect", router=router, cache=cache)

    def create_task(self, task_index: int, custom_prompt: Optional[str] = None) -> TaskSpec:
        summary = self.cache.get_repo_summary()
        if not summary:
            raise ValueError("RepoSummary not found in SessionCache. Run RepoScanner first.")

        diversity_notes = self.cache.get_diversity_context()
        focus_instruction = (
            f"\nCUSTOM USER FOCUS INSTRUCTION:\n{custom_prompt}\n"
            if custom_prompt and custom_prompt.strip()
            else ""
        )

        user_prompt = (
            f"TASK SEQUENCE NUMBER: task_{task_index:02d}\n"
            f"REPOSITORY NAME: {summary.repo_name}\n"
            f"FILE TREE:\n{json.dumps(summary.file_tree, indent=2)}\n\n"
            f"KEY AST SYMBOLS:\n{json.dumps(summary.key_symbols, indent=2)}\n\n"
            f"CORE SOURCE FILES:\n{json.dumps(summary.core_files_content, indent=2)}\n\n"
            f"PREVIOUS TASK HISTORY (DO NOT REPEAT):\n{diversity_notes}\n"
            f"{focus_instruction}\n"
            f"Generate ONE new, distinct TaskSpec JSON object with task_id='task_{task_index:02d}'."
        )

        task_spec = self.router.generate_structured(
            role=self.role,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            response_schema=TaskSpec,
        )
        return task_spec