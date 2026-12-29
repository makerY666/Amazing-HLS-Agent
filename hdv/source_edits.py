"""将一组精确替换原子应用到同一份候选源码，不匹配中间修改结果。"""


def apply_source_edits(source: str, edits: list[dict]) -> str:
    """所有原片段须非空、唯一且不重叠；任一无效时不返回修改结果。"""
    if not isinstance(edits, list) or not edits:
        raise ValueError("solution requires a nonempty edits list")
    spans = []
    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("each edit must be an object with old and new strings")
        old, new = edit.get("old"), edit.get("new")
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise ValueError("edit old must be a nonempty string and new must be a string")
        start = source.find(old)
        if start < 0 or source.find(old, start + 1) >= 0:
            raise ValueError("edit old must match exactly once in the original source")
        spans.append((start, start + len(old), new))
    spans.sort()
    if any(right[0] < left[1] for left, right in zip(spans, spans[1:])):
        raise ValueError("edits must not overlap in the original source")
    for start, end, new in reversed(spans):
        source = source[:start] + new + source[end:]
    return source
