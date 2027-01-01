"""Contracts for prompt-driven GPU experiments."""

import re

from pydantic import Field

from .common import ContractModel


OPERATIONS = {
    "vector_add": "Return the elementwise sum of the two input vectors.",
    "vector_mul": "Return the elementwise product of two equally shaped one-dimensional input vectors.",
    "fused_silu_mul": "Compute silu(a) * b for two equally shaped vectors in one Triton kernel. Silu is a / (1 + exp(-a)). For low-precision inputs, round the silu intermediate to the input dtype before multiplying, to match PyTorch Eager.",
    "relu": "Return the elementwise maximum of the input and zero.",
    "matmul": "Return the matrix product of A of shape (M,K) and B of shape (K,N).",
    "row_sum": "Sum each row of a two-dimensional input (R,C) and return a one-dimensional tensor of shape (R,).",
    "softmax": (
        "Compute softmax over the last dimension of a one- or two-dimensional input and preserve its shape. "
        "Subtract the corresponding maximum before exponentiation, masking out-of-bounds reads and writes."
    ),
}
UNARY_OPERATIONS = {"relu", "row_sum", "softmax"}
OPERATOR_PATTERNS = {
    "matmul": r"matmul|matrix multiplication|矩阵[相乘积]|矩阵乘",
    "relu": r"(?<![a-z0-9_])relu(?![a-z0-9_])",
    "vector_add": r"vector[_ ]?add|向量.{0,25}(?:相加|加法|求和)|(?:相加|加法).{0,25}向量",
    "vector_mul": r"vector[_ ]?mul(?:tiplication)?|elementwise multiplication|向量.{0,25}(?:逐元素乘|相乘|乘法)|逐元素乘.{0,16}向量",
    "fused_silu_mul": r"(?:fused[_ -]?)?silu[_ -]?mul|silu.{0,8}乘",
    "row_sum": r"(?<![a-z0-9_])row[_ -]?sum(?![a-z0-9_])|(?:按行|逐行|每行).{0,8}(?:求和|累加)|行求和",
    "softmax": r"(?<![a-z0-9_])softmax(?![a-z0-9_])",
}
KERNELBENCH_CASE = "1_Square_matrix_multiplication_.py"
DTYPE_ALIASES = {
    "float32": "float32", "fp32": "float32",
    "float16": "float16", "fp16": "float16",
    "bfloat16": "bfloat16", "bf16": "bfloat16",
}
DTYPE_PATTERN = re.compile(
    rf"(?<![a-z0-9_])({'|'.join(DTYPE_ALIASES)}|fp\d+|float\d+|u?int\d+|bool|tf32)(?![a-z0-9_])"
)


class PromptRequest(ContractModel):
    prompt: str = Field(min_length=1, max_length=1500)


def parse_prompt(prompt):
    """Accept a bounded set of Chinese and English operator requests."""
    query = prompt.lower()
    types = DTYPE_PATTERN.findall(query)
    if any(name not in DTYPE_ALIASES for name in types):
        raise ValueError("工作台支持 float32、float16 和 bfloat16。")
    dtypes = {DTYPE_ALIASES[name] for name in types}
    if len(dtypes) > 1:
        raise ValueError("每个任务请选择一种输入和输出类型。")
    dtype = next(iter(dtypes), "float32")
    query = DTYPE_PATTERN.sub("", query)
    if "kernelbench" in query:
        if dtype != "float32":
            raise ValueError("KernelBench L1 #1 保持官方 float32 输入。")
        if not re.fullmatch(r"\s*kernelbench\s+l(?:evel\s*)?1\s*#?\s*1\s*", query):
            raise ValueError("目前接入的上游题目是 KernelBench L1 #1。")
        return "matmul", [4096, 4096, 4096], KERNELBENCH_CASE, dtype
    ops = [op for op, pattern in OPERATOR_PATTERNS.items() if re.search(pattern, query)]
    if len(ops) != 1:
        raise ValueError("请指定一种算子：向量加法、向量逐元素乘法、ReLU、矩阵乘法、按行求和、Softmax 或融合 SiLU 乘法。")
    op = ops[0]
    if op == "vector_mul" and re.search(r"dot product|点积|点乘|内积", query):
        raise ValueError("向量逐元素乘法返回向量。当前工作台未支持返回标量的内积。")
    if op in {"row_sum", "softmax"}:
        query, axes = re.subn(r"(?<![a-z0-9_])(?:axis|dim)\s*[:=]\s*-1(?![\d.])", "", query)
        if axes > 1 or re.search(r"(?<![a-z0-9_])(?:axis|dim)\s*[:=]|按列|逐列|沿列|第一维|沿第\s*[02]\s*维", query):
            raise ValueError("当前按行求和和 Softmax 只支持沿最后一维计算，可写 dim=-1。")
    if re.search(r"-\s*\d", query):
        raise ValueError("算子尺寸必须是正整数。")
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
        elif re.search(r"\d", query):
            raise ValueError("请按 M×K×N 指定矩阵乘法维度。")
        else:
            shape = [128, 128, 128]
        if not all(1 <= value <= 512 for value in shape):
            raise ValueError("普通矩阵乘法的 M、K、N 必须在 1 到 512 之间。")
    elif op in {"row_sum", "softmax"}:
        matrix = re.search(r"(?<!\d)(\d+)\s*[x×*,，]\s*(\d+)(?!\d)", query)
        sizes = re.findall(r"\d+", query)
        if matrix and len(sizes) == 2:
            shape = [int(dim) for dim in matrix.groups()]
        elif not sizes:
            shape = [32, 129] if op == "row_sum" else [1031]
        elif op == "softmax" and len(sizes) == 1 and not re.search(r"\d\.\d", query):
            shape = [int(sizes[0])]
        else:
            raise ValueError("按行求和请用 行数×列数，Softmax 可用 行数×列数 或单个长度。")
        if not 1 <= shape[-1] <= 4096 or (len(shape) == 2 and not 1 <= shape[0] <= 512):
            raise ValueError("归约任务的行数须在 1 到 512 之间，末维长度须在 1 到 4096 之间。")
    else:
        if re.search(r"\d\s*[x×*,，.]\s*\d", query):
            raise ValueError("向量长度必须是单个正整数。")
        sizes = re.findall(r"\d+", query)
        if len(sizes) > 1:
            raise ValueError("请只指定一个向量长度。")
        max_length = 16777216 if op == "fused_silu_mul" else 65536
        default_length = 1048576 if op == "fused_silu_mul" else 1031
        shape = [int(sizes[0])] if sizes else [default_length]
        if not 1 <= shape[0] <= max_length:
            raise ValueError(f"当前算子的向量长度必须在 1 到 {max_length} 之间。")
    return op, shape, None, dtype
