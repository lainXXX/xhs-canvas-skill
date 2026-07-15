import re
from card_ast.types import BlockType, TextRun, Block, CardAST


def parse_inline(text: str) -> list[TextRun]:
    """Parse inline formatting into TextRun list."""
    results = []
    pos = 0

    patterns = [
        (r'\$([^$]+)\$', 'latex'),
        (r'==([^=]+)==', 'highlight'),
        (r'\[([^\]]+)\]\(([^\)]+)\)', 'link'),
        (r'\*\*([^*]+)\*\*', 'bold'),
        (r'\*([^*]+)\*', 'italic'),
        (r'`([^`]+)`', 'code'),
    ]

    while pos < len(text):
        best_match = None
        best_start = None
        best_end = None
        best_kind = None
        best_groups = None

        for pat, kind in patterns:
            m = re.search(pat, text[pos:])
            if m:
                end = pos + m.end()
                if best_start is None or m.start() < best_start:
                    best_start = m.start()
                    best_match = m
                    best_end = end
                    best_kind = kind
                    best_groups = m.groups()

        if best_match is None:
            results.append(TextRun(text=text[pos:]))
            break

        start_rel = best_match.start()
        if start_rel > 0:
            results.append(TextRun(text=text[pos:pos + start_rel]))

        if best_kind == 'bold':
            results.append(TextRun(text=best_groups[0], bold=True))
        elif best_kind == 'italic':
            results.append(TextRun(text=best_groups[0], italic=True))
        elif best_kind == 'code':
            results.append(TextRun(text=best_groups[0], code=True))
        elif best_kind == 'highlight':
            results.append(TextRun(text=best_groups[0], highlight=True))
        elif best_kind == 'link':
            results.append(TextRun(text=best_groups[0], link_url=best_groups[1]))
        elif best_kind == 'latex':
            text = best_groups[0]
            text = re.sub(r'\\[a-zA-Z]+\{[^}]*\}', '', text)
            text = re.sub(r'\\[a-zA-Z]+', '', text)
            text = re.sub(r'[\^_{}]', '', text)
            text = text.strip()
            if text:
                results.append(TextRun(text=text))

        pos = best_end

    return results


def text_runs_to_plain(runs: list[TextRun]) -> str:
    return ''.join(r.text for r in runs)



def extract_metadata(markdown_text: str) -> tuple[dict, str]:
    """Extract metadata (author) from markdown."""
    metadata = {}
    text = markdown_text

    m = re.search(r'^\s*>\s*✍️\s*作者：\s*(.+)', text, re.MULTILINE)
    if m:
        metadata['author'] = m.group(1).strip()
        text = re.sub(r'^\s*>\s*✍️\s*作者：[^\n]+\n?', '', text, flags=re.MULTILINE)

    return metadata, text.strip()


def parse_markdown(markdown_text: str) -> CardAST:
    """Parse markdown string into CardAST."""
    metadata, clean_text = extract_metadata(markdown_text)
    lines = clean_text.split('\n')
    blocks: list[Block] = []
    in_code = False
    code_lines = []
    in_quote = False
    quote_lines = []
    in_list = False
    list_items: list[Block] = []
    list_type: str | None = None

    def close_list():
        nonlocal in_list, list_items, list_type
        if not in_list:
            return
        container_type = BlockType.LIST_UL if list_type == 'ul' else BlockType.LIST_OL
        blocks.append(Block(type=container_type, children=list_items))
        list_items = []
        in_list = False
        list_type = None

    def close_quote():
        nonlocal in_quote, quote_lines
        if not in_quote:
            return
        text = '\n'.join(quote_lines)
        runs = parse_inline(text)
        blocks.append(Block(type=BlockType.QUOTE, children=runs))
        quote_lines = []
        in_quote = False

    def add_paragraph(text: str):
        runs = parse_inline(text)
        blocks.append(Block(type=BlockType.PARAGRAPH, children=runs))

    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped and not in_code:
            close_quote()
            close_list()
            i += 1
            continue

        # Code block
        if stripped.startswith('```'):
            if in_code:
                code_lines.append(raw)
                code_text = '\n'.join(code_lines)
                lang = ''
                first_line = code_lines[0] if code_lines else ''
                if first_line.startswith('```') and len(first_line) > 3:
                    lang = first_line[3:].strip()
                # Remove the ``` fences for content
                content_lines = code_lines[1:-1] if len(code_lines) > 2 else []
                content = '\n'.join(content_lines)
                blocks.append(Block(
                    type=BlockType.CODE,
                    children=[TextRun(text=content)],
                    language=lang or None
                ))
                code_lines = []
                in_code = False
            else:
                close_list()
                close_quote()
                if code_lines:
                    pass  # shouldn't happen
                in_code = True
                code_lines = [raw]
            i += 1
            continue

        if in_code:
            code_lines.append(raw)
            i += 1
            continue

        # Divider (page break)
        if stripped == '---':
            close_list()
            close_quote()
            blocks.append(Block(type=BlockType.DIVIDER))
            i += 1
            continue

        # Headings
        if stripped.startswith('# '):
            close_list()
            close_quote()
            text = stripped[2:]
            runs = parse_inline(text)
            blocks.append(Block(type=BlockType.H1, children=runs, level=1))
            i += 1
            continue

        if stripped.startswith('## '):
            close_list()
            close_quote()
            text = stripped[3:]
            runs = parse_inline(text)
            blocks.append(Block(type=BlockType.H2, children=runs, level=2))
            i += 1
            continue

        if stripped.startswith('### '):
            close_list()
            close_quote()
            text = stripped[4:]
            runs = parse_inline(text)
            blocks.append(Block(type=BlockType.H3, children=runs, level=3))
            i += 1
            continue

        # Blockquote
        if stripped.startswith('> '):
            close_list()
            in_quote = True
            quote_lines.append(stripped[2:])
            i += 1
            continue

        # List items
        bullet_match = re.match(r'^[-*]\s+', stripped)
        numbered_match = re.match(r'^\d+\.\s+', stripped)

        if bullet_match or numbered_match:
            curr_type = 'ul' if bullet_match else 'ol'
            if not in_list:
                close_quote()
                in_list = True
                list_type = curr_type
            elif list_type != curr_type:
                close_list()
                in_list = True
                list_type = curr_type

            content = re.sub(r'^[-*]\s+', '', stripped)
            content = re.sub(r'^\d+\.\s+', '', content)
            runs = parse_inline(content)
            list_items.append(Block(type=BlockType.LIST_ITEM, children=runs))
            i += 1
            continue

        # Regular paragraph (accumulate multi-line)
        close_list()
        close_quote()
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            next_s = lines[i].strip()
            if not next_s or next_s.startswith('#') or next_s.startswith('>') or \
               next_s.startswith('```') or next_s == '---' or \
               next_s.startswith('- ') or next_s.startswith('* ') or \
               re.match(r'^\d+\.\s+', next_s):
                break
            para_lines.append(next_s)
            i += 1
        add_paragraph(' '.join(para_lines))

    close_list()
    close_quote()
    if in_code and code_lines:
        content_lines = code_lines[1:] if code_lines[0].startswith('```') else code_lines
        blocks.append(Block(
            type=BlockType.CODE,
            children=[TextRun(text='\n'.join(content_lines))]
        ))

    return CardAST(blocks=blocks, metadata=metadata)
