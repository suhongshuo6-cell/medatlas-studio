import base64
import io
import unittest
import zipfile

from engine import InputError
from import_file import NS, extract_upload


def upload(name, data):
    return extract_upload({"name": name, "data": base64.b64encode(data).decode()})


def document_xml(inner):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as file:
        file.writestr("word/document.xml", f'<w:document xmlns:w="{NS}"><w:body>{inner}</w:body></w:document>')
    return data.getvalue()


class FileImportTests(unittest.TestCase):
    def test_markdown_preserves_fields_and_lists(self):
        text = "# 出行准备\r\n\r\n**正文：**\r\n- 先确认预约。\r\n- 目前不支持周日接待。\r\n**CTA**：请联系服务台。"
        result = upload("guide.MD", text.encode("utf-8-sig"))
        self.assertEqual(result["zh"], {"title": "出行准备", "body": "- 先确认预约。\n- 目前不支持周日接待。", "cta": "请联系服务台。"})

    def test_pure_text_keeps_first_sentence_and_does_not_invent_fields(self):
        text = "周日不接待。\n预约时间以书面确认为准。"
        for codec in ["gb18030", "utf-16"]:
            result = upload("note.txt", text.encode(codec))
            self.assertEqual(result["zh"], {"title": "", "body": text, "cta": ""})

    def test_word_heading_table_and_deleted_text(self):
        xml = ('<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>到访指引</w:t></w:r></w:p>'
               '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>请在周五前</w:t></w:r><w:r><w:t>确认。</w:t></w:r>'
               '<w:del><w:r><w:delText>已删除</w:delText></w:r></w:del></w:p></w:tc></w:tr></w:tbl>')
        result = upload("访客.docx", document_xml(xml))
        self.assertEqual(result["zh"], {"title": "到访指引", "body": "请在周五前确认。", "cta": ""})

    def test_rejects_unsupported_unreadable_and_empty_files(self):
        for name, raw in [("a.pdf", b"%PDF"), ("bad.docx", b"not a zip"), ("empty.txt", b"\n"),
                          ("binary.txt", b"\x00\x01"), ("empty.docx", document_xml("<w:p/>"))]:
            with self.subTest(name=name), self.assertRaises(InputError):
                upload(name, raw)
