from typing import List, Optional, Literal
from pydantic import BaseModel, Field

class RepoSummary(BaseModel):
    """प्रोजेक्टचा एकदाच तयार केलेला संक्षिप्त सारांश (Token बचतीसाठी)"""
    repo_name: str
    language: str = "python"
    test_command: str = "pytest"
    file_tree: List[str]
    key_symbols: dict[str, List[str]] = Field(
        default_factory=dict,
        description="प्रत्येक फाईलमधील महत्त्वाच्या क्लासेस आणि फंक्शन्सची यादी"
    )
    core_files_content: dict[str, str] = Field(
        default_factory=dict,
        description="मुख्य लॉजिक असलेल्या फाईल्सचा कोड"
    )

class TaskSpec(BaseModel):
    """Architect Agent ने तयार केलेला नवीन कोडिंग प्रश्न"""
    task_id: str
    title: str
    category: Literal["feature", "bugfix", "refactor", "edge_case"]
    difficulty: Literal["easy", "medium", "hard"]
    problem_statement: str = Field(
        description="डेव्हलपर किंवा दुसऱ्या AI ला सोडवण्यासाठी स्पष्ट सूचना"
    )
    target_files: List[str] = Field(
        description="या कामासाठी कोणत्या फाईल्समध्ये बदल करावे लागतील"
    )

class CodeSolution(BaseModel):
    """Developer Agent ने लिहिलेले अचूक उत्तर (Reference Solution)"""
    explanation: str
    modified_files: dict[str, str] = Field(
        description="फाईलचा मार्ग (path) आणि त्या फाईलचा संपूर्ण नवीन सुधारित कोड"
    )

class TestSuite(BaseModel):
    """QA Agent ने लिहिलेल्या ऑटोमेटेड टेस्ट्स"""
    test_file_path: str = Field(
        description="नवीन टेस्ट फाईलचे नाव (उदा. tests/test_discount.py)"
    )
    test_code: str = Field(
        description="संपूर्ण pytest कोड ज्यात किमान 3 टेस्ट केसेस असतील"
    )

class ValidationResult(BaseModel):
    """Docker Sandbox मधून आलेला तपासणी अहवाल"""
    is_valid: bool
    baseline_passed: bool = False
    fail_before_patch: bool = False
    pass_after_patch: bool = False
    error_type: Optional[str] = None  # उदा. "SyntaxError", "AssertionError", "ImportError"
    error_log: str = ""