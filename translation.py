"""Local, literal translation with exact bilingual source reuse and structural checks."""
from collections import Counter
import re
import subprocess
import unicodedata

from engine import CJK, InputError, PRIVATE, english_fact, field
from ondevice import adapter

TRANSLATION_VERSION = 3
PARTS = ("title", "body", "cta")
LIMITS = {"title": 300, "body": 7500, "cta": 600}
ZH_LIMITS = {"title": 250, "body": 3500, "cta": 450}
PREFIX = re.compile(r"^(\s*(?:(?:[•●–—*-]|\d+[.)、])\s*)?)(.*?)(\s*)$")
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
NUMERALS = "零〇一二两三四五六七八九十百千万"
CN_MEASURE = re.compile(rf"([{NUMERALS}]+)(?=\s*(?:个?工作日|个?小时|个?月|分钟|周|天|日内|岁|人|次|点钟))")
NEG = {"zh": re.compile(r"不(?:是|再|能|可|应|必|会|需|得|接受|提供|代表|等于|要|用|含|包括|确定|保证)|无需|无须|尚未|未(?:经|能|获|收到|确认|提供)|请勿|禁止|仅供|不能|不可|没有"),
       "en": re.compile(r"\b(?:no|not|never|without|cannot|avoid|unconfirmed|unavailable|unnecessary|pending|prohibited|only)\b|n['’]t\b", re.I)}
TERMS = [
    (r"预约", r"appoint|book|reserv|schedul"),
    (r"确认", r"confirm|verif|check|acknowledg"),
    (r"护照", r"passport"),
    (r"病历", r"medical (?:record|histor|file)|patient record|health record"),
    (r"签证", r"visa"),
    (r"工作日", r"business day|working day|weekday"),
    (r"小时", r"hour|\bhrs?\b"),
    (r"分钟", r"minute|\bmins?\b"),
]
URLS = re.compile(r"https?://[^\s<>，。；！？）]+", re.I)


def plain_copy(draft):
    return {key: draft[key] for key in PARTS}


def chinese_copy(raw):
    if not isinstance(raw, dict):
        raise InputError("请填写中文原稿。")
    result = {k: field(raw.get(k, ""), "中文" + {"title":"标题","body":"正文","cta":"行动号召"}[k],
                       ZH_LIMITS[k], required=k == "body") for k in PARTS}
    if not CJK.search(result["body"]):
        raise InputError("正文需要包含中文原文。")
    if PRIVATE.search("\n".join(result.values())):
        raise InputError("中文原稿含可识别的个人就诊资料，请删除后重试。")
    return result


