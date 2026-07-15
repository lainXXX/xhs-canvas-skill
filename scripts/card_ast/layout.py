from dataclasses import dataclass, field
from typing import Optional

from card_ast.types import BlockType, Block, CardAST, PageAST
from card_ast.template import Template
from card_ast.splitter import split_block


def compute_block_spacing(prev_type: BlockType, curr_type: BlockType, is_reader: bool = True) -> float:
    """Return margin-top (px) between two consecutive block types.

    Creates visual rhythm: same-type gaps are tight, new-section
    gaps are generous, and heading-to-body differs from body-to-heading.
    Reader themes use roughly half the spacing of non-reader themes.
    """
    # Remap LIST_ITEM to match UL/OL entries (LI is always inside a list)
    def _map(t: BlockType) -> BlockType:
        return BlockType.LIST_UL if t == BlockType.LIST_ITEM else t
    a, b = _map(prev_type), _map(curr_type)
    # Only encode reader values; non-reader scales up by 1.8x.
    reader_map = {
        # ---- H1 transitions (document / major-section break) ----
        (BlockType.H1, BlockType.H2): 36,
        (BlockType.H1, BlockType.H3): 32,
        (BlockType.H1, BlockType.PARAGRAPH): 30,
        (BlockType.H1, BlockType.QUOTE): 28,
        (BlockType.H1, BlockType.LIST_UL): 30,
        (BlockType.H1, BlockType.CODE): 30,
        # ---- H2 → body (section heading → content) ----
        (BlockType.H2, BlockType.PARAGRAPH): 14,
        (BlockType.H2, BlockType.QUOTE): 16,
        (BlockType.H2, BlockType.LIST_UL): 14,
        (BlockType.H2, BlockType.CODE): 16,
        (BlockType.H2, BlockType.H3): 14,
        # ---- body → H2 (new section begins) ----
        (BlockType.PARAGRAPH, BlockType.H2): 28,
        (BlockType.QUOTE, BlockType.H2): 26,
        (BlockType.LIST_UL, BlockType.H2): 26,
        (BlockType.CODE, BlockType.H2): 26,
        (BlockType.H3, BlockType.H2): 22,
        # ---- body → body (within same section) ----
        (BlockType.PARAGRAPH, BlockType.PARAGRAPH): 10,
        (BlockType.PARAGRAPH, BlockType.QUOTE): 14,
        (BlockType.PARAGRAPH, BlockType.LIST_UL): 12,
        (BlockType.PARAGRAPH, BlockType.CODE): 14,
        # ---- quote transitions ----
        (BlockType.QUOTE, BlockType.PARAGRAPH): 12,
        (BlockType.QUOTE, BlockType.QUOTE): 14,
        (BlockType.QUOTE, BlockType.LIST_UL): 12,
        # ---- list transitions ----
        (BlockType.LIST_UL, BlockType.PARAGRAPH): 12,
        (BlockType.LIST_UL, BlockType.QUOTE): 12,
        (BlockType.LIST_UL, BlockType.LIST_UL): 6,
        # ---- code transitions ----
        (BlockType.CODE, BlockType.PARAGRAPH): 14,
        (BlockType.CODE, BlockType.QUOTE): 14,
        # ---- H3 transitions ----
        (BlockType.H3, BlockType.PARAGRAPH): 12,
        (BlockType.H3, BlockType.QUOTE): 12,
        (BlockType.H3, BlockType.LIST_UL): 12,
    }
    val = reader_map.get((a, b))
    if val is not None:
        return val if is_reader else round(val * 1.8, 1)
    # Default fallback
    return 14 if is_reader else 24


def first_block_top_margin(is_reader: bool = True) -> float:
    """Extra top padding for the first block on a page (px)."""
    return 14 if is_reader else 24


BOTTOM_SAFETY = 5  # px reserved at foot of each card to prevent text cut-off


