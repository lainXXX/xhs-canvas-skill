"""Block-to-Fragment splitting with semantic strategies.

Each Block type defines how it splits into Fragments — the atomic
pagination unit.  Paragraphs split at semantic boundaries (enumeration
items → sentences → commas), Lists split by item, and other types
remain atomic.
"""
import re
from card_ast.types import BlockType, Block, TextRun, Fragment

# Sentence delimiter patterns (matching layout.py)
_SENTENCE_RE = re.compile(r'(?<=[。！？；\?\!])|(?<=\. )|(?<=; )')
_COMMA_RE = re.compile(r'(?<=[，、：])|(?<=, )|(?<=: )')
# Enumeration line patterns
_ENUM_LINE_RE = re.compile(
    r'^\s*[①②③④⑤⑥⑦⑧⑨⑩⑴⑵⑶⑷⑸]\s'       # circled digits
    r'|^\s*\d+[\.、\)]\s'                         # "1. " "1、" "1) "
    r'|^\s*[-*\•]\s'                              # "- " "* " "• "
)

BREAK_PRIORITY = {
    BlockType.PARAGRAPH: 100,
    BlockType.LIST_UL: 80,
    BlockType.LIST_OL: 80,
    BlockType.H1: 0,
    BlockType.H2: 0,
    BlockType.H3: 0,
    BlockType.QUOTE: 0,
    BlockType.CODE: 0,
    BlockType.IMAGE: 0,
    BlockType.DIVIDER: 0,
    BlockType.LIST_ITEM: 0,
}


def split_block(block: Block, block_idx: int) -> list[Fragment]:
    """Split a Block into Fragments for pagination.

    Each Fragment carries the source block index so pagination can track
    which block it came from (for widows/orphans and re-grouping).
    """
    match block.type:
        case BlockType.PARAGRAPH:
            return _split_paragraph(block, block_idx)
        case BlockType.LIST_UL | BlockType.LIST_OL:
            return _split_list(block, block_idx)
        case _:
            return [Fragment(
                children=list(block.children),
                block_type=block.type,
                block_idx=block_idx,
                fragment_count=1,
            )]


def _text_runs_text(runs: list[TextRun]) -> str:
    return ''.join(r.text for r in runs)


def _find_sentence_boundaries(text: str) -> list[int]:
    """Return character positions of sentence boundaries in text."""
    bounds = set()
    for m in _SENTENCE_RE.finditer(text):
        bounds.add(m.end())
    # Also include newline boundaries
    for m in re.finditer(r'(?<=\n)', text):
        bounds.add(m.end())
    return sorted(bounds)


def _find_comma_boundaries(text: str) -> list[int]:
    """Return character positions of comma-level boundaries."""
    bounds = set()
    for m in _COMMA_RE.finditer(text):
        bounds.add(m.end())
    return sorted(bounds)


def _try_enumeration_split(text: str) -> list[str] | None:
    """Detect enumeration patterns and split by lines.

    Matches:
      intro line
      ① item
      ② item
      or:
      1. item
      2. item
      or:
      - item
      - item
    Returns None if not an enumeration.
    """
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if len(lines) < 2:
        return None

    enum_count = sum(1 for l in lines if _ENUM_LINE_RE.match(l))
    if enum_count >= len(lines) // 2 and enum_count >= 1:
        return lines
    return None


def _split_runs_at_boundaries(
    runs: list[TextRun], boundaries: list[int],
) -> list[list[TextRun]]:
    """Split TextRuns at character boundaries, preserving inline formatting.

    Each segment in the result is a list of TextRun objects that together
    cover one fragment's content, with bold/italic/code flags preserved.
    """
    if not boundaries:
        return [list(runs)]

    # Build accumulated positions for each TextRun
    run_positions = []
    pos = 0
    for run in runs:
        end = pos + len(run.text)
        run_positions.append((pos, end, run))
        pos = end

    total = pos
    boundaries = sorted(b for b in boundaries if 0 < b < total)
    if not boundaries:
        return [list(runs)]

    segments = []
    start = 0
    for end in list(boundaries) + [total]:
        if end <= start:
            continue
        seg_runs = []
        for r_start, r_end, run in run_positions:
            if r_start >= end or r_end <= start:
                continue
            o_start = max(start - r_start, 0)
            o_end = min(end - r_start, r_end - r_start)
            if o_start < o_end:
                seg_runs.append(TextRun(
                    text=run.text[o_start:o_end],
                    bold=run.bold,
                    italic=run.italic,
                    code=run.code,
                    highlight=run.highlight,
                    link_url=run.link_url,
                ))
        segments.append(seg_runs)
        start = end

    return segments


def _split_paragraph(block: Block, block_idx: int) -> list[Fragment]:
    """Split a paragraph into semantic Fragments.

    Priority for where to split:
    1. Enumeration items (multi-line lists like ①\n②\n③)
    2. Sentence boundaries (。！？；!?;)
    3. Comma boundaries (，、：,:) for segments > 100 chars
    """
    runs = list(block.children)
    text = _text_runs_text(runs)
    if not text.strip():
        return _as_single_fragment(block, block_idx)

    # Level 1: Enumeration split
    enum_segments = _try_enumeration_split(text)
    if enum_segments is not None:
        # Find boundaries at enum line boundaries
        boundaries = _find_enum_boundaries(text, enum_segments)
        seg_runs_list = _split_runs_at_boundaries(runs, boundaries)
    else:
        # Level 2: Sentence split
        boundaries = _find_sentence_boundaries(text)
        seg_runs_list = _split_runs_at_boundaries(runs, boundaries)

        # Level 3: Refine — split any segment > 70 chars at comma level
        refined = []
        for seg_runs in seg_runs_list:
            seg_text = _text_runs_text(seg_runs)
            if len(seg_text) > 70:
                comma_bounds = _find_comma_boundaries(seg_text)
                if comma_bounds:
                    sub_runs = _split_runs_at_boundaries(seg_runs, comma_bounds)
                    refined.extend(sub_runs)
                    continue
            refined.append(seg_runs)
        seg_runs_list = refined

    return [
        Fragment(
            children=seg_runs,
            block_type=BlockType.PARAGRAPH,
            block_idx=block_idx,
            fragment_idx=i,
            fragment_count=len(seg_runs_list),
        )
        for i, seg_runs in enumerate(seg_runs_list)
    ]


def _find_enum_boundaries(text: str, segments: list[str]) -> list[int]:
    """Find boundary positions for enumeration line splits."""
    boundaries = []
    pos = 0
    for seg in segments[:-1]:
        idx = text.find(seg, pos)
        if idx >= 0:
            boundaries.append(idx + len(seg))
            pos = idx + len(seg)
    return boundaries


def _split_list(block: Block, block_idx: int) -> list[Fragment]:
    """Split a list into per-item Fragments."""
    items = [c for c in block.children if isinstance(c, Block)]
    if not items:
        return [Fragment(
            children=list(block.children),
            block_type=block.type,
            block_idx=block_idx,
            fragment_count=1,
        )]
    return [
        Fragment(
            children=[item],
            block_type=block.type,
            block_idx=block_idx,
            fragment_idx=i,
            fragment_count=len(items),
        )
        for i, item in enumerate(items)
    ]


def _as_single_fragment(block: Block, block_idx: int) -> list[Fragment]:
    return [Fragment(
        children=list(block.children),
        block_type=block.type,
        block_idx=block_idx,
        fragment_count=1,
    )]
