#!/usr/bin/env python3
"""Render a markdown article to PNG cards using a specified template.

Usage:
    python3 scripts/render.py <template_id> <markdown_file> [--html]

Output: ./output/<tid>__<article_name>/1.png, 2.png, ...

If --html is passed, also saves the HTML preview alongside PNGs.
"""
import sys, os, argparse, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from card_ast.parser import parse_markdown
from card_ast.template import TemplateRegistry
from card_ast.measurer import BlockMeasurer
from card_ast.layout import LayoutEngine
from card_ast.renderer import (
    render_page_to_html, render_card_wrapper, render_full_preview, load_and_process_css,
)
from card_ast.exporter import export_png_via_playwright


def render(md_path, template_id, save_html=False):
    md_name = os.path.splitext(os.path.basename(md_path))[0]
    output_dir = os.path.join(os.getcwd(), "output", f"{template_id}__{md_name}")

    with open(md_path, "r", encoding="utf-8") as f:
        raw = f.read()

    card_ast = parse_markdown(raw)
    author = card_ast.metadata.get("author", "排版大师")
    template = TemplateRegistry.get(template_id)
    css_content = load_and_process_css()

    with BlockMeasurer(css_content) as measurer:
        engine = LayoutEngine(measurer)
        pages = engine.paginate(card_ast, template)

        pages_html = []
        for page_ast in pages:
            page_html = render_page_to_html(page_ast, template, author, len(pages))
            wrapper = render_card_wrapper(
                page_html, page_ast.page_number, template,
                page_ast.spacing_multiplier, page_ast.heading_multiplier,
            )
            pages_html.append(wrapper)

        full_html = render_full_preview(pages_html, template, css_content, author)

    tmp_html = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".html", delete=False
    )
    tmp_html.write(full_html)
    tmp_path = tmp_html.name
    tmp_html.close()

    try:
        export_png_via_playwright(tmp_path, output_dir, template_id, len(pages))
        if save_html:
            html_out = os.path.join(output_dir, "index.html")
            os.rename(tmp_path, html_out)
            print(f"  [OK] HTML saved: {html_out}")
        else:
            os.unlink(tmp_path)
    finally:
        if os.path.exists(tmp_path) and not save_html:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    print(f"\nDone: {len(pages)} page(s) → {output_dir}/")


def main():
    parser = argparse.ArgumentParser(description="Render markdown to card PNGs")
    parser.add_argument("template", help="Template ID (academic, tech, book, ...)")
    parser.add_argument("markdown", help="Path to markdown article file")
    parser.add_argument("--html", action="store_true", help="Also save HTML preview")
    args = parser.parse_args()

    if not os.path.exists(args.markdown):
        print(f"Error: file not found: {args.markdown}")
        sys.exit(1)

    try:
        TemplateRegistry.get(args.template)
    except KeyError:
        available = TemplateRegistry.list_ids()
        print(f"Error: unknown template '{args.template}'. Available: {', '.join(available)}")
        sys.exit(1)

    render(args.markdown, args.template, save_html=args.html)


if __name__ == "__main__":
    main()
