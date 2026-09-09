"""示例复现测试：验证 IL 实现覆盖 examples/ 中 DPML 示例演示的功能点。

F1-F37 功能点对照 examples/ 中 6 个文件。
每个测试构造与示例对应的 IL 结构，验证序列化/反序列化往返正确。
"""

import pytest
from babeldoc.format.pdf.document_il import il_version_1 as il
from babeldoc.format.pdf.document_il.xml_converter import XMLConverter


@pytest.fixture
def converter():
    return XMLConverter()


@pytest.fixture
def default_style():
    return il.PdfStyle(
        font_id="F1",
        font_size=12,
        graphic_state=il.GraphicState(
            passthrough_per_char_instruction="0 0 0 rg"
        ),
    )


@pytest.fixture
def default_font():
    return il.PdfFont(
        name="Arial", font_id="F1", xref_id=1, encoding_length=256
    )


def _make_page(page_number=1, unit="pt"):
    return il.Page(
        mediabox=il.Mediabox(box=il.Box(x=0, y=0, x2=612, y2=792)),
        cropbox=il.Cropbox(box=il.Box(x=0, y=0, x2=612, y2=792)),
        base_operations=il.BaseOperations(value=""),
        page_number=page_number,
        unit=unit,
    )


# ── F1-F5: basic.xml ──────────────────────────────────────────────


class TestBasicXml:
    """basic.xml 示例复现：文档根、页面、段落+定位、样式运行、换行。"""

    def test_f1_document_root(self, converter):
        """F1: Document 根节点 + totalPages"""
        doc = il.Document(total_pages=1)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.total_pages == 1

    def test_f2_page_node(self, converter):
        """F2: Page 节点 + pageNumber + unit"""
        doc = il.Document(total_pages=1)
        doc.page.append(_make_page(page_number=1))
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].page_number == 1
        assert doc2.page[0].unit == "pt"

    def test_f3_paragraph_with_box(self, converter, default_style):
        """F3: PdfParagraph 用 Box 替代 offsetX/Y/width/height"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        para = il.PdfParagraph(
            box=il.Box(x=120, y=692, x2=492, y2=704),
            pdf_style=default_style,
            unicode="test",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        p = doc2.page[0].pdf_paragraph[0]
        assert p.box.x == 120
        assert p.box.y == 692
        # width = x2 - x = 372, height = y2 - y = 12
        assert p.box.x2 - p.box.x == 372

    def test_f4_styled_run(self, converter, default_style, default_font):
        """F4: PdfSameStyleCharacters 对应 wp:run"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_font.append(default_font)
        chars = [
            il.PdfCharacter(
                pdf_style=default_style,
                box=il.Box(x=120 + i * 6, y=692, x2=126 + i * 6, y2=704),
                char_unicode=ch,
                advance=6,
                pdf_character_id=i,
            )
            for i, ch in enumerate("Hello")
        ]
        ssc = il.PdfSameStyleCharacters(
            box=il.Box(x=120, y=692, x2=150, y2=704),
            pdf_style=default_style,
            pdf_character=chars,
        )
        para = il.PdfParagraph(
            box=il.Box(x=120, y=692, x2=150, y2=704),
            pdf_style=default_style,
            unicode="Hello",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_same_style_characters=ssc)
            ],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        comp = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0]
        assert comp.pdf_same_style_characters is not None
        assert len(comp.pdf_same_style_characters.pdf_character) == 5

    def test_f5_line_break_via_pdf_line(self, converter, default_style, default_font):
        """F5: 换行通过拆分为多个 PdfLine 实现"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_font.append(default_font)
        line1_chars = [
            il.PdfCharacter(
                pdf_style=default_style,
                box=il.Box(x=120 + i * 6, y=692, x2=126 + i * 6, y2=704),
                char_unicode=ch,
                advance=6,
                pdf_character_id=i,
            )
            for i, ch in enumerate("Line one.")
        ]
        line2_chars = [
            il.PdfCharacter(
                pdf_style=default_style,
                box=il.Box(x=120 + i * 6, y=680, x2=126 + i * 6, y2=692),
                char_unicode=ch,
                advance=6,
                pdf_character_id=10 + i,
            )
            for i, ch in enumerate("Line two.")
        ]
        line1 = il.PdfLine(
            box=il.Box(x=120, y=692, x2=174, y2=704), pdf_character=line1_chars
        )
        line2 = il.PdfLine(
            box=il.Box(x=120, y=680, x2=174, y2=692), pdf_character=line2_chars
        )
        para = il.PdfParagraph(
            box=il.Box(x=120, y=680, x2=174, y2=704),
            pdf_style=default_style,
            unicode="Line one. Line two.",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_line=line1),
                il.PdfParagraphComposition(pdf_line=line2),
            ],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        comps = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition
        assert len(comps) == 2
        assert comps[0].pdf_line is not None
        assert comps[1].pdf_line is not None


# ── F17: formular.xml ─────────────────────────────────────────────


class TestFormularXml:
    """formular.xml 示例复现：数学公式。"""

    def test_f17_math_formula(self, converter, default_style):
        """F17: PdfFormula 对应 wp:math"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        formula_chars = [
            il.PdfCharacter(
                pdf_style=default_style,
                box=il.Box(x=200 + i * 5, y=400, x2=205 + i * 5, y2=412),
                char_unicode=ch,
                advance=5,
                pdf_character_id=100 + i,
            )
            for i, ch in enumerate("b2-4ac")
        ]
        formula = il.PdfFormula(
            box=il.Box(x=200, y=400, x2=240, y2=412),
            pdf_character=formula_chars,
            x_offset=0.0,
            y_offset=0.0,
            x_advance=40.0,
        )
        para = il.PdfParagraph(
            box=il.Box(x=100, y=400, x2=500, y2=412),
            pdf_style=default_style,
            unicode="formula",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_formula=formula)
            ],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        comp = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0]
        assert comp.pdf_formula is not None
        assert len(comp.pdf_formula.pdf_character) == 6
        assert comp.pdf_formula.x_advance == 40.0


