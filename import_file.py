"""Read an uploaded Chinese manuscript in memory, retaining its editorial fields."""
import base64
import binascii
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import PurePosixPath

from engine import InputError


MAX_BYTES = 5 * 1024 * 1024
MAX_XML = 12 * 1024 * 1024
NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
STRICT_NS = "http://purl.oclc.org/ooxml/wordprocessingml/main"
FIELDS = {"标题": "title", "题目": "title", "主标题": "title", "正文": "body",
          "内容": "body", "文案正文": "body", "行动引导": "cta", "行动号召": "cta",
          "行动呼吁": "cta", "cta": "cta"}
LABEL = re.compile(r"^(" + "|".join(FIELDS) + r")(?:\s*[:：]\s*(.*)|\s*)$", re.I)


def decode_text(data):
    codecs = ["utf-16"] if data.startswith((b"\xff\xfe", b"\xfe\xff")) else ["utf-8-sig", "gb18030"]
    for codec in codecs:
        try:
            value = data.decode(codec)
        except UnicodeError:
            continue
        if not re.search(r"[\x00-\x08\x0b\x0e-\x1f]", value):
            return value
    raise InputError("无法读取文本编码。请另存为 UTF-8 文本后导入。")


def docx_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            member = archive.getinfo("word/document.xml")
            if member.file_size > MAX_XML:
                raise InputError("Word 正文过大，请拆分为较短稿件。", 413)
            xml = archive.read(member)
    except (KeyError, zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError):
        raise InputError("无法读取 Word 正文。请上传未加密的 .docx 文件。") from None
    # Word XML does not require a DTD. Reject entity declarations before parsing.
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", xml.replace(b"\x00", b""), re.I):
        raise InputError("文档格式不受支持，请将正文另存为普通 .docx 或文本。")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise InputError("Word 正文格式无效，请重新另存为 .docx。") from None
    ns = next((n for n in (NS, STRICT_NS) if root.tag == f"{{{n}}}document"), None)
    body = root.find(f"{{{ns}}}body") if ns else None
    if body is None:
        raise InputError("此文件没有可读取的 Word 正文。")

    lines = []
    skipped = set()
    def walk(node, parts=None):
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"drawing", "pict", "object", "altChunk", "txbxContent"}:
            skipped.add(tag)
            return
        if tag in {"del", "moveFrom"}:
            return
        if tag == "p":
            words = []
            for child in node:
                walk(child, words)
            content = "".join(words)
            style = node.find(f"{{{ns}}}pPr/{{{ns}}}pStyle")
            if not any(lines) and style is not None:
                style_name = style.get(f"{{{ns}}}val", "").replace(" ", "").lower()
                if style_name in {"title", "heading1", "标题", "标题1"} and content.strip():
                    content = "# " + content
            lines.append(content)
        elif parts is not None and tag in {"t", "tab", "br", "cr", "noBreakHyphen"}:
            parts.append({"t": node.text or "", "tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "‑"}[tag])
        else:
            for child in node:
                walk(child, parts)
    try:
        walk(body)
    except RecursionError:
        raise InputError("Word 正文结构过于复杂，请另存为文本。") from None
    warnings = ["已提取正文和表格中的文字。图片、图形或嵌入对象中的文案请手动补入。"] if skipped else []
    return "\n".join(lines), warnings


def split_copy(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").strip().splitlines()
    if not lines:
        raise InputError("文件里没有可翻译的文字。")
    sections = {key: [] for key in ("title", "body", "cta")}
    current = "body"
    labeled = False
    for line in lines:
        plain = re.sub(r"^#{1,6}\s+", "", line.strip())
        # Recognize Markdown emphasis enclosing a label, e.g. **标题：**.
        plain = re.sub(r"^\*\*([^*]{1,10})\*\*", r"\1", plain)
        match = LABEL.fullmatch(plain)
        if match:
            current = FIELDS[match[1].lower()]
            if match[2]:
                sections[current].append(match[2])
            labeled = True
        else:
            sections[current].append(line)
    if not labeled:
        # Only promote an explicit Markdown heading. A short first sentence
        # is often a qualification which must remain part of the body.
        rest = "\n".join(lines[1:]).strip()
        if rest and (heading := re.match(r"^#{1,6}\s+(.+)$", lines[0])):
            sections["title"], sections["body"] = [heading[1]], [rest]
    elif not sections["title"] and sections["body"]:
        first = next((i for i,v in enumerate(sections["body"]) if v.strip()), None)
        if first is not None and (heading := re.match(r"^#{1,6}\s+(.+)$", sections["body"][first])):
            if any(v.strip() for v in sections["body"][first+1:]):
                sections["title"] = [heading[1]]
                sections["body"].pop(first)
    return {k: "\n".join(v).strip() for k,v in sections.items()}


def extract_upload(payload):
    name, encoded = payload.get("name"), payload.get("data")
    if not isinstance(name, str) or not isinstance(encoded, str):
        raise InputError("请选择要导入的文案文件。")
    name = PurePosixPath(name.replace("\\", "/")).name.strip()
    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in {".txt", ".md", ".docx"}:
        raise InputError("支持 .txt、.md 和 .docx 文案。")
    if len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
        raise InputError("文件超过 5 MiB，请拆分稿件后再导入。", 413)
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise InputError("文件传输不完整，请重新选择文件。") from None
    if len(raw) > MAX_BYTES:
        raise InputError("文件超过 5 MiB，请拆分稿件后再导入。", 413)
    text, warnings = docx_text(raw) if suffix == ".docx" else (decode_text(raw), [])
    zh = split_copy(text)
    if not zh["body"]:
        warnings.append("未识别到正文，请在转译前补充或调整字段。")
    return {"sourceName": name, "zh": zh, "warnings": warnings}
