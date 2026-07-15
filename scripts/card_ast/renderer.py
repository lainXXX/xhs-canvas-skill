import os
import re
from card_ast.types import BlockType, Block, TextRun, CardAST, PageAST
from card_ast.template import Template, TemplateRegistry


def split_title(text: str, target_chars: int = 12) -> str:
    """Split h1 text into chunks at word boundaries near target_chars.

    Prefers whitespace breaks over character breaks to avoid splitting
    CJK compounds (e.g., "第二大脑" should not become "第二大/脑").
    Falls back to character split when no whitespace is near.
    """
    chunks = []
    text = text.strip()
    while text:
        if len(text) <= target_chars:
            chunks.append(text)
            break
        split_at = target_chars
        # Look back from target_chars for a whitespace boundary
        for i in range(target_chars, target_chars - 5, -1):
            if i < len(text) and text[i].isspace():
                split_at = i
                break
        chunks.append(text[:split_at].rstrip())
        text = text[split_at:].lstrip()
    spans = "".join([
        f'<span class="block text-left whitespace-nowrap" style="display: block; white-space: nowrap; text-align: left;">{chunk}</span>'
        for chunk in chunks
    ])
    return f'<h1 class="text-left" style="text-align: left;">{spans}</h1>'


def _text_runs_to_html(runs: list[TextRun]) -> str:
    """Convert TextRun list to HTML string."""
    parts = []
    for run in runs:
        text = run.text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        if run.code:
            text = f'<code>{text}</code>'
        if run.bold:
            text = f'<strong>{text}</strong>'
        if run.italic:
            text = f'<em>{text}</em>'
        if run.highlight:
            text = f'<mark>{text}</mark>'
        if run.link_url:
            text = f'<a href="{run.link_url}">{text}</a>'
        parts.append(text)
    return ''.join(parts)


def ast_to_html(blocks: list[Block], template: Template) -> str:
    """Convert AST blocks to HTML string with varied block-to-block spacing."""
    from card_ast.layout import compute_block_spacing, first_block_top_margin
    html_parts = []
    prev_type = None
    is_reader = template.is_reader_theme

    for block in blocks:
        # Compute margin-top: first block gets breathing room, rest use pair spacing
        if prev_type is None:
            mt = first_block_top_margin(is_reader)
        else:
            mt = compute_block_spacing(prev_type, block.type, is_reader)
        mt_attr = f' style="margin-top:{mt}px"' if mt else ''

        if block.type == BlockType.H1:
            text = ''.join(r.text for r in block.children)
            html_parts.append(split_title(text))
        elif block.type == BlockType.H2:
            html = _text_runs_to_html(block.children)
            html_parts.append(f'<h2{mt_attr}>{html}</h2>')
        elif block.type == BlockType.H3:
            html = _text_runs_to_html(block.children)
            html_parts.append(f'<h3{mt_attr}>{html}</h3>')
        elif block.type == BlockType.PARAGRAPH:
            html = _text_runs_to_html(block.children)
            html_parts.append(f'<p{mt_attr}>{html}</p>')
        elif block.type == BlockType.QUOTE:
            html = _text_runs_to_html(block.children)
            html_parts.append(f'<blockquote{mt_attr}><p>{html}</p></blockquote>')
        elif block.type == BlockType.LIST_UL:
            items_html = []
            for item in block.children:
                item_html = _text_runs_to_html(item.children)
                items_html.append(f'<li>{item_html}</li>')
            html_parts.append(f'<ul{mt_attr}>{"".join(items_html)}</ul>')
        elif block.type == BlockType.LIST_OL:
            items_html = []
            for item in block.children:
                item_html = _text_runs_to_html(item.children)
                items_html.append(f'<li>{item_html}</li>')
            html_parts.append(f'<ol{mt_attr}>{"".join(items_html)}</ol>')
        elif block.type == BlockType.LIST_ITEM:
            html = _text_runs_to_html(block.children)
            html_parts.append(f'<li{mt_attr}>{html}</li>')
        elif block.type == BlockType.CODE:
            code_text = ''
            for run in block.children:
                code_text += run.text
            escaped = code_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            html_parts.append(f'<pre{mt_attr}><code>{escaped}</code></pre>')
        elif block.type == BlockType.IMAGE:
            src = block.metadata.get('src', '') if hasattr(block, 'metadata') else ''
            alt = _text_runs_to_html(block.children) if block.children else ''
            html_parts.append(f'<img{mt_attr} src="{src}" alt="{alt}" />')
        elif block.type == BlockType.DIVIDER:
            html_parts.append(f'<hr{mt_attr} />')

        prev_type = block.type

    return '\n'.join(html_parts)