@dataclass
class LayoutConfig:
    content_height: int = 440
    min_font_scale: float = 0.95
    max_font_scale: float = 1.05
    min_line_height: float = 1.5
    max_line_height: float = 1.9
    min_fill_rate: float = 0.75
    target_fill_rate: float = 0.82
    max_fill_rate: float = 0.95
    paragraph_gap_min: int = 16
    paragraph_gap_max: int = 32
    title_max_lines: int = 2

    fill_targets: dict = field(default_factory=lambda: {
        "Cover": (0.30, 0.50),
        "Content": (0.65, 0.80),
        "Quote": (0.20, 0.40),
        "Dense": (0.80, 0.90),
    })


class LayoutEngine:
    """Pagination engine using block measurements."""

    def __init__(self, measurer, config: Optional[LayoutConfig] = None):
        self.measurer = measurer
        self.config = config or LayoutConfig()

    def paginate(self, card_ast: CardAST, template: Template) -> list[PageAST]:
        """Main entry point: paginate a CardAST into PageASTs."""
        content_height = template.content_height
        # Split by manual page breaks (---), then paginate each group independently.
        groups = self._split_by_dividers(card_ast.blocks)

        # Auto-split first group for cover page if it starts with metadata+H1
        # and has enough content to warrant separation.
        if groups and len(groups[0]) >= 5:
            first = groups[0]
            h1_idx = next((i for i, b in enumerate(first) if b.type == BlockType.H1), -1)
            if 0 <= h1_idx <= 1:  # H1 is first or second block (after date metadata)
                h2_idx = next((i for i in range(h1_idx + 1, len(first)) if first[i].type == BlockType.H2), -1)
                if h2_idx > h1_idx + 1:  # At least one content block between H1 and first H2
                    # Split: cover = everything before first H2, content = H2 onwards
                    groups[0] = first[:h2_idx]
                    groups.insert(1, first[h2_idx:])

        all_pages: list[PageAST] = []
        page_num = 1

        for group in groups:
            pages = self._paginate_group(group, template, content_height)
            for p in pages:
                p.page_number = page_num
                page_num += 1
            all_pages.extend(pages)

        total = len(all_pages)
        for p in all_pages:
            p.total_pages = total

        return all_pages

    def _split_by_dividers(self, blocks: list[Block]) -> list[list[Block]]:
        """Split blocks by DIVIDER blocks (manual page breaks)."""
        groups = []
        current = []
        for block in blocks:
            if block.type == BlockType.DIVIDER:
                if current:
                    groups.append(current)
                    current = []
            else:
                current.append(block)
        if current:
            groups.append(current)
        return groups

    def _paginate_group(self, blocks: list[Block], template: Template,
                        content_height: int) -> list[PageAST]:
        """Paginate blocks using Fragment-based flow layout.

        Pre-splits splittable blocks (Paragraph, List) into Fragments at
        semantic boundaries, then uses binary search with group measurement
        for accurate page breaks.  Fragments from the same Block on the same
        page are grouped back into Blocks for rendering.
        """
        usable = content_height - BOTTOM_SAFETY - template.bottom_reserved

        # Pre-split blocks into fragments
        fragments: list[Fragment] = []
        for idx, block in enumerate(blocks):
            fragments.extend(split_block(block, idx))

        n = len(fragments)
        pages: list[PageAST] = []
        i = 0

        while i < n:
            # Binary search: find largest j where fragments[i:j] fits
            lo, hi = i + 1, n
            while lo < hi:
                mid = (lo + hi + 1) // 2
                h = self._measure_fragment_group(fragments[i:mid], template)
                if h <= usable:
                    lo = mid
                else:
                    hi = mid - 1

            page_frags = fragments[i:lo]
            # If even one fragment doesn't fit alone, force it
            if not page_frags:
                page_frags = [fragments[i]]
                lo = i + 1

            # Reverse widows: if next page starts with a tail of a split block,
            # try to include it in current page
            if lo < n:
                next_frag = fragments[lo]
                if next_frag.fragment_count > 2 and next_frag.fragment_idx > 0:
                    orphan_end = lo
                    for j in range(lo, n):
                        if fragments[j].block_idx == next_frag.block_idx:
                            orphan_end = j + 1
                        else:
                            break
                    orphan_count = orphan_end - lo
                    # If less than half the block fragments are orphaned
                    if orphan_count < next_frag.fragment_count * 0.45:
                        extended = fragments[i:orphan_end]
                        h = self._measure_fragment_group(extended, template)
                        if h <= usable:
                            lo = orphan_end
                            page_frags = extended

            # Apply widows/orphans
            page_frags = self._apply_widows(page_frags, fragments, lo, template, usable)

            # Convert fragments to blocks for rendering
            page_blocks = self._fragments_to_blocks(page_frags)
            pages.append(self._make_page(page_blocks, template))
            i += len(page_frags)

        # P2: Balance sparse pages — work backwards from the end
        for pi in range(len(pages) - 1, 0, -1):
            cur = pages[pi]
            if cur.fill_ratio >= self.config.min_fill_rate:
                continue
            prev = pages[pi - 1]
            prev_blocks = prev.blocks
            best_cut = 0
            best_cur_fill = cur.fill_ratio
            for cut in range(len(prev_blocks) - 1, 0, -1):
                new_prev_blocks = prev_blocks[:cut]
                new_cur_blocks = prev_blocks[cut:] + cur.blocks
                prev_h = self.measurer.measure_group(new_prev_blocks, template)
                cur_h = self.measurer.measure_group(new_cur_blocks, template)
                if prev_h <= usable and cur_h <= usable:
                    new_fill = min(cur_h / template.content_height, 1.0)
                    if new_fill > best_cur_fill:
                        best_cut = cut
                        best_cur_fill = new_fill
            if best_cut > 0:
                new_prev_blocks = prev_blocks[:best_cut]
                new_cur_blocks = prev_blocks[best_cut:] + cur.blocks
                pages[pi - 1] = self._make_page(new_prev_blocks, template)
                pages[pi] = self._make_page(new_cur_blocks, template)

        # P3: Fix orphan headings — move heading that ends a page to next page
        pages = self._fix_orphan_headings(pages, template, usable)

        # P4: Merge very sparse last page into previous page
        pages = self._merge_sparse_last_page(pages, template, usable)

        return pages

    def _measure_fragment_group(self, fragments: list['Fragment'],
                                 template: Template) -> float:
        """Measure combined height of fragments by converting to blocks first."""
        blocks = self._fragments_to_blocks(fragments)
        return self.measurer.measure_group(blocks, template)

    @staticmethod
    def _fragments_to_blocks(fragments: list['Fragment']) -> list[Block]:
        """Group consecutive same-source Fragments into Blocks for rendering.

        Fragments from the same Block are merged so the renderer sees
        one continuous block (no visual gap between same-block fragments).
        """
        if not fragments:
            return []

        groups: list[list['Fragment']] = []
        current = [fragments[0]]
        for frag in fragments[1:]:
            if frag.block_idx == current[0].block_idx:
                current.append(frag)
            else:
                groups.append(current)
                current = [frag]
        groups.append(current)

        blocks = []
        for group in groups:
            children = []
            for frag in group:
                children.extend(frag.children)
            blocks.append(Block(
                type=group[0].block_type,
                children=children,
            ))
        return blocks

    def _apply_widows(self, page_frags: list['Fragment'],
                       all_frags: list['Fragment'], next_idx: int,
                       template: Template, usable: float) -> list['Fragment']:
        """Ensure minimum fragment count per source block when it spans pages.

        If a block has >= 3 fragments total and only 1 lands on the current
        page (with the rest on the next page), push that fragment to the next
        page to avoid an orphaned single sentence at page bottom.
        """
        remaining = all_frags[next_idx:] if next_idx < len(all_frags) else []
        if not remaining:
            return page_frags

        # Check the last block in page_frags whose fragments also appear in remaining
        last_split_block = None
        last_frags_on_page = []
        for frag in reversed(page_frags):
            if any(r.block_idx == frag.block_idx for r in remaining):
                last_split_block = frag.block_idx
                break

        if last_split_block is None:
            return page_frags

        # Count fragments of this block on current page
        on_page = [f for f in page_frags if f.block_idx == last_split_block]
        total = on_page[0].fragment_count if on_page else 0

        if len(on_page) >= 2 or total <= 2:
            return page_frags

        # Only 1 fragment on page. Push it to next page.
        cutoff = 0
        for idx, frag in enumerate(page_frags):
            if frag.block_idx == last_split_block:
                cutoff = idx
                break

        if cutoff == 0:
            return page_frags  # can't push, it's the first fragment

        # Re-check that the remaining page_frags[:cutoff] still fit
        trimmed = page_frags[:cutoff]
        if trimmed:
            h = self._measure_fragment_group(trimmed, template)
            if h > usable:
                return page_frags  # would overflow, keep original

        return trimmed

    def _fix_orphan_headings(self, pages: list[PageAST],
                              template: Template, usable: float) -> list[PageAST]:
        """Post-pagination: move orphan headings to next page.

        Scans all pages. If a page ends with H1/H2/H3 and the next page
        has room, the heading is pushed forward so it stays with its body.
        """
        changed = True
        while changed:
            changed = False
            for i in range(len(pages) - 1):
                prev_page = pages[i]
                next_page = pages[i + 1]
                if not prev_page.blocks or not next_page.blocks:
                    continue
                last_block = prev_page.blocks[-1]
                if last_block.type not in (BlockType.H1, BlockType.H2, BlockType.H3):
                    continue
                new_prev = prev_page.blocks[:-1]
                new_next = [last_block] + next_page.blocks
                if not new_prev:
                    continue
                prev_h = self.measurer.measure_group(new_prev, template)
                next_h = self.measurer.measure_group(new_next, template)
                if prev_h <= usable and next_h <= usable:
                    pages[i] = self._make_page(new_prev, template)
                    pages[i + 1] = self._make_page(new_next, template)
                    changed = True
                    break
        return pages

    def _merge_sparse_last_page(self, pages: list[PageAST],
                                 template: Template, usable: float) -> list[PageAST]:
        """Merge very sparse last page into previous page if it fits."""
        if len(pages) <= 1:
            return pages
        last = pages[-1]
        if last.fill_ratio >= 0.4:
            return pages
        prev = pages[-2]
        merged_blocks = prev.blocks + last.blocks
        merged_h = self.measurer.measure_group(merged_blocks, template)
        if merged_h <= usable:
            pages[-2] = self._make_page(merged_blocks, template)
            pages.pop()
            # Rebalance after merge — the merged page may now be sparse too
            return self._merge_sparse_last_page(pages, template, usable)
        return pages

    def _add_sibling_spacing(self, blocks: list[Block], heights: list[float],
                              template: Template) -> list[float]:
        """Account for varied block-to-block spacing (matches inline styles in renderer)."""
        if not blocks:
            return []
        result = list(heights)
        is_reader = template.is_reader_theme
        # First block gets top margin for breathing room
        result[0] = heights[0] + first_block_top_margin(is_reader)
        for i in range(1, len(blocks)):
            result[i] += compute_block_spacing(blocks[i-1].type, blocks[i].type, is_reader)
        return result

    def _make_page(self, blocks: list[Block], template: Template) -> PageAST:
        """Create a PageAST from blocks and detect page type."""
        page_type = self._detect_page_type(blocks)

        # Measure fill ratio
        heights = self.measurer.measure_blocks(blocks, template)
        adjusted = self._add_sibling_spacing(blocks, heights, template)
        total_height = sum(adjusted)
        fill_ratio = min(total_height / template.content_height, 1.0) if template.content_height > 0 else 0

        return PageAST(
            blocks=blocks,
            fill_ratio=fill_ratio,
            page_type=page_type,
            spacing_multiplier=1.0,
            heading_multiplier=1.0,
        )

    def _detect_page_type(self, blocks: list[Block]) -> str:
        """Detect page type based on block composition."""
        if not blocks:
            return "Content"

        types = [b.type for b in blocks]

        # Cover: first meaningful block is H1 and there are few blocks
        if BlockType.H1 in types and len(blocks) <= 4:
            return "Cover"

        # Quote: primarily blockquotes
        if all(t == BlockType.QUOTE for t in types):
            return "Quote"

        # Dense: many blocks or code
        if len(blocks) >= 5 or BlockType.CODE in types:
            return "Dense"

        return "Content"
