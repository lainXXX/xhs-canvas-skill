import os


def export_png_via_playwright(html_path: str, output_dir: str,
                                template_id: str, pages_count: int) -> bool:
    """Export all card pages to PNG files using Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("\n[INFO] Playwright is not installed. To automate PNG exports, run:")
        print("       pip install playwright && playwright install")
        print("       Then pass the --export flag again!")
        return False

    print(f"\n[EXPORT] Launching headless browser to export {pages_count} pages to PNGs...")
    os.makedirs(output_dir, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()

        abs_html_path = os.path.abspath(html_path)
        page.goto(f"file://{abs_html_path}")
        page.wait_for_timeout(1000)

        for i in range(1, pages_count + 1):
            element = page.locator(f"#card-{i}")
            if element:
                png_path = os.path.join(output_dir, f"{i}.png")
                element.screenshot(
                    path=png_path,
                    scale="css",
                    animations="disabled"
                )
                print(f"  [OK] Exported: {png_path}")

        browser.close()

    print("\n[SUCCESS] All pages exported successfully!")
    return True
