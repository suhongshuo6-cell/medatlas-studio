"""Editorial modules prompted by the service evidence supplied for this campaign."""
import re


# Each paragraph answers a different practical question. The headings are also
# translated since copy editors can select either a heading or a sentence for a poster.
MATERIAL = {
    "desk_language": (
        "Can I use English throughout the visit?", "整个就诊过程都能使用英语吗？",
        "It helps to separate two conversations: arranging a visit and speaking with the clinician. If you would like interpreting support in the consulting room, name the language when you ask. Check what is available for that part of the visit before making plans around it.",
        "预约沟通和诊间交流是两件事。如果希望在诊室得到口译支持，咨询时请说清所需语言。先了解诊间能提供哪些支持，再据此安排行程。"),
    "family_language": (
        "Whose questions are we bringing?", "这次带来的是谁的问题？",
        "Before you contact the clinic together, ask your relative which questions they want to raise themselves. If they want help with language during the consultation, ask specifically about that setting. A reply in English about booking answers a different question.",
        "一起联系门诊前，先问家人哪些问题想亲自提出。如果家人希望在诊疗交流中得到语言支持，咨询时请明确说是诊间场景。能用英语回复预约问题，说明的是另一件事。"),
    "letter": (
        "I already have a referral letter. Where should it go?", "已经有转诊信，该交给谁？",
        "A useful first message is short: “My clinic has given me a referral letter. Which team should receive it, and in what format?” Wait for the institution to identify the right route before attaching a document with personal details.",
        "第一条消息可以很简单：“我的门诊医生给了我一封转诊信，请问应交给哪个团队，需要什么格式？”等机构说明接收渠道后，再发送含个人信息的文件。"),
    "letter_partner": (
        "Identify the recipient before transferring the letter", "交接转诊信前先明确接收方",
        "Ask the receiving desk for the intended department and its submission route. Give the referring clinician those instructions together. Acknowledgement that a letter arrived is useful for handover; ask separately whether a visit has been booked.",
        "向接收服务台询问目标科室和递交渠道，把两项信息一起交给转诊医生。文件送达回执可以用于交接，是否已经约诊则需另行确认。"),
    "date": (
        "Which message confirms my appointment?", "哪一条回复代表预约已确认？",
        "Read the words around a proposed date. “Would Tuesday work for you?” calls for a reply. Once the desk confirms a slot, check the local date, time and place to report. Those details are worth sharing with anyone who will accompany you.",
        "留意拟约日期前后的措辞。“周二方便吗？”是在等你答复。服务台确认时段后，核对当地日期、时间和报到地点，并把这些信息告诉陪同者。"),
    "family_date": (
        "Give your companion the confirmed details", "把已确认的就诊安排交给陪同者",
        "If one person is handling transport and another is speaking to the clinic, agree who will pass on the final appointment message. Read the clinic location and local time back to each other. This avoids two people working from different versions of the plan.",
        "如果一人负责交通，另一人负责联系门诊，先约定由谁转达最终的预约消息。互相复述就诊地点和当地时间，避免两个人手里的安排不一致。"),
    "checklist": (
        "Turn the clinic’s checklist into your own", "把门诊清单核对成自己的准备单",
        "When you receive a preparation list, mark the items you already have and flag any unfamiliar names. For example, if an item mentions an earlier report, quote that line in your reply and ask which visit or document it refers to.",
        "取得准备清单后，标出手头已有的项目，圈出看不懂的名称。例如某一项提到既往报告，可以在回复中引用原句，问清指的是哪一次就诊或哪一份文件。"),
    "second_opinion": (
        "What is the question for the second opinion?", "这次第二诊疗意见最希望回答什么问题？",
        "Start with the question the referring clinician wants the specialist to consider. Put it in a sentence that can travel with the file. If the patient has a separate question, list it in their own words so the receiving team can see both perspectives.",
        "先写清转诊医生希望专科医生考虑的核心问题，用一句能随资料一起交接的话表达。如果患者还有自己的问题，另用其原话列出，让接收团队了解双方关注的重点。"),
    "second_patient": (
        "Give the consultation a clear starting point", "给专科会诊一个清晰的起点",
        "What do you hope the second opinion will clarify? Write that question in your own words and take it to the referring clinician. A question about the meaning of an existing report can be written separately from a question about the next appointment.",
        "希望第二诊疗意见帮你弄清什么？用自己的话记录，再与转诊医生沟通。对现有报告含义的疑问，可以跟下一次如何约诊的问题分开写。"),
    "report_index": (
        "Keep a dated index of reports", "给已有报告做一份带日期的索引",
        "For each report already available, note its date, the issuing facility and the type of report. Keep the original wording for the facility name. If two documents have similar names, those details help the coordinator identify which one is being discussed.",
        "为手头已有的每份报告记下日期、出具机构和报告类型。保留机构名称的原始写法。两份文件名称相近时，这些信息能帮助协调员辨别讨论的是哪一份。"),
    "privacy": (
        "Agree on a private route for records", "先确认医疗资料的私密递交渠道",
        "Keep personal reports out of public comment threads. In the first enquiry, ask the coordinator which submission route to use and who will receive the file. A short list of document types can help frame that conversation without exposing their contents.",
        "不要在公开评论中发送个人报告。首次咨询时问清采用什么递交渠道、由谁接收。先列出文件类型，就能在不公开报告内容的情况下说明来意。"),
    "receipt": (
        "What did the receiving team actually confirm?", "接收方的回执具体确认了什么？",
        "When you update the patient, distinguish the item received from the decision still pending. A handover note can say “documents received; appointment awaiting confirmation” when that matches the reply. Record who will check back and which question remains open.",
        "向患者更新进展时，分清对方收到了什么、还有什么决定未作出。若与实际回复一致，可在交接记录中写“资料已收，预约待确认”，并记下由谁跟进、还需回答什么问题。"),
}