def numeric_form(text):
    text = unicodedata.normalize("NFKC", text)
    digits = {ch: value for value, chars in enumerate(("零〇","一","二两","三","四","五","六","七","八","九")) for ch in chars}
    def convert(found):
        total, current = 0, 0
        for ch in found[0]:
            if ch in digits:
                current = current * 10 + digits[ch]
            else:
                scale = {"十": 10, "百":100, "千":1000, "万":10000}[ch]
                if scale == 10000:
                    total, current = (total + current or 1) * scale, 0
                else:
                    total, current = total + (current or 1) * scale, 0
        return str(total + current)
    ordinals = {"first": "1", "second": "2", "third": "3", "fourth": "4", "fifth": "5",
                "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
    # "one can", "confirm first", "a second opinion" have no count counterpart.
    measures = r"(?:(?:clinic|medical|hospital|outpatient|in-person|overseas|international|specialist|oncology|care) +){0,3}(?:appointments?|visits?)|trips?|times?|(?:business |working )?days?|weeks?|months?|hours?|minutes?|people|persons?|patients?|years?"
    text = re.sub(r"\b(?:" + "|".join(ordinals) + r")\b(?=[ -]+(?:" + measures + r")\b)",
                  lambda m: ordinals[m[0].lower()], text, flags=re.I)
    text = re.sub(r"首次|初次|首访|初诊|首诊", "1次", text)
    return CN_MEASURE.sub(convert, text)


def segment_text(text):
    # Translate sentences independently to retain the exact correspondence for source cards.
    return [s for s in re.split(r"(?<=[。！？；])|(?<=[.!?;])(?=\s+[A-Z])", text) if s.strip()]


# Extract the recipient only when a communication verb explicitly takes one.
# Possessives in the rest of a sentence (e.g. "your trip") are not recipients.
EN_COMM = r"(?:ask|contact|call|tell|notify|inform|email|message|phone|consult|reach out to|speak (?:to|with)|talk (?:to|with)|reply to|respond to|get in touch with|let)"
ZH_COMM = r"(?:询问|问|咨询|联系|联络|致电|告知|告诉|通知|回复|回覆|沟通|交流|了解|确认|发邮件|发送|打电话|留言|写信)"
ADDRESSEES = {
    "us": (r"(?:us|our (?:team|staff|desk|office|coordinators?))", r"(?:我们(?:的(?:团队|服务台|工作人员))?|我方|本院|院方|本机构)"),
    "you": (r"you", r"(?:您|你们|你)"),
}


def communication_recipients(text, lang):
    roles = set()
    for role, (english, chinese) in ADDRESSEES.items():
        if lang == "en":
            pattern = r"\b" + EN_COMM + r"\s+" + english + r"\b"
        else:
            # "联系您" and "向您咨询" put the same recipient on opposite sides of the verb.
            pattern = (ZH_COMM + chinese + r"(?!的)|" + r"(?:向|与|跟|同|给|和)" + chinese +
                       r"(?:进行|取得|进一步|来电|直接|主动|联系并|详细|提出问题|提出)?"
                       + r"(?:" + ZH_COMM + r"|提问|取得联系|取得联络|提个问题)")
        if re.search(pattern, text, re.I):
            roles.add(role)
    return roles


def _quality(src, translated, direction, brief):
    if not translated.strip() or re.match(r"(?:术语|词汇表|翻译要求|Glossary)\s*[:：]",translated,re.I):
        return False
    target_zh = direction == "en-zh"
    if target_zh and not CJK.search(translated) or not target_zh and CJK.search(translated):
        return False
    a, b = (translated, src) if target_zh else (src, translated)
    en_roles = communication_recipients(b, "en")
    zh_roles = communication_recipients(a, "zh")
    if en_roles != zh_roles and (en_roles if target_zh else zh_roles):
        return False
    if re.search(r"\bonce\b", b, re.I) and re.search(r"\bconfirm", b, re.I) and not re.search("确认后|确认之后|一旦|一经确认|确认时|确认了.{0,7}(?:后|就)|确认.{0,4}后", a):
        return False
    if Counter(NUMBER.findall(numeric_form(a))) != Counter(NUMBER.findall(numeric_form(b))):
        return False
    for zhday, enday in zip("一二三四五六日", ("mon","tue","wed","thu","fri","sat","sun")):
        weekday_a = re.search(r"(?:周|星期|礼拜)" + ("[日天]" if zhday == "日" else zhday), a)
        weekday_b = re.search(r"\b" + enday + r"(?:day|sday|nesday|rsday|urday)?s?\b", b, re.I)
        if bool(weekday_a) != bool(weekday_b):
            return False
    if re.search(r"\bat (?:least|most)\b", b, re.I) and not re.search("至少|最少|最多|至多|不少于|不超过|不低于", a):
        return False
    if sorted(URLS.findall(src)) != sorted(URLS.findall(translated)):
        return False
    if NEG["zh"].search(a) and not NEG["en"].search(b):
        return False
    if re.search(r"\b(?:not|never|cannot|without)\b|n['’]t\b", b, re.I) and not re.search(r"不|未|勿|无|免|避|禁止|只有|仅", a):
        return False
    for zhterm, en in TERMS:
        if re.search(zhterm, a) and not re.search(en, b, re.I):
            return False
    if re.search(r"\bappointment", b, re.I) and not re.search("预约|挂号|就诊时间|约诊|会诊|约见", a):
        return False
    if re.search(r"\bconfirm", b, re.I) and not re.search("确认|核实|核对|确定|证实", a):
        return False
    name_src, name_dst = (brief["institutionEn"], brief["institution"]) if target_zh else (brief["institution"], brief["institutionEn"])
    if name_src.casefold() in src.casefold() and name_dst.casefold() not in translated.casefold():
        return False
    return True


def _model_segment(source, direction, brief):
    if not adapter.available():
        raise InputError("本机翻译模型未安装。请先安装工作台的本机模型。", 503)
    if len(source) > 1200:
        raise InputError("单句过长。请按句号或换行拆分后再译。")
    phrases = [
        ("预约时间", "appointment time"), ("预约", "appointment"), ("预约", "booking"), ("出行前", "before travelling"),
        ("首次", "first"), ("之前", "before"), ("确认", "confirm"), ("工作日", "working days"), ("病历", "medical records"),
        ("国际服务台", "international desk"), ("服务台", "service desk"),
        ("就诊", "medical visit"), ("英语", "English"), ("英文", "English"),
        ("咨询", "enquiry"), ("护照", "passport"), ("清单", "checklist"),
        ("不要", "do not"), ("不提供", "does not provide"),
        ("向我们咨询", "ask us"), ("联系我们", "contact us"), ("联系我们的团队", "contact our team"),
        ("告诉我们", "tell us"), ("联系您", "contact you"), ("一旦", "once"),
    ]
    all_terms = [(brief["institution"],brief["institutionEn"]), *phrases]
    hints = [z + " = " + e for z,e in all_terms if (z in source if direction == "zh-en" else e.casefold() in source.casefold())]
    raw = source.replace("<|", "‹|").replace("|>", "|›")
    task = ("请将最后一行英文准确翻译为简体中文。只输出一句中文译文。数字使用阿拉伯数字，保留每项原意，不要改写。"
            if direction == "en-zh" else
            "Translate the final Chinese text into English, faithfully and literally. Give only the translated text. Preserve every fact, number, timing and negation.")
    recipients = communication_recipients(raw,"en" if direction == "en-zh" else "zh")
    if recipients:
        roles = "、".join("机构（我们）" if r == "us" else "读者（您）" for r in sorted(recipients))
        task += (" 本句中被咨询、告知或联系的对象是" + roles + "。保留这个对象和称谓，勿调换主客。"
                 if direction == "en-zh" else
                 " Preserve who is asking and who is being asked. The recipient of the communication is "
                 + ", ".join(sorted(recipients)) + ".")
    # On a second attempt, preserve an explicit, unambiguous subject/object slot
    # as a target-language prefix; the model translates the remainder normally.
    prefix = ""
    if direction == "en-zh":
        anchors = [
            (r"^(?:please )?ask us (?:about|how|when|where|whether)\b", "请向我们咨询"),
            (r"^(?:please )?contact us\b", "请联系我们"),
            (r"^(?:please )?tell us\b", "请告诉我们"),
            (r"^(?:please )?notify us\b", "请通知我们"),
            (r"^(?:please )?contact our team\b", "请联系我们的团队"),
        ]
        for pattern, anchor in anchors:
            if re.search(pattern, source, re.I):
                prefix = anchor
                break
        if re.search(r"\bonce your appointment is confirmed\b", source, re.I):
            prefix = "您的预约一经确认，"
    prompt = ("<|im_start|>system\nYou are a professional translator. 你是一位专业翻译。"
              "<|im_end|>\n<|im_start|>user\n" + task + ("\nGlossary / 术语：" + "; ".join(hints) if hints else "")
              + "\n" + raw + "<|im_end|>\n<|im_start|>assistant\n")
    with adapter._lock:
        for seed in (19, 61, 109):
            anchor = prefix if seed != 19 else ""
            args = [str(adapter.RUNTIME), "-m", str(adapter.MODEL), "-p", prompt + anchor, "-n", "850", "-c", "4096",
                    "--no-conversation", "--no-display-prompt", "--no-warmup", "--simple-io", "--color", "off",
                    "--no-escape", "--temp", "0.15" if seed != 109 else "0.45", "--seed", str(seed),
                    "--log-verbosity", "1"]
            try:
                response = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=80, check=True)
                result = response.stdout.strip().removesuffix("[end of text]").strip().strip('"“”')
                if anchor and not result.startswith(anchor):
                    result = anchor + result
                if "\n" in result:
                    continue
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            except (OSError, subprocess.SubprocessError) as exc:
                raise InputError("本机翻译运行失败，请检查模型和可用内存。", 502) from exc
            if direction == "zh-en" and re.search(r"提前\s*\d+\s*(?:天|小时|分钟|周)", source) and not re.search("至少|最少|不少于", source):
                result = re.sub(r"\bat least (?=\d+\s+(?:days?|hours?|minutes?|weeks?)\b)", "", result, flags=re.I)
            if direction == "zh-en" and "就诊" in source and "治疗" not in source:
                result = re.sub(r"for medical treatment\b", "for a medical visit", result, flags=re.I)
            if _quality(source, result, direction, brief):
                return result
    raise InputError("本机译文未通过数字、专名、否定、称谓或术语检查，请拆短原句后重新预览：" + source[:75], 422)


