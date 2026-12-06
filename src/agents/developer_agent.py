import json
from typing import Optional
from src.agents.base_agent import BaseAgent
from src.schemas import TaskSpec, CodeSolution

class DeveloperAgent(BaseAgent):
    """दिलेल्या TaskSpec साठी Working Reference Solution लिहिणारा एजंट"""

    def __init__(self, router, cache):
        super().__init__(role="developer", router=router, cache=cache)

    def implement_solution(
        self, task: TaskSpec, previous_error_log: Optional[str] = None
    ) -> CodeSolution:
        summary = self.cache.get_repo_summary()
        target_contents = {
            path: summary.core_files_content.get(path, "")
            for path in task.target_files
        }
        # जर target_files रिकामा असेल किंवा सापडला नसेल तर सर्व core files द्या
        if not any(target_contents.values()):
            target_contents = summary.core_files_content

        retry_context = (
            f"\nPREVIOUS VALIDATION FAILURE LOG (FIX THIS ISSUE):\n{previous_error_log}\n"
            if previous_error_log
            else ""
        )

        user_prompt = (
            f"TASK SPECIFICATION:\n{task.model_dump_json(indent=2)}\n\n"
            f"CURRENT TARGET FILE CONTENTS:\n{json.dumps(target_contents, indent=2)}\n"
            f"{retry_context}\n"
            f"Provide the complete updated file contents in `modified_files` to solve this task."
        )

        return self.router.generate_structured(
            role=self.role,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            response_schema=CodeSolution,
        )