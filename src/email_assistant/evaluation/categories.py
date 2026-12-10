import re

CATEGORIES: tuple[str, ...] = ("IMPORTANT", "WORK", "PERSONAL", "PROMOTION", "SPAM")
INVALID_CATEGORY = "INVALID"
PREDICTED_LABELS: tuple[str, ...] = (*CATEGORIES, INVALID_CATEGORY)

_MARKUP_CHARACTERS = str.maketrans("", "", "*_`\"'\u201c\u201d\u2018\u2019")
_LABEL_PREFIX = re.compile(r"^CATEGORY\s*:\s*")


def parse_category(raw_output: str) -> str:
    """Map raw LLM output to one of CATEGORIES, or INVALID_CATEGORY unless it is one clean label.

    Ignores case, whitespace, quotes, markdown emphasis, a trailing period and a "Category:" prefix.
    """
    cleaned_output = raw_output.translate(_MARKUP_CHARACTERS).strip().upper()
    cleaned_output = _LABEL_PREFIX.sub("", cleaned_output).rstrip(".").strip()
    return cleaned_output if cleaned_output in CATEGORIES else INVALID_CATEGORY
