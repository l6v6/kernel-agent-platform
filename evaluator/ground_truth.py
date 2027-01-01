
"""
Ground Truth：算子的可信参考实现。

第一阶段只支持：
- operator: vector_add
- dtype: float32
- shape: 一维向量

Ground Truth 不执行生成代码，而是根据算子定义计算标准答案。
"""

import math
from numbers import Real

from contracts import Task


def compute_expected(task: Task, inputs: dict) -> list[float]:
    """
    根据任务定义和输入数据计算标准输出。

    参数：
        task: 当前任务
        inputs: 算子输入，例如 {"a": [...], "b": [...]}

    返回：
        标准输出向量
    """

    if not isinstance(task, Task):
        raise TypeError("task 必须是 contracts.Task")

    if not isinstance(inputs, dict):
        raise TypeError("inputs 必须是 dict")

    if task.operator != "vector_add":
        raise ValueError(f"暂不支持算子：{task.operator}")

    if task.dtype != "float32":
        raise ValueError(f"暂不支持数据类型：{task.dtype}")

    if len(task.shape) != 1:
        raise ValueError("第一阶段只支持一维 vector_add")

    if set(inputs.keys()) != {"a", "b"}:
        raise ValueError("输入必须且只能包含 a 和 b")

    size = task.shape[0]
    a = inputs["a"]
    b = inputs["b"]

    if not isinstance(a, (list, tuple)):
        raise ValueError("输入 a 必须是向量")

    if not isinstance(b, (list, tuple)):
        raise ValueError("输入 b 必须是向量")

    if len(a) != size or len(b) != size:
        raise ValueError("输入向量长度与任务 shape 不一致")

    result = []

    for x, y in zip(a, b):
        for value in (x, y):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise ValueError("向量元素必须是有限数值")

            if not math.isfinite(value):
                raise ValueError("向量元素不能是 NaN 或 Inf")

        value = float(x) + float(y)

        if not math.isfinite(value):
            raise ValueError("计算结果不是有限数值")

        result.append(value)

    return result
