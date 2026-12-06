import json
import os
from typing import List, Optional
from src.schemas import RepoSummary

class SessionCache:
    """एका रनपुरता (Temporary) Context आणि इतिहास साठवणारी सिस्टीम"""

    def __init__(self, cache_dir: str = ".cache"):
        self.cache_dir = cache_dir
        self.cache_file = os.path.join(cache_dir, "session_summary.json")
        self.repo_summary: Optional[RepoSummary] = None
        self.generated_titles: List[str] = []
        self.generated_categories: List[str] = []
        self.error_lessons: List[str] = []
        os.makedirs(self.cache_dir, exist_ok=True)

    def set_repo_summary(self, summary: RepoSummary) -> None:
        """एकदाच स्कॅन केलेला सारांश कॅशेमध्ये सेव्ह करतो"""
        self.repo_summary = summary
        self._persist()

    def get_repo_summary(self) -> Optional[RepoSummary]:
        return self.repo_summary

    def record_task(self, title: str, category: str) -> None:
        """तयार झालेल्या प्रश्नाची नोंद ठेवतो जेणेकरून पुढचा प्रश्न वेगळा असेल"""
        self.generated_titles.append(title)
        self.generated_categories.append(category)
        self._persist()

    def record_error_lesson(self, lesson: str) -> None:
        """टेस्ट फेल झाल्यास त्यातील तांत्रिक चूक लक्षात ठेवतो"""
        if lesson not in self.error_lessons:
            self.error_lessons.append(lesson[-300:])  # फक्त शेवटचे 300 अक्षरे ठेवतो
            self._persist()

    def get_diversity_context(self) -> str:
        """Architect Agent ला देण्यासाठी मागील कामांचा संक्षिप्त अहवाल"""
        if not self.generated_titles:
            return "अद्याप एकही टास्क तयार झालेला नाही. कोणताही नवीन टास्क निवडा."
        titles_str = "\n".join(f"- {t} ({c})" for t, c in zip(self.generated_titles, self.generated_categories))
        return f"खालील टास्क आधीच तयार झाले आहेत, त्यामुळे यापेक्षा वेगळा विषय आणि कॅटेगरी निवडा:\n{titles_str}"

    def _persist(self) -> None:
        """तात्पुरत्या JSON फाईलमध्ये स्थिती सेव्ह करतो"""
        data = {
            "repo_summary": self.repo_summary.model_dump() if self.repo_summary else None,
            "generated_titles": self.generated_titles,
            "generated_categories": self.generated_categories,
            "error_lessons": self.error_lessons,
        }
        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def clear(self) -> None:
        """सेशन संपल्यावर तात्पुरता कॅशे पूर्णपणे पुसून टाकतो"""
        if os.path.exists(self.cache_file):
            os.remove(self.cache_file)