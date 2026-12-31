"""Single-device PyTorch versus Triton evaluation inside the GPU container."""

import contextlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys


def load_source(name, source):
    path = Path("/tmp") / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def make_case(torch, payload):
    if payload["reference"]:
        module = load_source("kernelbench_reference", payload["reference"])
        reference = module.Model(*module.get_init_inputs()).cuda().eval()
        return reference, lambda: tuple(item.cuda() for item in module.get_inputs())

    operator, shape = payload["operator"], payload["shape"]
    if operator == "matmul":
        m, k, n = shape
        dimensions = [(m, k), (k, n)]
        reference = torch.matmul
    elif operator == "vector_add":
        dimensions = [shape, shape]
        reference = torch.add
    elif operator == "relu":
        dimensions = [shape]
        reference = torch.relu
    else:
        raise ValueError("Unsupported operator")
    return reference, lambda: tuple(torch.randn(dims, device="cuda") for dims in dimensions)


def benchmark(torch, operation, inputs):
    for _ in range(5):
        operation(*inputs)
    timings = []
    for _ in range(5):
        start = torch.cuda.Event(enable_timing=True)
        stop = torch.cuda.Event(enable_timing=True)
        start.record()
        for _ in range(20):
            operation(*inputs)
        stop.record()
        stop.synchronize()
        timings.append(start.elapsed_time(stop) / 20)
    return statistics.median(timings)


def peak_allocation(torch, operation, inputs):
    torch.cuda.synchronize()
    initial = torch.cuda.memory_allocated()
    torch.cuda.reset_peak_memory_stats()
    output = operation(*inputs)
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated() - initial
    del output
    return peak


def compare(torch, launch, reference, make_inputs, payload):
    max_error = 0.0
    for trial in range(1, 6):
        torch.manual_seed(8000 + trial)
        inputs = make_inputs()
        expected = reference(*inputs)
        candidate_inputs = tuple(value.clone() for value in inputs)
        actual = launch(*candidate_inputs)
        if (not isinstance(actual, torch.Tensor) or actual.device != expected.device
                or actual.dtype != expected.dtype or actual.shape != expected.shape):
            return {"trials": trial, "passed": False, "error": "Output shape, dtype, or device mismatch."}
        if not torch.isfinite(actual).all().item():
            return {"trials": trial, "passed": False, "error": "Non-finite output."}
        max_error = max(max_error, (actual - expected).abs().max().item())
        if not all(torch.equal(a, b) for a, b in zip(inputs, candidate_inputs)):
            return {"trials": trial, "passed": False, "error": "Input was modified."}
        if not torch.allclose(actual, expected, atol=0.002, rtol=0.002):
            return {"trials": trial, "passed": False, "max_abs_error": max_error,
                    "error": "Output differs from PyTorch reference."}
        del expected, actual, candidate_inputs
    baseline = benchmark(torch, reference, inputs)
    latency = benchmark(torch, launch, inputs)
    result = {
        "trials": 5, "passed": True, "max_abs_error": max_error,
        "baseline_ms": baseline, "latency_ms": latency, "speedup": baseline / latency,
    }
    if payload.get("include_sample"):
        result["peak_allocated_bytes"] = peak_allocation(torch, launch, inputs)
        result["baseline_peak_allocated_bytes"] = peak_allocation(torch, reference, inputs)
        if payload["operator"] == "matmul":
            m, k, n = payload["shape"]
            operations, unit = 2 * m * k * n, "GFLOP/s"
        else:
            operations, unit = inputs[0].numel(), "Gelem/s"
        result["throughput"] = operations / (latency * 1_000_000)
        result["throughput_unit"] = unit
        result["expected_sample"] = reference(*inputs).flatten()[:8].tolist()
        result["actual_sample"] = launch(*(value.clone() for value in inputs)).flatten()[:8].tolist()
    return result


def main():
    import torch
    import triton

    payload = json.load(sys.stdin)
    major, minor = torch.cuda.get_device_capability()
    environment = {
        "device_name": torch.cuda.get_device_name(),
        "compute_capability": f"{major}.{minor}",
        "torch_version": str(torch.__version__),
        "triton_version": str(triton.__version__),
        "cuda_version": torch.version.cuda,
    }
    with contextlib.redirect_stdout(sys.stderr), torch.inference_mode():
        torch.set_float32_matmul_precision("highest")
        try:
            reference, make_inputs = make_case(torch, payload)
            launch = load_source("candidate", payload["code"]).launch
            result = compare(torch, launch, reference, make_inputs, payload)
        except Exception as exc:
            result = {"passed": False, "error": f"GPU evaluation failed ({type(exc).__name__})."}
    print("KERNEL_AGENT_RESULT=" + json.dumps({**result, "environment": environment}, allow_nan=False),
          flush=True)


if __name__ == "__main__":
    main()
