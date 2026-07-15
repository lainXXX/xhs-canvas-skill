import hashlib
import re
from card_ast.types import BlockType, Block, TextRun
from card_ast.template import Template


def _block_to_html_snippet(block: Block) -> str:
    """Convert a single Block to HTML snippet for measurement."""

    def get_text(b: Block) -> str:
        parts = []
        for c in b.children:
            if isinstance(c, TextRun):
                parts.append(c.text)
            elif isinstance(c, Block):
                parts.append(get_text(c))
        return ''.join(parts)

    text = get_text(block)

    match block.type:
        case BlockType.H1:
            chunks = [text[i:i+12] for i in range(0, len(text), 12)]
            spans = ''.join(f'<span class="block">{c}</span>' for c in chunks)
            return f'<h1>{spans}</h1>'
        case BlockType.H2:
            return f'<h2>{text}</h2>'
        case BlockType.H3:
            return f'<h3>{text}</h3>'
        case BlockType.PARAGRAPH:
            return f'<p>{text}</p>'
        case BlockType.QUOTE:
            return f'<blockquote><p>{text}</p></blockquote>'
        case BlockType.LIST_UL:
            items = ''.join(
                f'<li>{"".join(r.text for r in item.children)}</li>'
                for item in block.children
            )
            return f'<ul>{items}</ul>'
        case BlockType.LIST_OL:
            items = ''.join(
                f'<li>{"".join(r.text for r in item.children)}</li>'
                for item in block.children
            )
            return f'<ol>{items}</ol>'
        case BlockType.LIST_ITEM:
            return f'<li>{text}</li>'
        case BlockType.CODE:
            escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            return f'<pre><code>{escaped}</code></pre>'
        case _:
            return f'<p>{text}</p>'


def _block_text(block: Block) -> str:
    """Extract plain text from block, handling both TextRun and nested Block children."""
    parts = []
    for child in block.children:
        if isinstance(child, TextRun):
            parts.append(child.text)
        elif isinstance(child, Block):
            parts.append(_block_text(child))
    return ''.join(parts)


def _content_hash(block: Block, template_id: str) -> str:
    """Generate cache key for a block+templae combination."""
    text = _block_text(block)
    raw = f"{template_id}:{block.type.name}:{text}:{block.level}:{block.language}"
    return hashlib.md5(raw.encode()).hexdigest()