def editorial_memory(brief, facts=()):
    """Verified translations of recurring public frames and CTA text in the demo."""
    from engine import MARKETS, GOALS
    import editorial
    institution, chinese = brief["institutionEn"], brief["institution"]
    market = MARKETS[brief["market"]]
    place = "新加坡" if brief["market"] == "SG" else "美国"
    return {
        **editorial.translation_memory(brief, facts),
        f"For teams in {market} helping visitors plan care in China, these service details from {institution} may help frame an initial conversation.":
            f"{chinese}整理的这些服务信息，供{place}协助来华就诊的团队在首次沟通时参考。",
        f"If you’re helping a friend or family member plan a visit from {market}, here’s what {institution} shares before you make arrangements.":
            f"如果您在帮助亲友安排从{place}来访，做安排前可以先阅读{chinese}提供的这些说明。",
        "What should you know before your first visit to China?": "第一次来中国之前，需要了解哪些事？",
        "How can coordinators assist international patients planning their first visit to China?":
            "协调人员可以如何为计划首次来华就诊的国际患者提供帮助？",
        "How can you help a friend or family member prepare for their first visit to China?":
            "如何帮助亲友为首次来华做好准备？",
        f"For teams in {market} supporting international care, {institution} offers these service details to guide initial consultations.":
            f"{chinese}整理了这些服务信息，供{place}协助国际就诊的团队在初次咨询时参考。",
        f"If you're planning a visit from {market}, {institution} suggests these tips before making arrangements.":
            f"如果您计划从{place}来访，{chinese}建议您在安排行程前参考以下提示。",
        f"Save these notes from {institution} if you're travelling from {market}.":
            f"如果您将从{place}出发，可以收藏{chinese}整理的这些提示。",
        f"Save these notes from {institution} if you're traveling from {market}.":
            f"如果您将从{place}出发，可以收藏{chinese}整理的这些提示。",
        f"{institution} · For readers in {market}": f"{chinese} · 致{place}读者",
        f"For readers in {market}": f"致{place}读者",
        "Save these notes, then use the institution’s official contact channel to ask about booking.":
            "收藏这些提示，再通过机构的官方联系方式咨询预约事宜。",
        "Helping someone plan a visit? Use the institution’s official contact channel to ask about the appointment process.":
            "正在帮别人安排就诊？您可以通过机构的官方联系方式了解预约流程。",
        "Have a booking question? Use the institution’s official contact channel before making travel plans.":
            "想了解预约事宜？建议在安排行程前通过机构的官方渠道咨询。",
        GOALS["引导查看就诊指南"][0]: "您可以向国际服务台询问在哪里能找到来访指南。",
        GOALS["引导机构转介咨询"][0]: "医疗合作伙伴可以向国际服务台了解转介流程。",
        "For your next visitor briefing, ask the international desk where to find its visitor guide.":
            "为下一次来访说明做准备时，可以向国际服务台询问在哪里能找到来访指南。",
        "If you coordinate referrals, contact the institution through an official channel to ask about its process.":
            "如果您负责转介协调，请通过机构的官方渠道了解转介流程。",
    }