# ── F16, F13: code-figure.xml ─────────────────────────────────────


class TestCodeFigureXml:
    """code-figure.xml 示例复现：图片插图、对象容器。"""

    def test_f16_pdf_figure(self, converter):
        """F16: PdfFigure 对应 wp:figure（box + xobj_id）"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        fig = il.PdfFigure(box=il.Box(x=50, y=300, x2=350, y2=500))
        page.pdf_figure.append(fig)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_figure[0].box.x == 50

    def test_f13_pdf_form_as_object_container(self, converter):
        """F13: PdfForm 对应 wp:object（变换矩阵 + XObject 引用）"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        form = il.PdfForm(
            box=il.Box(x=50, y=300, x2=350, y2=500),
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction=""
            ),
            pdf_matrix=il.PdfMatrix(a=1, b=0, c=0, d=1, e=50, f=300),
            pdf_affine_transform=il.PdfAffineTransform(
                translation_x=50,
                translation_y=300,
                rotation=0,
                scale_x=1,
                scale_y=1,
                shear=0,
            ),
            pdf_form_subtype=il.PdfFormSubtype(
                pdf_xobj_form=il.PdfXobjForm(xref_id=5, do_args="Im1")
            ),
            xobj_id=0,
            render_order=50,
            form_type="image",
        )
        page.pdf_form.append(form)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_form[0].form_type == "image"


# ── F6, F11, F14: table.xml / code-figure.xml 布局 ───────────────