class FallbackMeasurer:
    """Height estimator using hardcoded char-count logic (fallback when Playwright unavailable)."""

    def measure_block(self, block: Block, template: Template) -> float:
        return self._estimate(block, template)

    def measure_blocks(self, blocks: list[Block], template: Template) -> list[float]:
        return [self.measure_block(b, template) for b in blocks]

    def measure_group(self, blocks: list[Block], template: Template) -> float:
        from card_ast.layout import compute_block_spacing, first_block_top_margin
        heights = self.measure_blocks(blocks, template)
        total = 0.0
        is_reader = template.is_reader_theme
        for i, block in enumerate(blocks):
            h = heights[i]
            if i == 0:
                total += h + first_block_top_margin(is_reader)
            else:
                total += h + compute_block_spacing(blocks[i-1].type, block.type, is_reader)
        return total

    def _get_text(self, block: Block) -> str:
        """Extract plain text from block, handling both TextRun and nested Block children."""
        parts = []
        for child in block.children:
            if isinstance(child, TextRun):
                parts.append(child.text)
            elif isinstance(child, Block):
                parts.append(self._get_text(child))
        return ''.join(parts)

    def _estimate(self, block: Block, template: Template) -> float:
        text = self._get_text(block)

        if block.type == BlockType.H1:
            chunks = (len(text) + 11) // 12
            return float(chunks * 38 + 51)

        if block.type == BlockType.H2:
            lines = (len(text) + 21) // 22
            return float(lines * 22 + 25)

        if block.type == BlockType.QUOTE:
            chars_per_line = 22
            lines = (len(text) + chars_per_line - 1) // chars_per_line
            return float(lines * 23 + 40)

        if block.type == BlockType.LIST_ITEM:
            chars_per_line = 24
            lines = (len(text) + chars_per_line - 1) // chars_per_line
            return float(lines * 21 + 6)

        if block.type in (BlockType.LIST_UL, BlockType.LIST_OL):
            total = 0.0
            for child in block.children:
                if isinstance(child, Block):
                    total += self._estimate(child, template)
            return total

        if block.type == BlockType.CODE:
            code_lines = text.split('\n')
            return float(len(code_lines) * 19 + 40)

        # Paragraph default
        chars_per_line = 26
        lines = (len(text) + chars_per_line - 1) // chars_per_line
        return float(lines * 22 + 10)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class BlockMeasurer:
    """Measures rendered height of AST blocks using headless Chromium."""

    def __init__(self, css_content: str, window_width: int = 460):
        self.css_content = css_content
        self.window_width = window_width
        self._browser = None
        self._page = None
        self._cache: dict[str, float] = {}
        self._owns_browser = True

    def _ensure_browser(self):
        if self._browser is None:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch()
            self._page = self._browser.new_page()
            self._page.set_viewport_size({"width": self.window_width, "height": 2000})

    def measure_block(self, block: Block, template: Template) -> float:
        cache_key = _content_hash(block, template.id)
        if cache_key in self._cache:
            return self._cache[cache_key]

        html = self._build_measurement_page(block, template)
        self._ensure_browser()
        self._page.set_content(html, wait_until="networkidle")
        # Wait for web fonts to finish loading before measuring, otherwise
        # text renders at fallback size and the height is too short.
        self._page.evaluate("document.fonts.ready")

        height = self._page.evaluate("""
            () => {
                const el = document.querySelector('.measure-item');
                if (!el) return 0;
                const rect = el.getBoundingClientRect();
                return rect.height;
            }
        """)

        self._cache[cache_key] = float(height)
        return float(height)

    def measure_blocks(self, blocks: list[Block], template: Template) -> list[float]:
        """Measure each block individually to avoid CSS sibling-combinator interference."""
        return [self.measure_block(b, template) for b in blocks]

    def measure_group(self, blocks: list[Block], template: Template) -> float:
        """Measure combined height of blocks rendered together with inline spacing.

        This gives accurate results matching actual card rendering, unlike summing
        individual block measurements which can differ due to CSS layout context.
        """
        from card_ast.renderer import ast_to_html
        inner_html = ast_to_html(blocks, template)
        html = self._make_page(inner_html, template)

        self._ensure_browser()
        self._page.set_content(html, wait_until="networkidle")
        self._page.evaluate("document.fonts.ready")

        height = self._page.evaluate("""
            () => {
                const el = document.querySelector('#measure-container');
                if (!el) return 0;
                const rect = el.getBoundingClientRect();
                return rect.height;
            }
        """)
        return float(height)

    def _build_measurement_page(self, block: Block, template: Template) -> str:
        inner = _block_to_html_snippet(block)
        return self._make_page(inner, template)

    def _make_page(self, inner_html: str, template: Template) -> str:
        padding = "p-4 pb-4" if template.wechat_mode else "p-10"
        # Tailwind classes like p-10 aren't loaded in measurement page,
        # so apply padding explicitly via inline style. This keeps
        # content at the same width as actual rendering, giving accurate heights.
        pad_style = "padding: 1rem; padding-bottom: 1rem;" if template.wechat_mode else "padding: 2.5rem;"
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="{template.font_import}">
    <style>
        body {{ margin: 0; padding: 0; }}
        .card-container {{ width: {self.window_width}px; box-sizing: border-box; }}
        /* Neutralize sibling spacing between measure-items */
        #measure-container > .measure-item + .measure-item {{
            margin-top: 0 !important;
        }}
        {self.css_content}
    </style>
</head>
<body>
    <div class="card-container {template.container_classes} {padding} theme-{template.id}" style="{template.container_style} {template.font_family} {pad_style} --spacing-multiplier: 1.0; --heading-multiplier: 1.0;">
        <div id="measure-container" class="markdown-body max-w-none w-full" style="overflow: hidden;">
            <div class="measure-item">{inner_html}</div>
        </div>
    </div>
</body>
</html>
"""

    def clear_cache(self):
        self._cache.clear()

    def close(self):
        if self._browser and self._owns_browser:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        if hasattr(self, '_pw'):
            try:
                self._pw.stop()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
