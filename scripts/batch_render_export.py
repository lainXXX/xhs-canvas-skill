#!/usr/bin/env python3
"""Batch render and export all 28 template/article combos to PNGs."""
import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

from card_ast.parser import parse_markdown
from card_ast.template import TemplateRegistry
from card_ast.measurer import FallbackMeasurer, BlockMeasurer
from card_ast.layout import LayoutEngine
from card_ast.renderer import (
    render_page_to_html, render_card_wrapper, render_full_preview, load_and_process_css,
)
from card_ast.exporter import export_png_via_playwright

ARTICLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "markdown_test_articles")
OUTPUT_HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "batch_output_v2")
OUTPUT_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "batch_pngs")
os.makedirs(OUTPUT_HTML, exist_ok=True)
os.makedirs(OUTPUT_PNG, exist_ok=True)

COMBO_MAP = {
    "academic": ["04_极简学术论文摘要", "20_精益创业从0到1模型"],
    "tech": ["05_代码重构与设计模式", "N4_终端美学"],
    "book": ["18_百年孤独名译本对比分析", "N3_瓦尔登湖经典选读"],
    "bookmac": ["12_经典黑胶唱片挑选极客指南", "N4_终端美学"],
    "macbook": ["08_硅谷钢铁侠的晨间冥想", "N8_独立开发者晨间仪式"],
    "text": ["16_现代诗在地铁站台遇见秋天", "N6_美术馆之夜"],
    "note": ["01_高密度排版指南", "N9_Obsidian第二大脑搭建"],
}

def find_md(article_name):
    """Find markdown file by article name (with or without prefix)."""
    # Direct match
    for f in os.listdir(ARTICLES_DIR):
        if f.endswith(".md") and article_name in f:
            return os.path.join(ARTICLES_DIR, f)
    return None

def compile_to_html(template_id, article_name, measurer=None):
    """Compile a single article+template combo to HTML."""
    md_path = find_md(article_name)
    if not md_path:
        print(f"  SKIP: no markdown for '{article_name}'")
        return None, 0

    with open(md_path, 'r', encoding='utf-8') as f:
        raw_content = f.read()

    card_ast = parse_markdown(raw_content)
    author = card_ast.metadata.get("author", "排版大师")
    template = TemplateRegistry.get(template_id)

    css_content = load_and_process_css()
    if measurer is None:
        with FallbackMeasurer() as m:
            engine = LayoutEngine(m)
            pages = engine.paginate(card_ast, template)
    else:
        engine = LayoutEngine(measurer)
        pages = engine.paginate(card_ast, template)

    pages_html = []
    for page_ast in pages:
        page_html = render_page_to_html(page_ast, template, author, len(pages))
        wrapper = render_card_wrapper(
            page_html, page_ast.page_number, template,
            page_ast.spacing_multiplier, page_ast.heading_multiplier
        )
        pages_html.append(wrapper)

    full_html = render_full_preview(pages_html, template, css_content, author)

    out_name = f"{template_id}__{article_name}.html"
    out_path = os.path.join(OUTPUT_HTML, out_name)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(full_html)

    print(f"  Rendered: {out_name} ({len(pages)} pages)")
    return out_path, len(pages)

def main():
    total = sum(len(articles) for articles in COMBO_MAP.values())
    done = 0

    css_content = load_and_process_css()
    measurer = BlockMeasurer(css_content)
    prev_tid = None

    for tid, articles in COMBO_MAP.items():
        if tid != prev_tid:
            measurer.clear_cache()
            prev_tid = tid
        print(f"\n[{tid}]")
        for art in articles:
            html_path, pages = compile_to_html(tid, art, measurer)
            if html_path and pages > 0:
                measurer.close()  # free Playwright for export
                png_dir = os.path.join(OUTPUT_PNG, f"{tid}__{art}")
                export_png_via_playwright(html_path, png_dir, tid, pages)
                done += 1

    measurer.close()  # one final close in case of early exit
    print(f"\n{'='*50}")
    print(f"Done: {done}/{total} combos exported")

if __name__ == "__main__":
    main()