def _render_footer(page: PageAST, template: Template, author: str, total_pages: int) -> str:
    """Render page footer based on template."""
    idx = page.page_number
    tid = template.id

    if tid in ["wechat", "fc", "note", "kindle", "frame", "book", "bookmac"]:
        if tid == "fc":
            return f"""
            <div class="mt-5 flex justify-between text-[10px] uppercase font-mono border-t-4 border-[#D32F2F] pt-4 font-bold">
                <span>P{idx}</span>
                <span>SCORE 000000</span>
            </div>
            """
        elif tid == "note":
            return f"""
            <div class="mt-5 flex justify-between text-[11px] text-gray-400 font-sans pt-4">
                <span>Created by {author}</span>
                <span>Page {idx} of {total_pages}</span>
            </div>
            """
        elif tid in ["book", "bookmac"]:
            border_col = "#D5CDBE" if tid == "bookmac" else "#D5CDBE80"
            bg_col = "#594B40" if tid == "bookmac" else "#1A1816"
            text_col = "#FAF6EE" if tid == "bookmac" else "#F4EFE6"

            if idx == 1:
                author_sub = f"""
                <div class="flex items-center gap-2.5">
                    <div class="w-8 h-8 rounded-full bg-[{bg_col}] text-[{text_col}] flex items-center justify-center font-bold text-sm shadow-sm avatar-circle">
                        {author[0] if author else "匿"}
                    </div>
                    <div class="flex flex-col leading-none text-left">
                        <span class="text-[13px] font-bold text-stone-800">{author}</span>
                        <span class="text-[10px] text-gray-500 mt-0.5">2026/07/12</span>
                    </div>
                </div>
                """
            else:
                author_sub = f"""
                <div class="flex items-center gap-2 opacity-60">
                    <div class="w-5 h-5 rounded-full bg-[{bg_col}] text-[{text_col}] flex items-center justify-center font-bold text-[9px] shadow-sm avatar-circle">
                        {author[0] if author else "匿"}
                    </div>
                    <span class="font-medium text-[11px] uppercase tracking-wider">@{author}</span>
                </div>
                """

            return f"""
            <div class="mt-5 pt-4 border-t border-[{border_col}] flex items-center justify-between text-[13px] text-[#8C847B] font-sans footer-bar">
                {author_sub}
                <span>{idx} / {total_pages}</span>
            </div>
            """
        else:
            return ""
    else:
        return f"""
        <div class="flex items-center justify-between text-[13px] opacity-70 mt-5 pt-5 border-t border-black/10 tracking-widest font-sans footer-bar">
            <div class="flex items-center gap-2.5">
                <div class="w-6 h-6 rounded-full bg-gray-200 flex items-center justify-center text-[11px] font-bold shadow-sm avatar-circle">
                    {author[0] if author else "匿"}
                </div>
                <span class="font-medium">@{author}</span>
            </div>
            <span class="opacity-60">{idx} / {total_pages}</span>
        </div>
        """


def _render_wechat_header(page: PageAST, template: Template, author: str) -> str:
    """Render WeChat-specific header."""
    idx = page.page_number
    if idx == 1:
        return f"""
        <div class="bg-white p-6 pb-3 mb-3 shadow-sm flex items-center justify-between rounded-lg">
            <div class="flex items-center gap-3">
                <div class="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center text-[#576b95] font-bold text-sm">
                    {author[0] if author else "匿"}
                </div>
                <h3 class="text-[15px] font-medium text-[#333]">{author}</h3>
            </div>
            <span class="text-[12px] text-[#07C160] border border-[#07C160]/30 bg-[#07C160]/5 rounded px-2 py-0.5 font-medium tracking-wide">原创</span>
        </div>
        """
    else:
        inner_title = None
        for block in page.blocks:
            if block.type == BlockType.H2:
                inner_title = ''.join(r.text for r in block.children)
                break
        title_display = f"{idx:02d} / {inner_title}" if inner_title else f"第 {idx} 页"
        return f"""
        <div class="bg-white px-6 py-3.5 mb-2 shadow-sm flex items-center justify-between rounded-lg">
            <span class="text-[12px] text-[#07C160] font-bold tracking-wider truncate max-w-[70%]">
                {title_display}
            </span>
            <span class="text-[11px] text-gray-400 font-normal opacity-80">
                微信专栏
            </span>
        </div>
        """


