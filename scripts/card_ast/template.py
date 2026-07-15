from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Template:
    id: str
    name: str
    container_classes: str
    container_style: str
    font_import: str
    font_family: str
    decorations_html: str
    content_height: int = 440
    is_reader_theme: bool = False
    layout_exclusive: bool = False
    wechat_mode: bool = False
    bottom_reserved: int = 0  # px reserved at bottom beyond BOTTOM_SAFETY


class TemplateRegistry:
    _templates: dict[str, Template] = {}
    _loaded = False

    @classmethod
    def register(cls, template: Template) -> None:
        cls._templates[template.id] = template

    @classmethod
    def get(cls, template_id: str) -> Template:
        if not cls._loaded:
            cls.load_defaults()
        if template_id not in cls._templates:
            raise KeyError(f"Unknown template: {template_id}")
        return cls._templates[template_id]

    @classmethod
    def list_ids(cls) -> list[str]:
        if not cls._loaded:
            cls.load_defaults()
        return list(cls._templates.keys())

    @classmethod
    def load_defaults(cls) -> None:
        if cls._loaded:
            return
        cls._load_all()
        cls._loaded = True

    @classmethod
    def _load_all(cls) -> None:
        cls.register(Template(
            id="academic",
            name="Academic 学术风",
            container_classes="bg-[#FCFBF8] text-[#2c2c2c] font-serif",
            container_style="background-image: radial-gradient(#e5e5e5 1px, transparent 1px); background-size: 20px 20px;",
            font_import="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Noto+Serif+SC:wght@400;700&display=swap",
            font_family="font-family: 'Noto Serif SC', 'Playfair Display', serif;",
            decorations_html="""
            <div class="flex justify-between items-center text-[13px] tracking-[0.25em] opacity-40 mb-8 font-sans uppercase">
                <span>É t u d e s</span>
                <span>№ 01 / S 0 1</span>
            </div>
            """,
            content_height=460,
            is_reader_theme=True,
        ))

        cls.register(Template(
            id="tech",
            name="Tech 科技风",
            container_classes="bg-[#121212] text-[#f0f0f0] font-mono",
            container_style="background-image: linear-gradient(to right, #1f1f1f 1px, transparent 1px), linear-gradient(to bottom, #1f1f1f 1px, transparent 1px); background-size: 40px 40px;",
            font_import="https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;600&family=Noto+Sans+SC:wght@400;700&display=swap",
            font_family="font-family: 'Fira Code', 'Noto Sans SC', monospace;",
            decorations_html="""
            <div class="flex justify-between items-center text-[11px] font-bold text-cyan-500 opacity-60 uppercase mb-6 tracking-widest font-mono">
                <span>// TERMINAL_ACTIVE</span>
                <span>SYS_READY</span>
            </div>
            """,
            content_height=410,
        ))

        cls.register(Template(
            id="book",
            name="Book 纸质书",
            container_classes="bg-[#F4EFE6] text-[#2C2825] font-serif",
            container_style="",
            font_import="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;700&display=swap",
            font_family="font-family: 'Noto Serif SC', serif;",
            decorations_html="",
            content_height=460,
            is_reader_theme=True,
        ))

        cls.register(Template(
            id="bookmac",
            name="BookMac 书卷窗口",
            container_classes="bg-[#FAF6EE] text-[#2C2825] font-serif rounded-xl border border-[#D5CDBE] relative shadow-md",
            container_style="",
            font_import="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;700&display=swap",
            font_family="font-family: 'Noto Serif SC', serif;",
            decorations_html="""
            <div class="absolute top-0 left-0 w-full h-[32px] bg-[#EFE9DD] border-b border-[#D5CDBE] flex items-center px-4 gap-2 z-10">
                <div class="w-3 h-3 rounded-full bg-[#E57373]"></div>
                <div class="w-3 h-3 rounded-full bg-[#FFB74D]"></div>
                <div class="w-3 h-3 rounded-full bg-[#81C784]"></div>
                <span class="text-[10px] text-[#8C847B] font-sans ml-auto uppercase tracking-wider font-semibold">BookMac.app</span>
            </div>
            """,
            content_height=460,
            is_reader_theme=True,
        ))

        cls.register(Template(
            id="macbook",
            name="MacBook",
            container_classes="bg-gradient-to-br from-gray-50 to-gray-200 text-gray-800 font-sans rounded-xl border border-gray-300 relative pt-12 shadow-md",
            container_style="",
            font_import="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Noto+Sans+SC:wght@400;700&display=swap",
            font_family="font-family: 'Inter', 'Noto Sans SC', sans-serif;",
            decorations_html="""
            <div class="absolute top-0 left-0 w-full h-[32px] bg-[#f1f1f1] border-b border-gray-300 flex items-center px-4 gap-2 z-10">
                <div class="w-3 h-3 rounded-full bg-[#ff5f56]"></div>
                <div class="w-3 h-3 rounded-full bg-[#ffbd2e]"></div>
                <div class="w-3 h-3 rounded-full bg-[#27c93f]"></div>
            </div>
            """,
        ))

        cls.register(Template(
            id="note",
            name="Note 笔记",
            container_classes="bg-[#F7F6F3] text-[#37352F] font-sans border border-[#e5e5e5] rounded-md",
            container_style="background-image: radial-gradient(#e5e5e5 1.5px, transparent 1.5px); background-size: 20px 20px;",
            font_import="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Noto+Sans+SC:wght@400;700&display=swap",
            font_family="font-family: 'Inter', 'Noto Sans SC', sans-serif;",
            decorations_html="",
        ))

        cls.register(Template(
            id="text",
            name="Text Note",
            container_classes="bg-white text-gray-900 font-serif border border-gray-100",
            container_style="background-image: linear-gradient(to right, #80808012 1px, transparent 1px), linear-gradient(to bottom, #80808012 1px, transparent 1px); background-size: 24px 24px;",
            font_import="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;700&display=swap",
            font_family="font-family: 'Noto Serif SC', serif;",
            decorations_html="",
        ))

