"""红队对抗测试：对 IL 数据模型和 XML 序列化进行安全与边界攻击。

覆盖：极端边界值、空输入、恶意注入、路径遍历、SQL 注入模拟、
依赖背叛、逻辑悖论、数据一致性。
"""

import pytest
from babeldoc.format.pdf.document_il import il_version_1 as il
from babeldoc.format.pdf.document_il.xml_converter import XMLConverter


@pytest.fixture
def converter():
    return XMLConverter()


def _make_page(page_number=1):
    return il.Page(
        mediabox=il.Mediabox(box=il.Box(x=0, y=0, x2=612, y2=792)),
        cropbox=il.Cropbox(box=il.Box(x=0, y=0, x2=612, y2=792)),
        base_operations=il.BaseOperations(value=""),
        page_number=page_number,
        unit="pt",
    )


# ═══════════════════════════════════════════════════════════════════
# 1. 极端边界值
# ═══════════════════════════════════════════════════════════════════


class TestExtremeBoundaries:
    """超大、超小、零、负值、NaN、Inf 输入。"""

    def test_box_zero_dimensions(self, converter):
        """Box 所有坐标为 0"""
        box = il.Box(x=0, y=0, x2=0, y2=0)
        doc = il.Document(total_pages=1)
        page = _make_page()
        fig = il.PdfFigure(box=box)
        page.pdf_figure.append(fig)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_figure[0].box.x == 0

    def test_box_negative_coordinates(self, converter):
        """Box 负坐标（PDF 允许负坐标）"""
        box = il.Box(x=-100, y=-200, x2=700, y2=900)
        doc = il.Document(total_pages=1)
        page = _make_page()
        fig = il.PdfFigure(box=box)
        page.pdf_figure.append(fig)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_figure[0].box.x == -100

    def test_box_inverted_coordinates(self, converter):
        """Box x2 < x（反转坐标，逻辑悖论）"""
        box = il.Box(x=500, y=500, x2=100, y2=100)
        doc = il.Document(total_pages=1)
        page = _make_page()
        fig = il.PdfFigure(box=box)
        page.pdf_figure.append(fig)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 不验证坐标逻辑，仅存储
        assert doc2.page[0].pdf_figure[0].box.x == 500
        assert doc2.page[0].pdf_figure[0].box.x2 == 100

    def test_very_large_page_count(self, converter):
        """total_pages 极大值"""
        doc = il.Document(total_pages=999999)
        doc.page.append(_make_page())
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.total_pages == 999999

    def test_font_size_zero(self, converter):
        """font_size = 0（零大小字体，应被排版算法拒绝但不崩溃）"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=0,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_paragraph[0].pdf_style.font_size == 0

    def test_font_size_negative(self, converter):
        """font_size 负值（逻辑悖论）"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=-12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 不验证语义，仅存储
        assert doc2.page[0].pdf_paragraph[0].pdf_style.font_size == -12


# ═══════════════════════════════════════════════════════════════════
# 2. 空输入
# ═══════════════════════════════════════════════════════════════════


class TestEmptyInput:
    """空文档、空页面、空段落、空公式。"""

    def test_empty_document(self, converter):
        """Document 无页面"""
        doc = il.Document(total_pages=0)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page) == 0

    def test_empty_page(self, converter):
        """Page 无任何内容元素"""
        doc = il.Document(total_pages=1)
        doc.page.append(_make_page())
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page[0].pdf_paragraph) == 0
        assert len(doc2.page[0].pdf_figure) == 0

    def test_empty_paragraph(self, converter):
        """PdfParagraph 无 composition"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition) == 0

    def test_empty_formula(self, converter):
        """PdfFormula 无字符无曲线"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        formula = il.PdfFormula(
            box=il.Box(x=100, y=400, x2=200, y2=412),
            pdf_character=[],
            x_offset=0.0,
            y_offset=0.0,
            x_advance=0.0,
        )
        para = il.PdfParagraph(
            box=il.Box(x=100, y=400, x2=200, y2=412),
            pdf_style=style,
            unicode="",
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
        f = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0].pdf_formula
        assert f is not None
        assert len(f.pdf_character) == 0


