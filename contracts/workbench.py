"""Contracts for prompt-driven GPU experiments."""

import re

from pydantic import Field

from .common import ContractModel


OPERATIONS = {
    "vector_add": "Return the elementwise sum of the two input vectors.",
    "relu": "Return the elementwise maximum of the input and zero.",
    "matmul": "Return the matrix product of A of shape (M,K) and B of shape (K,N).",
}
KERNELBENCH_CASE = "1_Square_matrix_multiplication_.py"


class PromptRequest(ContractModel):
    prompt: str = Field(min_length=1, max_length=1500)


def parse_prompt(prompt):
    """Accept a bounded set of Chinese and English operator requests."""
    query = prompt.lower()
    if re.search(r"(?<![a-z0-9_])(?:fp8|fp16|float16|bf16|bfloat16|float64|int\d+)(?![a-z0-9_])", query):
        raise ValueError("当前仅支持 float32。")
    if re.search(r"(?<![a-z0-9])-\s*\d", query):
        raise ValueError("算子尺寸必须是正整数。")
    if "kernelbench" in query:
        if not re.fullmatch(r"\s*kernelbench\s+l(?:evel\s*)?1\s*#?\s*1\s*", query):
            raise ValueError("目前接入的上游题目是 KernelBench L1 #1。")
        return "matmul", [4096, 4096, 4096], KERNELBENCH_CASE
    ops = [op for op, pattern in {
        "matmul": r"matmul|matrix multiplication|矩阵[相乘积]|矩阵乘",
        "relu": r"(?<![a-z0-9_])relu(?![a-z0-9_])",
        "vector_add": r"vector[_ ]?add|向量.{0,25}(?:相加|加法|求和)|(?:相加|加法).{0,25}向量",
    }.items() if re.search(pattern, query)]
    if len(ops) != 1:
        raise ValueError("请指定一种算子：向量加法、ReLU 或矩阵乘法。")
    op = ops[0]
    if op == "matmul":
        dims = re.search(r"(?<!\d)(\d+)\s*[x×*,，]\s*(\d+)(?:\s*[x×*,，]\s*(\d+))?(?!\d)", query)
        if dims:
            first, second, third = dims.groups()
            next_dims = re.search(r"(\d+)\s*[x×*]\s*(\d+)", query[dims.end():])
            if third:
                shape = [int(first), int(second), int(third)]
            elif next_dims:
                rows, cols = map(int, next_dims.groups())
                if rows != int(second):
                    raise ValueError("矩阵 A 的列数必须等于 B 的行数。")
                shape = [int(first), int(second), cols]
            elif first == second:
                shape = [int(first)] * 3
            else:
                raise ValueError("请按 M×K×N 指定三个维度，或给出两组输入矩阵形状。")
        elif re.search(r"\d", re.sub(r"float32|fp32", "", query)):
            raise ValueError("请按 M×K×N 指定矩阵乘法维度。")
        else:
            shape = [128, 128, 128]
        if not all(1 <= value <= 512 for value in shape):
            raise ValueError("普通矩阵乘法的 M、K、N 必须在 1 到 512 之间。")
    else:
        clean = re.sub(r"float32|fp32", "", query)
        if re.search(r"-\s*\d|\d\s*[x×*,，.]\s*\d", clean):
            raise ValueError("向量长度必须是单个正整数。")
        sizes = re.findall(r"\d+", clean)
        if len(sizes) > 1:
            raise ValueError("请只指定一个向量长度。")
        shape = [int(sizes[0])] if sizes else [1031]
        if not 1 <= shape[0] <= 65536:
            raise ValueError("向量长度必须在 1 到 65536 之间。")
    return op, shape, None
