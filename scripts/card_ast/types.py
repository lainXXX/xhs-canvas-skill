from enum import Enum, auto
from dataclasses import dataclass, field, asdict
from typing import Optional


class BlockType(Enum):
    H1 = auto()
    H2 = auto()
    H3 = auto()
    PARAGRAPH = auto()
    QUOTE = auto()
    LIST_UL = auto()
    LIST_OL = auto()
    LIST_ITEM = auto()
    CODE = auto()
    IMAGE = auto()
    DIVIDER = auto()


@dataclass
class TextRun:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    highlight: bool = False
    link_url: Optional[str] = None


@dataclass
class Block:
    type: BlockType
    children: list = field(default_factory=list)
    level: int = 1
    language: Optional[str] = None
    list_type: Optional[str] = None
    ordered_start: int = 1
    measured_height: Optional[float] = None
    is_split: bool = False


@dataclass
class CardAST:
    blocks: list[Block] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def validate(self) -> list[str]:
        errors = []
        for i, block in enumerate(self.blocks):
            if block.type == BlockType.H3:
                errors.append(f"Block {i}: H3 headings not supported, use H1 or H2")
        return errors


@dataclass
class PageAST:
    blocks: list[Block] = field(default_factory=list)
    page_number: int = 1
    total_pages: int = 1
    fill_ratio: float = 0.0
    page_type: str = "Content"
    spacing_multiplier: float = 1.0
    heading_multiplier: float = 1.0


@dataclass
class Fragment:
    """A semantic sub-unit of a Block — the atomic pagination unit.

    Same-block Fragments on the same page are grouped back into a Block
    for rendering, so the renderer never sees Fragments directly.
    """
    children: list[TextRun] = field(default_factory=list)
    block_type: BlockType = BlockType.PARAGRAPH
    block_idx: int = 0       # index of source Block
    fragment_idx: int = 0    # position within source Block
    fragment_count: int = 1  # total Fragments in source Block