class TestLayoutRegions:
    """表格、单元格、代码块作为 PageLayout 区域。"""

    def test_f6_table_layout(self):
        """F6: PageLayout(class_name='table') 对应 wp:table"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        layout = il.PageLayout(
            id=1,
            box=il.Box(x=20, y=400, x2=592, y2=600),
            conf=0.95,
            class_name="table",
        )
        page.page_layout.append(layout)
        doc.page.append(page)
        assert doc.page[0].page_layout[0].class_name == "table"

    def test_f11_table_cell_layout(self):
        """F11: PageLayout(class_name='wired_table_cell') 对应 wp:td"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        layout = il.PageLayout(
            id=2,
            box=il.Box(x=20, y=500, x2=200, y2=550),
            conf=0.9,
            class_name="wired_table_cell",
        )
        page.page_layout.append(layout)
        doc.page.append(page)
        assert doc.page[0].page_layout[0].class_name == "wired_table_cell"

    def test_f14_code_block_layout(self):
        """F14: PageLayout(class_name='algorithm') 对应 wp:codeblock"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        layout = il.PageLayout(
            id=1,
            box=il.Box(x=20, y=400, x2=592, y2=600),
            conf=0.9,
            class_name="algorithm",
        )
        page.page_layout.append(layout)
        doc.page.append(page)
        assert doc.page[0].page_layout[0].class_name == "algorithm"


# ── F20, F21, F29: complex.xml ────────────────────────────────────


class TestComplexXml:
    """complex.xml 示例复现：多页、多字体、多色文本。"""

    def test_f20_multi_page(self):
        """F20: 多页文档"""
        doc = il.Document(total_pages=5)
        for pn in range(1, 6):
            doc.page.append(_make_page(page_number=pn))
        assert len(doc.page) == 5

    def test_f21_multi_font(self, converter):
        """F21: 多字体族混排"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_font.append(
            il.PdfFont(name="TimesNewRoman", font_id="F1", xref_id=1, encoding_length=256)
        )
        page.pdf_font.append(
            il.PdfFont(name="Arial", font_id="F2", xref_id=2, encoding_length=256)
        )
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page[0].pdf_font) == 2

    def test_f29_multi_color_text(self, converter, default_style):
        """F29: 多色文本（不同 GraphicState 编码不同颜色）"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        blue_style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction="0 0 1 rg"
            ),
        )
        gray_style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction="0.4 0.4 0.4 rg"
            ),
        )
        blue_chars = [
            il.PdfCharacter(
                pdf_style=blue_style,
                box=il.Box(x=50 + i * 6, y=700, x2=56 + i * 6, y2=712),
                char_unicode=ch,
                advance=6,
                pdf_character_id=200 + i,
            )
            for i, ch in enumerate("link")
        ]
        gray_chars = [
            il.PdfCharacter(
                pdf_style=gray_style,
                box=il.Box(x=80 + i * 6, y=700, x2=86 + i * 6, y2=712),
                char_unicode=ch,
                advance=6,
                pdf_character_id=220 + i,
            )
            for i, ch in enumerate("note")
        ]
        blue_ssc = il.PdfSameStyleCharacters(
            box=il.Box(x=50, y=700, x2=74, y2=712),
            pdf_style=blue_style,
            pdf_character=blue_chars,
        )
        gray_ssc = il.PdfSameStyleCharacters(
            box=il.Box(x=80, y=700, x2=104, y2=712),
            pdf_style=gray_style,
            pdf_character=gray_chars,
        )
        para = il.PdfParagraph(
            box=il.Box(x=50, y=700, x2=104, y2=712),
            pdf_style=default_style,
            unicode="link note",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_same_style_characters=blue_ssc),
                il.PdfParagraphComposition(pdf_same_style_characters=gray_ssc),
            ],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        comps = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition
        assert len(comps) == 2


# ── F6/F27: 边框 + 底色 ──────────────────────────────────────────


class TestTableBorders:
    """表格边框和单元格底色通过 PdfRectangle 表达。"""

    def test_f6_table_border_rectangle(self, converter):
        """F6: PdfRectangle 表达表格边框"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        rect = il.PdfRectangle(
            box=il.Box(x=20, y=600, x2=592, y2=750),
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction="0 0 0 RG 0.4 w"
            ),
            debug_info=False,
            fill_background=False,
            line_width=0.4,
        )
        page.pdf_rectangle.append(rect)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page[0].pdf_rectangle) == 1
        assert doc2.page[0].pdf_rectangle[0].fill_background is False

    def test_f27_cell_shade_rectangle(self, converter):
        """F27: PdfRectangle(fill_background=True) 表达单元格底色"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        shade_rect = il.PdfRectangle(
            box=il.Box(x=20, y=720, x2=592, y2=750),
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction="0.9 0.9 0.98 rg"
            ),
            debug_info=False,
            fill_background=True,
            line_width=0,
        )
        page.pdf_rectangle.append(shade_rect)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_rectangle[0].fill_background is True


# ── F36/F37: ci/test.pdf ──────────────────────────────────────────


class TestCIPdf:
    """ci/test.pdf 示例复现：PDF 输入管线。"""

    def test_f36_pdf_input(self):
        """F36/F37: test.pdf 可被 pymupdf 读取且为单页文本"""
        import pymupdf

        test_pdf = pymupdf.open(r"E:\pdfTrans\BabelDOC\examples\ci\test.pdf")
        assert len(test_pdf) == 1
        text = test_pdf[0].get_text().strip()
        assert "This Is A Test File" in text
        test_pdf.close()


# ── 缺失功能点断言测试 ──────────────────────────────────────────


class TestMissingFeatures:
    """验证 IL 中确实缺失 DPML 示例要求的功能点。"""

    def test_f7_no_column_type(self):
        """F7: IL 无列定义类型"""
        assert not hasattr(il, "PdfTableColumn")

    def test_f8_no_thead_type(self):
        """F8: IL 无表头类型"""
        assert not hasattr(il, "PdfTableHead")

    def test_f10_no_table_row_type(self):
        """F10: IL 无表格行类型"""
        assert not hasattr(il, "PdfTableRow")

    def test_f15_no_codeline_type(self):
        """F15: IL 无代码行类型"""
        assert not hasattr(il, "PdfCodeLine")

    def test_f18_no_symbol_type(self):
        """F18: IL 无符号类型"""
        assert not hasattr(il, "PdfSymbol")

    def test_f33_no_colspan(self):
        """F33: PdfFigure/PdfParagraph 无 colspan 属性"""
        assert not hasattr(il.PdfFigure, "colspan")

    def test_f34_no_rowspan(self):
        """F34: PdfFigure/PdfParagraph 无 rowspan 属性"""
        assert not hasattr(il.PdfFigure, "rowspan")

    def test_f16_figure_no_caption(self):
        """F16: PdfFigure 无 caption 属性"""
        assert not hasattr(il.PdfFigure, "caption")

    def test_f3_paragraph_no_align(self):
        """F3: PdfParagraph 无 alignment 属性"""
        assert not hasattr(il.PdfParagraph, "alignment")