def render_page_to_html(page: PageAST, template: Template, author: str, total_pages: int) -> str:
    """Render a single page AST into card HTML content (without outer wrapper)."""
    content_html = ast_to_html(page.blocks, template)

    if template.wechat_mode:
        header = _render_wechat_header(page, template, author)
        return f"""
        <div class="flex flex-col w-full h-full">
            {header}
            <div class="bg-white p-6 flex-1 overflow-hidden shadow-sm rounded-lg flex flex-col justify-between">
                <div class="flex-1 overflow-hidden markdown-body max-w-none w-full flex flex-col">
                    {content_html}
                </div>
            </div>
        </div>
        """
    else:
        footer_html = _render_footer(page, template, author, total_pages)
        # Fixed layout: content area (flex-1) fills remaining space, keeping
        # footer at exact same position on every page. Decorations share
        # content space (flow decorations reduce available content height,
        # absolute ones overlay — matching existing content_height budget).
        return f"""
        <div class="flex flex-col h-full w-full">
            <div class="flex-1 min-h-0 overflow-hidden markdown-body max-w-none w-full">
                {template.decorations_html}
                {content_html}
            </div>
            {footer_html}
        </div>
        """


def render_card_wrapper(page_html: str, page_number: int, template: Template,
                         spacing_multiplier: float = 1.0, heading_multiplier: float = 1.0) -> str:
    """Wrap page HTML in the card container div with theme classes."""
    padding_class = "p-4 pb-4" if template.wechat_mode else "p-10"
    overflow_cls = "" if template.id == "frame" else "overflow-hidden"
    return f"""
    <!-- CARD PAGE {page_number} -->
    <div class="card-outer shrink-0 relative flex flex-col items-center justify-center">
        <div class="absolute -top-7 left-2 text-xs font-mono font-bold text-gray-500 uppercase tracking-widest bg-gray-200 px-2 py-0.5 rounded shadow-sm">Page {page_number} / ?</div>
        <div id="card-{page_number}" class="card-container relative aspect-[3/4] w-[460px] h-[613.33px] {template.container_classes} {padding_class} {overflow_cls} theme-{template.id} page-{page_number}" style="{template.container_style} {template.font_family} --spacing-multiplier: {spacing_multiplier}; --heading-multiplier: {heading_multiplier};">
            {page_html}
        </div>
    </div>
    """


def load_and_process_css() -> str:
    """Load assets/index.css and process for embedding."""
    possible_paths = [
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "index.css"),
        "assets/index.css",
        "../assets/index.css",
    ]
    for p in possible_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    css = f.read()
                css = css.replace('@import "tailwindcss";', '')
                css = re.sub(r'@theme\s*\{([^}]+)\}', r':root {\1}', css)
                return css
            except Exception as e:
                print(f"[Warning] Failed to read index.css at {p}: {e}")
    print("[Warning] Could not find assets/index.css - rendering without theme styles")
    return ""


def render_full_preview(pages_html: list[str], template: Template, css_content: str, author: str) -> str:
    """Wrap all card wrappers in the full preview HTML page."""
    full_cards = "\n".join(pages_html)
    total = len(pages_html)

    # Fix the ? placeholder in card wrappers
    full_cards = full_cards.replace('Page 1 / ?', f'Page 1 / {total}')
    for i in range(1, total + 1):
        full_cards = full_cards.replace(f'Page {i} / ?', f'Page {i} / {total}')

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{template.name} - Card Preview</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="{template.font_import}">
    <style>
        body {{
            background-color: #EBEBEB;
            font-family: system-ui, -apple-system, sans-serif;
        }}
        .card-container {{
            box-sizing: border-box;
            box-shadow: 0 20px 50px rgba(0,0,0,0.12);
        }}
        .preview-carousel::-webkit-scrollbar {{
            display: none;
        }}
        .preview-carousel {{
            -ms-overflow-style: none;
            scrollbar-width: none;
        }}
        {css_content}
    </style>
</head>
<body class="min-h-screen flex flex-col items-center py-16 px-4 select-none">

    <div class="mb-10 text-center max-w-xl">
        <h1 class="text-2xl font-black text-stone-800 tracking-tight flex items-center justify-center gap-2">
            <span>✨</span> {template.name} 离线高保真预览
        </h1>
        <p class="text-xs text-stone-500 mt-1 font-medium">使用 card-writer AI 技能高保真编译。</p>
    </div>

    <div class="preview-carousel flex gap-12 items-center px-12 py-4 overflow-x-auto w-full max-w-7xl">
        {full_cards}
    </div>

    <div class="mt-12 text-center text-xs text-stone-400 font-medium">
        小红书最佳尺寸推荐：1080x1440 像素 (3:4)
    </div>

</body>
</html>
"""
