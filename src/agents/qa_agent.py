import json
from typing import Optional
from src.agents.base_agent import BaseAgent
from src.schemas import TaskSpec, TestSuite

class QAAgent(BaseAgent):
    """TaskSpec वरून Fail-to-Pass Pytest Suite लिहिणारा एजंट"""

    def __init__(self, router, cache):
        super().__init__(role="qa", router=router, cache=cache)

    def write_tests(
        self, task: TaskSpec, previous_error_log: Optional[str] = None
    ) -> TestSuite:
        summary = self.cache.get_repo_summary()
        target_contents = {
            path: summary.core_files_content.get(path, "")
            for path in task.target_files
        }
        if not any(target_contents.values()):
            target_contents = summary.core_files_content

        retry_context = (
            f"\nPREVIOUS TEST EXECUTION ERROR LOG (FIX TEST IMPORTS OR ASSERTIONS):\n{previous_error_log}\n"
            if previous_error_log
            else ""
        )

        user_prompt = (
            f"REPOSITORY FILE TREE:\n{json.dumps(summary.file_tree, indent=2)}\n\n"
            f"TASK SPECIFICATION:\n{task.model_dump_json(indent=2)}\n\n"
            f"ORIGINAL TARGET FILES (BEFORE PATCH):\n{json.dumps(target_contents, indent=2)}\n"
            f"{retry_context}\n"
            f"Write a comprehensive pytest suite in `tests/test_{task.task_id}.py`."
        )

        return self.router.generate_structured(
            role=self.role,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            response_schema=TestSuite,
        )