MATCH = {
    "language": r"(?:in English|English[- ]speaking|英语|英文).{0,32}(?:预约|booking|desk)|(?:预约|booking|desk).{0,65}(?:English|英语)",
    "letter": r"referral letter|转诊信",
    "date": r"appointment (?:times?|slots?) (?:are|must|need)|预约时间.{0,18}确认|confirm(?:s|ed)? (?:the |an? )?appointment",
    "checklist": r"preparation checklist|准备清单|就诊清单",
    "second": r"second (?:medical )?opinion|第二诊疗意见|第二意见",
    "index": r"pathology|imaging reports?|病理|影像报告",
    "private": r"private (?:submission|transfer|channel|route)|(?:transferr?ed?|submit(?:ted)?).{0,24}privately|secure (?:submission|route|channel)|私密.{0,8}(?:递交|提交|渠道)|安全递交",
    "receipt": r"acknowledg|outstanding items|不代表.{0,12}预约|待补材料",
}

# A targeted note takes priority over generic advice. Each returned paragraph is
# conditional on at least one actual fact in the brief, including custom topics.
def evidence_sections(style, facts):
    evidence = "\n".join(f.get("en", "") + " " + f.get("zh", "") for f in facts)
    topics = {key for key, pattern in MATCH.items() if re.search(pattern, evidence, re.I)}
    by_topic = {
        "second": "second_opinion" if style == "referral" else "second_patient",
        "index": "report_index", "private": "privacy", "receipt": "receipt",
        "language": "family_language" if style == "family" else "desk_language",
        "letter": "letter_partner" if style == "referral" else "letter",
        "date": "family_date" if style == "family" else "date", "checklist": "checklist",
    }
    priority = {
        "patient_guide": ("second", "language", "index", "letter", "checklist", "date", "private", "receipt"),
        "appointment": ("date", "receipt", "letter", "private", "index", "language", "second", "checklist"),
        "faq": ("second", "language", "date", "letter", "receipt", "index", "private", "checklist"),
        "family": ("language", "second", "date", "index", "checklist", "private", "letter", "receipt"),
        "referral": ("second", "letter", "index", "receipt", "private", "date", "checklist", "language"),
        "checklist": ("index", "checklist", "letter", "private", "date", "second", "language", "receipt"),
    }
    return [MATERIAL[by_topic[key]] for key in priority.get(style, priority["patient_guide"]) if key in topics]


_SECTION_TOPIC = {
    "desk_language": "language", "family_language": "language",
    "letter": "letter", "letter_partner": "letter", "date": "date", "family_date": "date",
    "checklist": "checklist", "second_opinion": "second", "second_patient": "second",
    "report_index": "index", "privacy": "private", "receipt": "receipt",
}
_HEADING_TOPIC = {MATERIAL[k][0]:topic for k, topic in _SECTION_TOPIC.items()}


def weave_evidence(body, style, facts, render_fact):
    """Place the source sentence beside the reader question it answers."""
    if style not in {"patient_guide", "family", "referral", "appointment"}:
        return body
    paragraphs = body.split("\n\n")
    sentences = {render_fact(f): f for f in facts}
    # Identify the original fact list by its complete set of lines, irrespective
    # of opening length or the marker used for the selected platform.
    for index, para in enumerate(paragraphs):
        if not para.strip():
            continue
        label, *lines = para.splitlines()
        if lines and all(line.lstrip("•– ") in sentences for line in lines):
            break
    else:
        return body
    remaining = list(lines)
    for i in range(index+1, len(paragraphs)):
        heading, separator, text = paragraphs[i].partition("\n")
        topic = _HEADING_TOPIC.get(heading)
        if not topic or not separator:
            continue
        for line in remaining:
            phrase = line.lstrip("•– ")
            fact = sentences[phrase]
            if re.search(MATCH[topic], fact.get("en", "")+" "+fact.get("zh", ""), re.I):
                paragraphs[i] = "\n".join((heading, phrase, text))
                remaining.remove(line)
                break
    if len(remaining) == len(lines):
        return body
    # The remainder is useful as a small service note after the worked examples.
    paragraphs.pop(index)
    if remaining:
        paragraphs.append("\n".join((label, *remaining)))
    return "\n\n".join(paragraphs)