def translate_copy(src, direction, brief, facts=(), previous=None, frame_pairs=None):
    a, b = ("en", "zh") if direction == "en-zh" else ("zh", "en")
    lookup = {brief["institution"]: brief["institutionEn"]} if a == "zh" else {brief["institutionEn"]: brief["institution"]}
    if a == "en":
        for en, zh in editorial_memory(brief, facts).items():
            lookup[en] = lookup[en.replace("’", "'")] = lookup[en.replace("'", "’")] = zh
    if a == "en" and frame_pairs:
        lookup.update(frame_pairs)
    for fact in facts:
        en = english_fact(fact, brief["market"])
        if a == "en":
            lookup[en] = lookup[fact["en"]] = fact["zh"]
        else:
            lookup[fact["zh"]] = en
    # Reuse already reviewed wording and preserve source lines on a partial edit.
    if previous:
        for key in PARTS:
            old_a, old_b = previous[a][key], previous[b][key]
            if old_a and old_b:
                lookup[old_a] = old_b
            lines_a, lines_b = old_a.splitlines(), old_b.splitlines()
            if len(lines_a) == len(lines_b):
                for left, right in zip(lines_a, lines_b):
                    if left.strip() and right.strip():
                        lookup[left] = right

    pairs = []
    def line_translation(line, key):
        if not line.strip():
            return line
        if line in lookup:
            translated = lookup[line]
            if key == "body":
                pairs.append((line, translated))
            return translated
        prefix, content, suffix = PREFIX.fullmatch(line).groups()
        output = []
        for piece in segment_text(content):
            piece = piece.strip()
            if piece in lookup:
                converted = lookup[piece]
            elif (direction == "zh-en" and not CJK.search(piece)) or not re.search(r"[a-zA-Z\u3400-\u9fff]", piece):
                converted = piece
            else:
                converted = _model_segment(piece, direction, brief)
                lookup[piece] = converted
            output.append(converted)
            if key == "body":
                pairs.append((piece, converted))
        return prefix + (" " if direction == "zh-en" else "").join(output) + suffix
    result = {}
    for key in PARTS:
        text = src[key]
        if previous and text == previous[a][key]:
            result[key] = previous[b][key]
            continue
        # An omitted heading or CTA stays omitted.
        lines = [line_translation(line, key) for line in text.split("\n")]
        result[key] = "\n".join(lines)
        if len(result[key]) > (LIMITS if direction == "zh-en" else ZH_LIMITS)[key]:
            raise InputError("译文超出当前稿件字段长度，请将原文分段缩短。", 422)
    return result, pairs


