import yaml
from src.llm_router import LLMRouter
from src.session_cache import SessionCache

class BaseAgent:
    """सर्व एजंट्ससाठी कॉमन बेस क्लास (Prompts, Router आणि SessionCache जोडणारा)"""

    def __init__(self, role: str, router: LLMRouter, cache: SessionCache, prompts_path: str = "config/prompts.yaml"):
        self.role = role
        self.router = router
        self.cache = cache
        with open(prompts_path, "r", encoding="utf-8") as f:
            all_prompts = yaml.safe_load(f)
        self.system_prompt: str = all_prompts[role]["system_prompt"]