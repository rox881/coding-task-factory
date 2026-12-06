import os
import shutil
import tempfile
import docker
from docker.errors import ImageNotFound, ContainerError
from src.schemas import CodeSolution, TestSuite, ValidationResult

IMAGE_NAME = "task-factory-runner:latest"
CRASH_ERRORS = ("SyntaxError", "IndentationError", "ModuleNotFoundError", "NameError")

class DockerSandbox:
    """8 GB RAM वर सुरक्षितपणे 512MB मर्यादेत Fail-to-Pass तपासणी करणारा Docker Sandbox"""

    def __init__(self, image_name: str = IMAGE_NAME):
        self.image_name = image_name
        self.client = docker.from_env()
        self._ensure_image_exists()

    def _ensure_image_exists(self) -> None:
        """जर बेस इमेज तयार नसेल तर Dockerfile वरून एकदाच बिल्ड करतो"""
        try:
            self.client.images.get(self.image_name)
        except ImageNotFound:
            print(f"🐳 Docker इमेज '{self.image_name}' तयार करत आहे (फक्त पहिल्यांदाच वेळ लागेल)...")
            self.client.images.build(path=".", tag=self.image_name, rm=True)

    def validate(
        self,
        repo_path: str,
        solution: CodeSolution,
        test_suite: TestSuite
    ) -> ValidationResult:
        """
        ३-स्तरीय तपासणी:
        1. Original Repo + Existing Tests -> PASS
        2. Original Repo + New QA Tests   -> FAIL (Assertion/TypeError, NOT Syntax/Import crash)
        3. Patched Repo  + All Tests      -> PASS
        """
        with tempfile.TemporaryDirectory(prefix="tf_sandbox_") as temp_dir:
            work_repo = os.path.join(temp_dir, "repo")
            shutil.copytree(
                repo_path,
                work_repo,
                ignore=shutil.ignore_patterns(".git", "venv", ".venv", "__pycache__", ".cache")
            )

            # जर प्रोजेक्टमध्ये requirements.txt असेल तर ते आधीच तपासून घेऊ
            has_reqs = os.path.exists(os.path.join(work_repo, "requirements.txt"))

            # --- CHECK 1: मूळ कोडवर जुन्या टेस्ट्स (असल्यास) PASS झाल्या पाहिजेत ---
            existing_tests_exist = any(
                f.startswith("test_") and f.endswith(".py")
                for _, _, files in os.walk(work_repo)
                for f in files
            )
            if existing_tests_exist:
                code1, log1 = self._run_pytest(work_repo, has_reqs=has_reqs)
                if code1 != 0:
                    return ValidationResult(
                        is_valid=False,
                        baseline_passed=False,
                        error_type="BaselineFailure",
                        error_log=f"Existing repository tests failed before changes:\n{log1[-1000:]}"
                    )

            # --- CHECK 2: मूळ कोडवर नवीन QA टेस्ट्स FAIL झाल्या पाहिजेत ---
            test_full_path = os.path.join(work_repo, test_suite.test_file_path)
            os.makedirs(os.path.dirname(test_full_path), exist_ok=True)
            with open(test_full_path, "w", encoding="utf-8") as f:
                f.write(test_suite.test_code)

            code2, log2 = self._run_pytest(work_repo, target=test_suite.test_file_path, has_reqs=has_reqs)

            # जर जुन्या कोडवरच नवीन टेस्ट PASS झाली, तर टेस्ट किंवा टास्क निरुपयोगी आहे
            if code2 == 0:
                return ValidationResult(
                    is_valid=False,
                    baseline_passed=True,
                    fail_before_patch=False,
                    error_type="TrivialOrAlreadyImplemented",
                    error_log="New QA tests passed on the unmodified repo! Tests must fail before applying the solution."
                )

            # Anti-Cheating Check: टेस्ट SyntaxError किंवा ImportError मुळे क्रॅश झाली का?
            for crash in CRASH_ERRORS:
                if crash in log2:
                    return ValidationResult(
                        is_valid=False,
                        baseline_passed=True,
                        fail_before_patch=False,
                        error_type=crash,
                        error_log=f"QA test crashed due to {crash} on baseline repo:\n{log2[-1000:]}"
                    )

            # --- CHECK 3: Developer Solution लागू केल्यावर सर्व टेस्ट्स PASS झाल्या पाहिजेत ---
            for rel_path, new_content in solution.modified_files.items():
                target_file = os.path.join(work_repo, rel_path)
                os.makedirs(os.path.dirname(target_file), exist_ok=True)
                with open(target_file, "w", encoding="utf-8") as f:
                    f.write(new_content)

            code3, log3 = self._run_pytest(work_repo, has_reqs=has_reqs)
            if code3 != 0:
                return ValidationResult(
                    is_valid=False,
                    baseline_passed=True,
                    fail_before_patch=True,
                    pass_after_patch=False,
                    error_type="SolutionTestFailure",
                    error_log=f"Tests failed after applying Developer solution:\n{log3[-1200:]}"
                )

            return ValidationResult(
                is_valid=True,
                baseline_passed=True,
                fail_before_patch=True,
                pass_after_patch=True,
                error_type=None,
                error_log="All 3 validation gates passed cleanly!"
            )

    def _run_pytest(self, host_repo_path: str, target: str = "", has_reqs: bool = False) -> tuple[int, str]:
        """कंटेनरमध्ये 512MB RAM मर्यादेत pytest चालवून (exit_code, logs) परत करतो"""
        abs_path = os.path.abspath(host_repo_path)
        install_cmd = "pip install -q -r requirements.txt && " if has_reqs else ""
        pytest_cmd = f"PYTHONPATH=. pytest -q {target}".strip()
        full_cmd = f"sh -c '{install_cmd}{pytest_cmd}'"

        container = None
        try:
            container = self.client.containers.run(
                image=self.image_name,
                command=full_cmd,
                volumes={abs_path: {"bind": "/workspace", "mode": "rw"}},
                working_dir="/workspace",
                mem_limit="512m",          # 8GB लॅपटॉप सुरक्षित ठेवण्यासाठी RAM मर्यादा
                network_disabled=not has_reqs,
                detach=True,
            )
            result = container.wait(timeout=30)
            logs = container.logs(stdout=True, stderr=True).decode("utf-8", errors="ignore")
            return result.get("StatusCode", 1), logs
        except Exception as e:
            return 1, f"Docker execution error: {str(e)}"
        finally:
            if container:
                try:
                    container.remove(force=True)  # कंटेनर त्वरित नष्ट करून RAM मोकळी करा
                except Exception:
                    pass