def verify_editorial_frame(frame, bank, brief, facts):
    """Test free model framing during generation and retain the exact bilingual result."""
    memory = editorial_memory(brief, facts)
    cache = {}
    source = {}
    for key, group in (("title","titles"),("intro","intros")):
        text = frame[key]
        known = dict(bank[group])
        zh = known.get(text) or memory.get(text)
        source[key] = "reviewed" if zh else "generated"
        if not zh:
            try:
                # These are single, newly generated editorial sentences.
                zh = _model_segment(text,"en-zh",brief)
                if key == "title":
                    if bank["required"] == "first_visit":
                        medically_framed = re.search(r"就诊|就医|门诊|医院|医疗|诊疗|看病|看诊|医生|预约",zh)
                        literal = re.search(r"诊所访问|访问.{0,3}诊所|预约中国|中国(?:的)?(?:第一次|首次)诊所|中国诊所",zh)
                        if not medically_framed or literal:
                            zh = None
                    if zh and bank["required"] == "second_opinion" and not re.search(r"第二.{0,5}(?:意见|诊断)|二次.{0,5}(?:意见|诊断)|二诊",zh):
                        zh = None
            except InputError:
                zh = None
        if not zh:
            text,zh = bank[group][0]
            frame[key] = text
            source[key] = "reviewed"
        cache[text] = zh
    return cache, source


def select_draft(run, payload, check_version=True):
    channel = payload.get("channel")
    draft = next((d for d in run["drafts"] if d["channel"] == channel), None)
    if not draft:
        raise InputError("未找到所选渠道的文案。", 404)
    if check_version and (type(payload.get("version")) is not int or payload["version"] != draft["version"]):
        raise InputError("文案版本已变化。请重新打开当前稿件。", 409)
    return draft


def bilingual_result(run, draft, en, zh, source):
    return {"runId": run["runId"], "channel": draft["channel"], "version": draft["version"], "translatorVersion":TRANSLATION_VERSION,
            "en": en, "zh": zh, "source": source}


def current_pair(pair):
    return bool(pair) and (pair["source"] != "translation" or pair.get("translatorVersion") == TRANSLATION_VERSION)


def translated_read(run, payload):
    d = select_draft(run, payload)
    en = plain_copy(d)
    saved = d.get("bilingual")
    if current_pair(saved) and saved["en"] == en:
        return {**saved, "version": d["version"]}
    previous = [pair for pair in d.get("bilingualHistory", []) if current_pair(pair)]
    zh, _ = translate_copy(en, "en-zh", run["brief"], run["facts"], previous[-1] if previous else None, d.get("frameTranslations"))
    return bilingual_result(run, d, en, zh, "translation")


