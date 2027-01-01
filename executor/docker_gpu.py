"""Opt-in Docker GPU executor. Requires an administrator-approved GPU and image."""

import json
import logging
import math
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from contracts import ErrorInfo, ExecutionResult
from contracts.results import GPUEnvironment

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GPUConfig:
    image: str
    device: str
    timeout_seconds: int = 120
    ssh_host: str = ""
    ssh_config: str = ""

    @classmethod
    def from_env(cls):
        image = os.getenv("KERNEL_AGENT_GPU_IMAGE", "").strip()
        device = os.getenv("KERNEL_AGENT_GPU_DEVICE", "").strip()
        timeout = int(os.getenv("KERNEL_AGENT_GPU_TIMEOUT", "120"))
        if not image or image.startswith("-") or not re.fullmatch(r"\d+|GPU-[A-Za-z0-9-]+", device):
            raise ValueError("Set an approved GPU image and one GPU index or UUID")
        if not 10 <= timeout <= 600:
            raise ValueError("GPU timeout must be between 10 and 600 seconds")
        host = os.getenv("KERNEL_AGENT_GPU_SSH_HOST", "").strip()
        config = os.getenv("KERNEL_AGENT_GPU_SSH_CONFIG", "").strip()
        if host and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", host):
            raise ValueError("Use an SSH host alias")
        if config and not host:
            raise ValueError("SSH config requires a host alias")
        return cls(image, device, timeout, host, config)


def _failure(message):
    return ExecutionResult(success=False, error=ErrorInfo(code="GPU_EXECUTION_ERROR", message=message))


class DockerGPUExecutor:
    def __init__(self, config: GPUConfig):
        self.config = config

    def _command(self, docker_args, input_size=0):
        if not self.config.ssh_host:
            return docker_args
        ssh = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes"]
        if self.config.ssh_config:
            ssh.extend(["-F", self.config.ssh_config])
        remote = shlex.join(docker_args)
        if input_size:
            # Close Docker stdin after the JSON payload even if SSH keeps its channel open.
            remote = f"head -c {input_size} | {remote}"
        return [*ssh, self.config.ssh_host, remote]

    def __call__(self, task, generation_result, test_case):
        if (not generation_result.success or generation_result.language != "triton"
                or task.operator != "vector_add" or task.dtype != "float32"
                or len(task.shape) != 1 or not 1 <= task.shape[0] <= 65536):
            return _failure("Unsupported task or generation result.")
        inputs = test_case.inputs
        if (set(inputs) != {"a", "b"} or any(
            not isinstance(inputs[k], list) or len(inputs[k]) != task.shape[0]
            for k in ("a", "b")
        )):
            return _failure("Invalid GPU inputs.")
        try:
            data = self._run_worker("gpu_worker.py", {"code": generation_result.code, **inputs})
            output, latency = data["output"], data["latency_ms"]
            if (not isinstance(output, list) or len(output) != task.shape[0]
                    or any(type(x) not in (float, int) or not math.isfinite(x) for x in output)
                    or type(latency) not in (float, int) or not math.isfinite(latency) or latency < 0):
                return _failure("Invalid GPU worker result.")
            return ExecutionResult(success=True, output=output, gpu_latency_ms=latency,
                                   gpu_environment=self.environment(data))
        except RuntimeError as exc:
            return _failure(str(exc))
        except (OSError, ValueError, KeyError, TypeError):
            return _failure("GPU execution or response failed.")

    def environment(self, data):
        return GPUEnvironment.model_validate({
            **data["environment"],
            "image": self.config.image,
            "device_selector": self.config.device,
        })

    def evaluate_candidate(self, task, source, reference=None):
        return self._run_worker("benchmark_worker.py", {
            "code": source, "operator": task.operator, "shape": task.shape, "reference": reference,
            "include_sample": True, "dtype": task.dtype,
        })

    def _run_worker(self, filename, payload):
        name = "kernel-agent-" + uuid4().hex
        worker = Path(__file__).with_name(filename).read_text(encoding="utf-8")
        command = [
            "docker", "run", "--pull", "never", "--name", name, "-i",
            "--network", "none", "--read-only", "--tmpfs", "/tmp:rw,exec,size=2g",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "512", "--gpus", "device=" + self.config.device,
            "-e", "HOME=/tmp", "-e", "TRITON_CACHE_DIR=/tmp/triton",
            "-e", "CUDA_CACHE_PATH=/tmp/cuda", "-e", "XDG_CACHE_HOME=/tmp/cache",
            self.config.image, "python", "-I", "-c", worker,
        ]
        payload = json.dumps(payload, allow_nan=False)
        command = self._command(command, len(payload.encode("utf-8")))
        try:
            proc = subprocess.run(command, input=payload, text=True, encoding="utf-8",
                                  capture_output=True, timeout=self.config.timeout_seconds)
            if proc.returncode:
                raise RuntimeError("GPU container failed. Check Docker, image and GPU availability.")
            lines = [line.removeprefix("KERNEL_AGENT_RESULT=") for line in proc.stdout.splitlines()
                     if line.startswith("KERNEL_AGENT_RESULT=")]
            if len(lines) != 1:
                raise RuntimeError("Invalid GPU worker response.")
            return json.loads(lines[0])
        except subprocess.TimeoutExpired:
            raise RuntimeError("GPU execution timed out; check the named container on the host.") from None
        finally:
            # Let Docker return the worker's exit status before waiting for removal.
            try:
                cleanup = subprocess.run(self._command(["docker", "rm", "-f", name]),
                                         capture_output=True, timeout=15)
                if cleanup.returncode and b"No such container" not in cleanup.stderr:
                    logger.warning("Docker could not remove GPU container %s", name)
            except (OSError, subprocess.TimeoutExpired):
                logger.warning("Docker cleanup did not finish for GPU container %s", name)