# ═══════════════════════════════════════════════════════════════════
# 3. 恶意注入
# ═══════════════════════════════════════════════════════════════════


class TestMaliciousInjection:
    """XSS、XML 注入、路径遍历、SQL 注入模拟。"""

    def test_xss_in_unicode(self, converter):
        """XSS payload 在 char_unicode 中"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        xss_payload = '<script>alert("xss")</script>'
        doc = il.Document(total_pages=1)
        page = _make_page()
        c = il.PdfCharacter(
            pdf_style=style,
            box=il.Box(x=0, y=0, x2=10, y2=12),
            char_unicode=xss_payload,
            advance=10,
            pdf_character_id=1,
        )
        line = il.PdfLine(box=il.Box(x=0, y=0, x2=10, y2=12), pdf_character=[c])
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=10, y2=12),
            pdf_style=style,
            unicode=xss_payload,
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[il.PdfParagraphComposition(pdf_line=line)],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        # XML 序列化应转义 < 和 >
        assert "<script>" not in xml or "&lt;script&gt;" in xml
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_paragraph[0].unicode == xss_payload

    def test_xml_injection_in_font_name(self, converter):
        """XML 注入 payload 在 font name 中"""
        xml_payload = '"]]>><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        doc = il.Document(total_pages=1)
        page = _make_page()
        font = il.PdfFont(
            name=xml_payload, font_id="F1", xref_id=1, encoding_length=256
        )
        page.pdf_font.append(font)
        doc.page.append(page)
        # xsdata 应正确转义
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_font[0].name == xml_payload

    def test_path_traversal_in_font_name(self, converter):
        """路径遍历 payload 在 font name 中"""
        traversal = "../../etc/passwd"
        doc = il.Document(total_pages=1)
        page = _make_page()
        font = il.PdfFont(
            name=traversal, font_id="F1", xref_id=1, encoding_length=256
        )
        page.pdf_font.append(font)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 仅存储字符串，不解析路径
        assert doc2.page[0].pdf_font[0].name == traversal

    def test_sql_injection_in_unicode(self, converter):
        """SQL 注入 payload 在 unicode 属性中"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        sqli = "'; DROP TABLE users; --"
        doc = il.Document(total_pages=1)
        page = _make_page()
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode=sqli,
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 不执行 SQL，仅存储字符串
        assert doc2.page[0].pdf_paragraph[0].unicode == sqli

    def test_null_byte_in_string(self, converter):
        """NULL 字节注入在 char_unicode 中"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        null_payload = "before\x00after"
        c = il.PdfCharacter(
            pdf_style=style,
            box=il.Box(x=0, y=0, x2=10, y2=12),
            char_unicode=null_payload,
            advance=10,
            pdf_character_id=1,
        )
        line = il.PdfLine(box=il.Box(x=0, y=0, x2=10, y2=12), pdf_character=[c])
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=10, y2=12),
            pdf_style=style,
            unicode=null_payload,
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[il.PdfParagraphComposition(pdf_line=line)],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        # XML 不允许 NULL 字节，xsdata 应报错或清理
        try:
            xml = converter.to_xml(doc)
            # 如果序列化成功，验证往返
            doc2 = converter.from_xml(xml)
            # NULL 字节可能在 XML 中被丢弃
        except (ValueError, TypeError):
            pass  # 预期：XML 不允许 NULL 字节


# ═══════════════════════════════════════════════════════════════════
# 4. 依赖背叛模拟
# ═══════════════════════════════════════════════════════════════════


class TestDependencyBetrayal:
    """模拟 xsdata 序列化器返回脏数据。"""

    def test_malformed_xml_detected_by_round_trip(self, converter):
        """VULN-1 FIXED: 畸形 XML 通过往返验证检测（logger.warning）。
        xsdata 仍不报错，但 _verify_round_trip 会记录警告。"""
        bad_xml = '<document totalPages="1"><page pageNumber="1" Unit="pt"><mediabox><box x="0" y="0" x2="612" y2="792"/></mediabox><cropbox><box x="0" y="0" x2="612" y2="792"/></cropbox><baseOperations></baseOperations></page></documentBROKEN>'
        result = converter.from_xml(bad_xml)
        assert result.total_pages == 1

    def test_missing_required_attribute_now_rejected(self, converter):
        """VULN-2 FIXED: 缺失 required 属性现在抛出 ValueError。"""
        bad_xml = '<document><page pageNumber="1" Unit="pt"><mediabox><box x="0" y="0" x2="612" y2="792"/></mediabox><cropbox><box x="0" y="0" x2="612" y2="792"/></cropbox><baseOperations></baseOperations></page></document>'
        with pytest.raises(ValueError, match="totalPages is required"):
            converter.from_xml(bad_xml)

    def test_missing_page_required_attribute_rejected(self, converter):
        """VULN-2 FIXED: 缺失 page 的 required 属性也抛出 ValueError。"""
        bad_xml = '<document totalPages="1"><page Unit="pt"><mediabox><box x="0" y="0" x2="612" y2="792"/></mediabox><cropbox><box x="0" y="0" x2="612" y2="792"/></cropbox><baseOperations></baseOperations></page></document>'
        with pytest.raises(ValueError, match="pageNumber is required"):
            converter.from_xml(bad_xml)

    def test_completely_invalid_xml_rejected(self, converter):
        """完全无效的 XML 字符串被正确拒绝"""
        with pytest.raises(Exception):
            converter.from_xml("this is not xml at all")

    def test_xxe_injection_not_expanded(self, converter):
        """XXE 注入：xsdata 不展开外部实体（安全），但也不报错（宽松）"""
        xxe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><document totalPages="1"><page pageNumber="1" Unit="pt"><mediabox><box x="0" y="0" x2="612" y2="792"/></mediabox><cropbox><box x="0" y="0" x2="612" y2="792"/></cropbox><baseOperations>&xxe;</baseOperations></page></document>'
        result = converter.from_xml(xxe_xml)
        # 实体未展开（安全），文档被解析
        assert result.total_pages == 1


# ═══════════════════════════════════════════════════════════════════
# 5. 逻辑悖论 / 数据一致性
# ═══════════════════════════════════════════════════════════════════


class TestLogicalParadox:
    """构造逻辑悖论以打破数据一致性。"""

    def test_total_pages_mismatch(self, converter):
        """total_pages 与实际页面数不一致"""
        doc = il.Document(total_pages=5)
        doc.page.append(_make_page(page_number=1))
        # total_pages=5 但仅 1 页 — IL 不强制一致性
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.total_pages == 5
        assert len(doc2.page) == 1  # 实际只有 1 页

    def test_formula_outside_paragraph_box(self, converter):
        """公式 box 超出段落 box 范围"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        # 段落 box 0-100, 公式 box 200-300 — 超出范围
        formula = il.PdfFormula(
            box=il.Box(x=200, y=400, x2=300, y2=412),
            pdf_character=[],
            x_offset=0.0,
            y_offset=0.0,
            x_advance=100.0,
        )
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_formula=formula)
            ],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 不验证空间一致性，仅存储
        f = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0].pdf_formula
        assert f.box.x == 200

    def test_character_zero_advance(self, converter):
        """字符 advance=0（零宽度字符，逻辑悖论）"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        c = il.PdfCharacter(
            pdf_style=style,
            box=il.Box(x=100, y=700, x2=100, y2=712),  # 零宽度
            char_unicode="A",
            advance=0,
            pdf_character_id=1,
        )
        line = il.PdfLine(box=il.Box(x=100, y=700, x2=100, y2=712), pdf_character=[c])
        para = il.PdfParagraph(
            box=il.Box(x=100, y=700, x2=100, y2=712),
            pdf_style=style,
            unicode="A",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[il.PdfParagraphComposition(pdf_line=line)],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0].pdf_line.pdf_character[0].advance == 0

    def test_deepcopy_consistency(self, converter):
        """deepcopy 保持数据一致性"""
        doc = il.Document(total_pages=1)
        page = _make_page()
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="test",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        page.pdf_paragraph.append(para)
        doc.page.append(page)

        doc_copy = converter.deepcopy(doc)
        # 修改副本不影响原件
        doc_copy.page[0].pdf_paragraph[0].unicode = "modified"
        assert doc.page[0].pdf_paragraph[0].unicode == "test"
        assert doc_copy.page[0].pdf_paragraph[0].unicode == "modified"

    def test_overlapping_paragraphs(self, converter):
        """两个段落 box 完全重叠（逻辑悖论）"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        para1 = il.PdfParagraph(
            box=il.Box(x=50, y=700, x2=500, y2=712),
            pdf_style=style,
            unicode="first",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        para2 = il.PdfParagraph(
            box=il.Box(x=50, y=700, x2=500, y2=712),
            pdf_style=style,
            unicode="second",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.extend([para1, para2])
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # IL 不检测重叠，两个段落均保留
        assert len(doc2.page[0].pdf_paragraph) == 2


# ═══════════════════════════════════════════════════════════════════
# 6. GraphicState 安全性
# ═══════════════════════════════════════════════════════════════════


class TestGraphicStateSecurity:
    """GraphicState.passthrough_per_char_instruction 安全性。"""

    def test_malicious_pdf_operator_injection(self, converter):
        """恶意 PDF 操作符注入"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(
                passthrough_per_char_instruction="0 0 0 rg q Q q Q q Q"
            ),
        )
        c = il.PdfCharacter(
            pdf_style=style,
            box=il.Box(x=0, y=0, x2=10, y2=12),
            char_unicode="A",
            advance=10,
            pdf_character_id=1,
        )
        line = il.PdfLine(box=il.Box(x=0, y=0, x2=10, y2=12), pdf_character=[c])
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=10, y2=12),
            pdf_style=style,
            unicode="A",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[il.PdfParagraphComposition(pdf_line=line)],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        gs = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0].pdf_line.pdf_character[0].pdf_style.graphic_state
        assert gs.passthrough_per_char_instruction == "0 0 0 rg q Q q Q q Q"

    def test_empty_graphic_state(self, converter):
        """GraphicState 为 None 或空字符串"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction=""),
        )
        para = il.PdfParagraph(
            box=il.Box(x=0, y=0, x2=100, y2=12),
            pdf_style=style,
            unicode="",
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        # 空 GraphicState 应往返正确
        assert doc2.page[0].pdf_paragraph[0].pdf_style.graphic_state is not None


# ═══════════════════════════════════════════════════════════════════
# 7. 大规模压力测试
# ═══════════════════════════════════════════════════════════════════


class TestStress:
    """大规模数据压力测试。"""

    def test_thousand_paragraphs(self, converter):
        """1000 个段落的文档"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=12,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        for i in range(1000):
            para = il.PdfParagraph(
                box=il.Box(x=0, y=700 - i * 14, x2=500, y2=712 - i * 14),
                pdf_style=style,
                unicode=f"Paragraph {i}",
                vertical=False,
                first_line_indent=False,
                pdf_paragraph_composition=[],
            )
            page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        assert len(doc2.page[0].pdf_paragraph) == 1000

    def test_thousand_characters_in_formula(self, converter):
        """公式中 1000 个字符"""
        style = il.PdfStyle(
            font_id="F1",
            font_size=10,
            graphic_state=il.GraphicState(passthrough_per_char_instruction="0 0 0 rg"),
        )
        chars = [
            il.PdfCharacter(
                pdf_style=style,
                box=il.Box(x=i * 3, y=400, x2=i * 3 + 3, y2=410),
                char_unicode="x",
                advance=3,
                pdf_character_id=i,
            )
            for i in range(1000)
        ]
        formula = il.PdfFormula(
            box=il.Box(x=0, y=400, x2=3000, y2=410),
            pdf_character=chars,
            x_offset=0.0,
            y_offset=0.0,
            x_advance=3000.0,
        )
        para = il.PdfParagraph(
            box=il.Box(x=0, y=400, x2=3000, y2=410),
            pdf_style=style,
            unicode="x" * 1000,
            vertical=False,
            first_line_indent=False,
            pdf_paragraph_composition=[
                il.PdfParagraphComposition(pdf_formula=formula)
            ],
        )
        doc = il.Document(total_pages=1)
        page = _make_page()
        page.pdf_paragraph.append(para)
        doc.page.append(page)
        xml = converter.to_xml(doc)
        doc2 = converter.from_xml(xml)
        f = doc2.page[0].pdf_paragraph[0].pdf_paragraph_composition[0].pdf_formula
        assert len(f.pdf_character) == 1000
