"""Model-backed Triton generators for Phase 3."""

import ast
import json
import os
import subprocess
from tempfile import TemporaryDirectory
from dataclasses import dataclass, field
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from contracts import ErrorInfo, GenerationResult, Task
from contracts.workbench import DTYPE_ALIASES, OPERATIONS, UNARY_OPERATIONS


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GenerationRequestError(Exception):
    """An error safe to display in a task result."""


def urlopen(request, timeout):
    # Do not forward the Authorization header to a redirected endpoint.
    return build_opener(_NoRedirect()).open(request, timeout=timeout)


def _has_triton_entry(source: str) -> bool:
    """Check the expected source structure. This is not a security sandbox."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    return any(node.name == "launch" for node in functions) and any(
        isinstance(dec, ast.Attribute) and isinstance(dec.value, ast.Name)
        and dec.value.id == "triton" and dec.attr == "jit"
        for node in functions for dec in node.decorator_list
    )


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    api_key: str = field(repr=False)
    timeout_seconds: int = 60

    @classmethod
    def from_env(cls):
        url = os.getenv("KERNEL_AGENT_LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("KERNEL_AGENT_LLM_MODEL", "").strip()
        key = os.getenv("KERNEL_AGENT_LLM_API_KEY", "").strip()
        parsed = urlparse(url)
        if (parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )) or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("LLM base URL must use HTTPS (or local HTTP)")
        if not model or not key:
            raise ValueError("LLM model and API key are required")
        timeout = int(os.getenv("KERNEL_AGENT_LLM_TIMEOUT", "60"))
        if not 1 <= timeout <= 600:
            raise ValueError("LLM timeout must be between 1 and 600 seconds")
        return cls(url, model, key, timeout)


class LLMGenerator:
    def __init__(self, config: LLMConfig):
        self.config = config

    @staticmethod
    def _failure(message):
        return GenerationResult(success=False, language="triton",
                                error=ErrorInfo(code="GENERATION_ERROR", message=message))

    def __call__(self, task: Task, guidance: str = "") -> GenerationResult:
        if not isinstance(task, Task):
            return self._failure("Invalid generation task.")
        if task.prompt:
            if task.operator not in OPERATIONS or task.dtype not in DTYPE_ALIASES.values():
                return self._failure("Unsupported workbench operation or dtype.")
            signature = "launch(a)" if task.operator in UNARY_OPERATIONS else "launch(a, b)"
            precision = ""
            if task.dtype != "float32" and task.operator in {"matmul", "row_sum", "softmax"}:
                precision = " Use float32 accumulation and intermediate reductions. Store the result in the original input dtype."
            elif task.operator == "matmul":
                precision = " Use IEEE float32 input precision with tl.dot."
            prompt = (
                f"Return only Python source using torch and triton. Define {signature} for CUDA {task.dtype} tensors. "
                f"{OPERATIONS[task.operator]} Use a Triton JIT kernel with bounds masks. "
                "Use torch only for allocating outputs, never for the computation. "
                "Return a fresh tensor in the same dtype as the input, preserve inputs and handle tail dimensions."
                f"{precision} Do not include tests or top-level execution."
            )
        else:
            if (task.operator != "vector_add" or task.dtype != "float32"
                    or len(task.shape) != 1 or not 1 <= task.shape[0] <= 65536):
                return self._failure("Phase 3 supports one-dimensional float32 vector_add only.")
            prompt = (
                "Return only Python source code using torch and triton. Define launch(a, b) "
                "which accepts two 1D CUDA float32 tensors and returns a new CUDA tensor "
                "containing their elementwise sum. Implement the computation with a Triton "
                "JIT kernel, including bounds masking for arbitrary lengths. Do not include "
                "markdown fences, tests, or top-level execution."
            )
        task_prompt = f"Operator: {task.operator}; dtype: {task.dtype}; shape: {task.shape}"
        if guidance:
            task_prompt += "\n" + guidance
        try:
            code = self._generate_source(prompt, task_prompt)
            if not isinstance(code, str) or not code.strip() or len(code) > 100_000:
                return self._failure("Invalid LLM response.")
            code = code.strip()
            if code.startswith("```") and code.endswith("```"):
                _, _, code = code.partition("\n")
                code = code.rsplit("```", 1)[0].strip()
            if not _has_triton_entry(code):
                return self._failure("LLM source must define launch and a @triton.jit kernel.")
            return GenerationResult(success=True, code=code, language="triton")
        except HTTPError as exc:
            return self._failure(f"LLM API returned HTTP {exc.code}.")
        except GenerationRequestError as exc:
            return self._failure(str(exc))
        except (URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError):
            return self._failure("LLM request or response failed.")

    def _generate_source(self, prompt, task_prompt):
        payload = {"model": self.config.model, "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": task_prompt},
        ]}
        request = Request(self.config.base_url + "/chat/completions",
                          data=json.dumps(payload).encode("utf-8"),
                          headers={"Authorization": "Bearer " + self.config.api_key,
                                   "Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=self.config.timeout_seconds) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Large API response")
        return json.loads(raw)["choices"][0]["message"]["content"]


class CodexGenerator(LLMGenerator):
    def __init__(self, timeout_seconds):
        self.timeout_seconds = timeout_seconds

    def _generate_source(self, prompt, task_prompt):
        args = ["codex", "-a", "never", "exec", "--sandbox", "read-only",
                "--ephemeral", "--skip-git-repo-check", "--json", "-"]
        if os.name == "nt":
            # PowerShell resolves the installed codex.ps1 launcher. All arguments
            # are fixed, and the prompt goes through stdin.
            args = ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                    "-Command", " ".join(args) + "; exit $LASTEXITCODE"]
        with TemporaryDirectory(prefix="kernel-agent-codex-") as scratch:
            try:
                result = subprocess.run(
                    args, cwd=scratch, input=f"{prompt}\n{task_prompt}\n".encode(),
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    timeout=self.timeout_seconds,
                )
            except subprocess.TimeoutExpired:
                raise GenerationRequestError("Codex generation timed out.") from None
            except FileNotFoundError:
                raise GenerationRequestError("Codex launcher was not found on PATH.") from None
        if result.returncode:
            raise GenerationRequestError(f"Codex launcher exited with code {result.returncode}.")
        answer = None
        for line in result.stdout.splitlines():
            if not line.startswith(b"{"):
                continue
            event = json.loads(line)
            if event.get("type") == "item.completed":
                item = event["item"]
                if item.get("type") == "agent_message":
                    answer = item.get("text")
        return answer


def create_llm_generator():
    provider = os.getenv("KERNEL_AGENT_LLM_PROVIDER", "openai-compatible").strip()
    if provider == "codex":
        timeout = int(os.getenv("KERNEL_AGENT_LLM_TIMEOUT", "180"))
        if not 1 <= timeout <= 600:
            raise ValueError("LLM timeout must be between 1 and 600 seconds")
        return CodexGenerator(timeout)
    if provider == "openai-compatible":
        return LLMGenerator(LLMConfig.from_env())
    raise ValueError("KERNEL_AGENT_LLM_PROVIDER must be codex or openai-compatible")
