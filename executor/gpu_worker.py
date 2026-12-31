"""Runs inside a disposable GPU container. Never import generated code on the host."""

import contextlib
import importlib.util
import json
import sys
from pathlib import Path


def main():
    import torch
    import triton

    major, minor = torch.cuda.get_device_capability()
    environment = {
        "device_name": torch.cuda.get_device_name(),
        "compute_capability": f"{major}.{minor}",
        "torch_version": str(torch.__version__),
        "triton_version": str(triton.__version__),
        "cuda_version": torch.version.cuda,
    }

    payload = json.load(sys.stdin)
    source = Path("/tmp/generated_kernel.py")
    source.write_text(payload["code"], encoding="utf-8")
    spec = importlib.util.spec_from_file_location("generated_kernel", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    # Triton needs a real source file for JIT inspection.
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
        a = torch.tensor(payload["a"], dtype=torch.float32, device="cuda")
        b = torch.tensor(payload["b"], dtype=torch.float32, device="cuda")
        result = module.launch(a, b)
        torch.cuda.synchronize()
        if not isinstance(result, torch.Tensor) or not result.is_cuda:
            raise ValueError("launch must return a CUDA tensor")
        if result.shape != a.shape or result.dtype != torch.float32:
            raise ValueError("output shape or dtype mismatch")
        output = result.detach().cpu().tolist()
        # Warm up before timing GPU work with CUDA events.
        for _ in range(5):
            module.launch(a, b)
        start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        start.record()
        for _ in range(20):
            module.launch(a, b)
        end.record()
        end.synchronize()
        latency = start.elapsed_time(end) / 20
    print("KERNEL_AGENT_RESULT=" + json.dumps(
        {"output": output, "latency_ms": latency, "environment": environment}, allow_nan=False
    ), flush=True)


if __name__ == "__main__":
    main()