def make_preview(run, payload):
    from engine import check_draft
    d = select_draft(run, payload)
    zh = chinese_copy(payload.get("zh"))
    if run["mode"] != "translation" and (not zh["title"] or not zh["cta"]):
        raise InputError("这份生成稿需要保留标题和行动号召。")
    previous = d.get("bilingual") if current_pair(d.get("bilingual")) else None
    en, pairs = translate_copy(zh, "zh-en", run["brief"], run["facts"], previous)
    facts = run["facts"]
    if run["mode"] == "translation" and (not previous or zh["body"] != previous["zh"]["body"]):
        revision = d["version"] + 1
        facts = author_facts(pairs, f"中文编辑修订 v{revision}", f"V{revision}S", facts)
    candidate = check_draft({**d, **en, "sourceZh": zh}, facts, run["brief"]["market"])
    result = {**bilingual_result(run, d, en, zh, "editor"), "findings": candidate["findings"]}
    if run["mode"] == "translation":
        result["facts"] = facts
    return result


def apply_preview(run, payload, prepared):
    from engine import check_draft, utcnow
    d = select_draft(run, payload)
    if prepared["version"] != d["version"] or prepared["channel"] != d["channel"] or prepared["runId"] != run["runId"]:
        raise InputError("翻译预览与当前稿件版本不符，请重新翻译。", 409)
    if d.get("bilingual"):
        d.setdefault("bilingualHistory", []).append(d["bilingual"])
    if run["mode"] == "translation" and run["facts"] != prepared["facts"]:
        run.setdefault("sourceVersions", []).append({"version": d["version"], "facts": run["facts"]})
        run["facts"] = prepared["facts"]
    d.update(prepared["en"], sourceZh=prepared["zh"], version=d["version"] + 1, status="pending", review=None)
    d["bilingual"] = bilingual_result(run, d, prepared["en"], prepared["zh"], "editor")
    d["contentId"] = f"{run['runId'][:12]}-{d['channel']}-v{d['version']}"
    d.update(check_draft(d, run["facts"], run["brief"]["market"]))
    run.setdefault("history", []).append({"channel": d["channel"], "version": d["version"], "action":"translation",
                                         "at":utcnow(), "reviewer":"", "note":"保存中文修订及对应英文译文"})
    return run


def author_facts(pairs, source_name, prefix="S", previous=()):
    existing = {(f["zh"], f["en"]): f for f in previous}
    found = {}
    for left, right in pairs:
        pair = (left, right)
        if pair not in found:
            found[pair] = existing.get(pair) or {"id": f"{prefix}{len(found)+1:02}", "zh": left,
                                                "en": right, "source": source_name + " · 编辑提交", "kind":"editor"}
    return list(found.values())


def imported_run(payload):
    import uuid
    from engine import CHANNELS, check_draft, utcnow, validate_brief
    brief = validate_brief(payload)
    channel = payload.get("channel")
    if not isinstance(channel, str) or channel not in CHANNELS:
        raise InputError("请选择一个导入渠道。")
    name = field(payload.get("sourceName", ""), "原稿来源名", 200, required=False) or "编辑录入的中文文案"
    zh = chinese_copy(payload.get("zh"))
    en, pairs = translate_copy(zh, "zh-en", brief)
    facts = author_facts(pairs, name)
    now, key = utcnow(), uuid.uuid4().hex
    run = {"runId": key, "createdAt": now, "brief": brief, "facts": facts, "channels":[channel], "mode":"translation",
           "importedSource":{"name":name,"zh":zh,"at":now},
           "steps":[{"name":"载入中文原稿","detail":name},{"name":"逐句中译英","detail":f"{len(facts)} 条正文中英对照依据"},
                    {"name":"双语风险检查","detail":"筛查中英文表述，交由人工核对原文、译文与来源。"}]}
    draft = {**en, "channel":channel, "version":1,"contentId":f"{key[:12]}-{channel}-v1","status":"pending",
             "review":None,"sourceZh":zh}
    draft["bilingual"] = bilingual_result(run,draft,en,zh,"import")
    run["drafts"] = [check_draft(draft,facts,brief["market"])]
    return run
