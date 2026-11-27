"""Bilingual editorial material: reader questions and preparation tools, never invented institutional services."""
from collections import OrderedDict
import re

import domain_sections
from domain_sections import evidence_sections


def options(items, keys):
    return [dict(zip(keys, item)) for item in items]


COPY_STYLES = options([
    ("patient_guide", "患者教育指南", "解释已知信息，帮助首次来访者整理下一步问题。"),
    ("appointment", "预约流程说明", "区分咨询、申请与确认，整理联络顺序和待办。"),
    ("faq", "门诊常见问答", "用已提交资料回答常见问题，列明仍需单独核实之处。"),
    ("family", "家属陪诊指引", "从陪同者角度组织就诊前的分工、沟通和交接。"),
    ("referral", "转诊协作简报", "为转介协作者整理交接字段、联系人和待确认事项。"),
    ("checklist", "就诊准备清单", "制作可以勾选的准备任务和回访记录。"),
], ("id", "label", "description"))

LENGTHS = options([
    ("short", "简短", "适合快速浏览和收藏。", 70, 110),
    ("standard", "标准", "包括机构信息、具体问题和可执行的准备步骤。", 170, 230),
    ("deep", "深度", "增加沟通示例、不同情形和可复用的记录方法。", 280, 360),
], ("id", "label", "description", "minWords", "maxWords"))
RANGES = {x["id"]: (x["minWords"], x["maxWords"]) for x in LENGTHS}
INSTAGRAM_BUDGET = 2080  # Product display budget, not a claim about platform policy.
WORD = re.compile(r"[A-Za-z0-9]+(?:[’'-][A-Za-z0-9]+)*")


def word_count(s):
    return len(WORD.findall(s))


def characters(title, body, cta):
    return len("\n\n".join(s for s in (title, body, cta) if s))


# Short notes are used in compact posts. Each longer section is an independent
# action, conversation example, or decision aid for its specific audience.
STYLES = {
    "patient_guide": {
        "title": ("A first visit, step by step", "第一次就诊，逐步准备"),
        "facts": ("What the service desk says", "服务台已说明的事项"),
        "short": ("Write down what you want to know before choosing dates. Start with the answer that would change your travel plans.", "先记下选日期之前想了解的问题，优先问会影响行程决定的那一项。"),
        "sections": [
            ("Which question should I ask first?", "先问哪一个就诊问题？",
             "Start with the point that holds up your next step: which department to contact about booking, whether to mention an earlier report, or how to recognise an appointment confirmation. Name that point in your opening message so the desk can direct your question.",
             "先问卡住下一步的那件事：预约应联系哪个科室、是否要提及既往报告，还是怎样判断预约已经确认。第一条消息就说清楚，有助于服务台把问题转给适当的人。"),
            ("Try a first message", "可以这样开始咨询",
             "“I am planning a first visit from overseas. Before I choose travel dates, could you tell me which step to take next and how I will know it is complete?” Add your preferred way to receive general instructions.",
             "“我计划从海外首次来访。在确定行程日期前，能否告诉我下一步该做什么，以及怎样判断这一步已经完成？”可以补充希望通过什么方式接收一般说明。"),
            ("Read the reply closely", "怎样理解回复",
             "Look for what was actually answered. A description of the booking process helps you prepare; a message about a particular date answers a different question. If the wording is unclear, ask which details apply to your own visit.",
             "先辨别回复实际回答了什么。预约流程说明能帮助准备，针对某个具体日期的回复则解决另一件事。表述不清时，可追问哪些信息适用于此次来访。"),
            ("Make a note you can use", "留下能继续使用的记录",
             "Keep the wording of the reply alongside your question. On a separate line, record what you still need to do and who you expect to hear from. This gives you a clear starting point if you return to the conversation later.",
             "把回复原话和自己的问题放在一起，另起一行记录尚需完成的事，以及在等谁答复。日后接着咨询时，就能从这里继续。"),
            ("If a detail changes", "情况有变化时",
             "Suppose your preferred travel week changes after you ask for information. Identify the detail that changed and ask whether the earlier answer still applies. Keep the original message so the person replying can see what you are referring to.",
             "例如，咨询后希望出行的那一周发生变化。说明具体变更，询问之前的答复是否仍适用。保留原消息，让回复者能看出前后关联。"),
            ("Bring a companion into the plan", "让陪同者了解安排",
             "If someone is helping you, agree on the one task they will handle, such as keeping travel options together. Share only the planning details you want them to see, and decide who will make the next contact.",
             "如有亲友帮忙，可约定由其负责一项具体工作，例如整理交通选项。只分享愿意让对方了解的行程信息，并确定由谁负责下一次联系。"),
            ("Before choosing travel dates", "选定旅行日期前",
             "Review your note and circle anything still phrased as a preference or a question. Those details may deserve another conversation before you rely on them for a travel arrangement that would be difficult to change.",
             "回看记录，圈出仍是个人偏好或待答问题的部分。在据此做出难以变更的旅行安排前，这些细节值得再次沟通。"),
        ]
    },
    "appointment": {
        "title": ("From a booking question to a confirmed date", "从预约咨询到确认日期"),
        "facts": ("Booking information from the desk", "服务台提供的预约信息"),
        "short": ("Ask how the desk distinguishes a request from a confirmed time, and keep its reply with your travel notes.", "询问服务台如何区分预约申请与已确认时间，并把回复与行程记录放在一起。"),
        "sections": [
            ("Before you send a request", "发出申请之前",
             "Choose the date range you would prefer and mark any dates that are impossible for you. Describe them as preferences when you write. Ask which channel the institution uses for an actual request and how it tells visitors the outcome.",
             "先列出希望的日期范围和确实无法前往的日期。发消息时说明这是个人偏好，并询问机构通过哪个渠道受理正式申请、如何告知结果。"),
            ("When a reply arrives", "收到回复之后",
             "Read the date, local time and location back to the desk if any of them are unclear. Ask whether the reply records a preference, asks you to complete another step, or confirms a place on the schedule.",
             "如日期、当地时间或地点不清楚，可复述给服务台核对。询问这封回复是在登记偏好、要求继续办理，还是已确认安排。"),
            ("A message for a date change", "变更日期时的消息示例",
             "“I previously asked about a visit during this week. My travel window has changed. Could you tell me how to update my request and whether I should wait for a new confirmation?” Keep the earlier reply for context.",
             "“我之前咨询过这周到访的安排，现在可出行的日期变了。请问该怎样更新申请，是否需要等待新的确认？”保留先前的回复以便说明背景。"),
            ("Build a booking log", "做一份预约记录",
             "Use four short entries in your own notes: the date you wrote, what you requested, what the desk answered, and the next action. Leave an entry open when you have no answer rather than filling it from memory.",
             "可以记录四项：发出消息的日期、申请内容、服务台答复、下一项行动。未得到答案时先留空，避免日后凭印象补写。"),
            ("When two messages differ", "两次回复不一致时",
             "Quote the two dates or instructions in one follow-up and ask which one to use. If you are coordinating with a companion, update the shared travel note only after the discrepancy has been clarified.",
             "在一条后续消息中引用两个不同的日期或指引，询问应以哪一个为准。若有陪同者，等差异澄清后再更新共享行程。"),
            ("If the timing is tight", "时间安排紧张时",
             "Work backwards from the decision you need to make, such as changing a ticket. Tell the desk which detail you need clarified before that decision. A personal deadline is useful context, even when the institution has given no response time.",
             "从要做的决定倒推，例如变更机票，并告诉服务台在此之前最需要澄清哪条信息。即使机构没有给出回复时限，自己的时间要求也能帮助说明情况。"),
            ("Close the loop", "完成最后核对",
             "After a change, review the latest message against your own calendar. Replace any outdated note you had shared with a companion and keep the current reply easy to find on the day you plan to travel.",
             "安排变更后，用最新消息核对自己的日历，同步更新发给陪同者的旧记录，并把当前回复放在出行当天方便找到的位置。"),
        ]
    },
    "faq": {
        "title": ("Questions visitors can ask before booking", "预约前常见问题"),
        "facts": ("Answers from the institution", "来自机构资料的答复"),
        "short": ("Have a question these answers do not cover? Write down the exact detail you need before contacting the institution.", "所问的事未在这些答复中？联系机构之前，先写清需要了解的具体细节。"),
        "sections": [
            ("Does this answer apply to my visit?", "这个答案适用于我这次来访吗？",
             "Quote the part of the service information you are relying on, then ask whether it applies to the visit you are planning. A short, specific question is easier to clarify than a general request for every possible requirement.",
             "引用自己所依据的服务说明，询问它是否适用于计划中的这次来访。提出一个简短、具体的问题，通常比笼统询问所有可能的要求更便于澄清。"),
            ("What can I ask in a public comment?", "适合在公开评论里问什么？",
             "A public question can stay at the level of the process: “Where can visitors find your official contact details?” Keep personal information for a private route whose purpose and ownership you have checked with the institution.",
             "公开问题可以只涉及流程，例如“来访者在哪里能找到贵机构的官方联系方式？”个人信息可留待确认了用途和归属的私密渠道处理。"),
            ("What if no date appears in the reply?", "回复中没有日期怎么办？",
             "Ask what the reply means for your next decision. For example: “Does this message describe the process, or is there another step before I can confirm a date?” Keep the answer with your own planning notes.",
             "询问这条回复对下一步决定意味着什么。例如“这条消息是流程介绍，还是我还需完成一步才能确认日期？”把答案和自己的行程笔记放在一起。"),
            ("Can someone else ask on my behalf?", "亲友可以替我咨询吗？",
             "Ask the institution how it handles a general question from a companion, and what permission it would need for a discussion about a particular visit. Agree with your companion on the information you are comfortable sharing.",
             "询问机构如何处理陪同者提出的一般问题，以及讨论某次具体就诊时需要哪些授权。先与陪同者约定哪些信息可以分享。"),
            ("What if I find a different answer online?", "网上有不同说法怎么办？",
             "Keep a copy of the wording and the date you saw it. Ask the official contact which information currently applies. This is especially helpful when a previous visitor described a visit with different dates or circumstances.",
             "记录所见说法的原文和日期，向官方渠道询问当前适用的说明。如果其他来访者说的是不同时间或不同情况的经历，这一步尤为重要。"),
            ("How can I make a follow-up clear?", "后续追问怎样写更清楚？",
             "Start with what the first answer settled, then ask about the one remaining point. For example: “I understand how to ask for information. How will I know whether my preferred date is available for my visit?”",
             "先写清第一封回复已经解决了什么，再问剩下的那一点。例如“我已了解如何咨询；接下来怎样知道希望的日期能否安排这次到访？”"),
            ("Which answer should I keep?", "应该保留哪条回复？",
             "Keep the latest relevant reply next to the question that prompted it. If an earlier answer seems different, check with the institution before counting either statement as the basis for your next travel decision.",
             "把最新的相关答复和原问题放在一起。若与早先的答案不同，先向机构核实，再据此安排下一步行程。"),
        ]
    },
    "family": {
        "title": ("A companion’s guide to planning a visit together", "家属陪同来访准备指南"),
        "facts": ("Service details to read together", "可与就诊者共同阅读的服务信息"),
        "short": ("Ask the visitor which decisions they want to make themselves and choose one shared place for the latest travel arrangements.", "先了解就诊者希望亲自做哪些决定，再约定一个共同查看最新行程的地方。"),
        "sections": [
            ("Agree on your role", "先商量怎么帮忙",
             "Ask the person travelling what kind of help they want. They may prefer you to compare travel options, note down questions, or simply sit with them during a call. Decide together who will speak when you contact the institution.",
             "先问来访者希望得到什么帮助。可能是比较交通方案、记录问题，也可能只是陪在旁边一起打电话。联系机构前，一起确定由谁开口。"),
            ("Keep a shared travel note", "准备共享行程笔记",
             "Set up a note you can both read. Include travel preferences, questions to ask, and a place to record the reply. Keep personal information outside a shared family chat unless the visitor has specifically chosen to share it there.",
             "建立一份双方都能查看的笔记，列上出行偏好、待问问题并留出答复栏。除非本人明确愿意，不要把个人信息放到家庭群里。"),
            ("When you ask on someone’s behalf", "代为咨询时",
             "A useful opening is: “I am helping a family member prepare for a visit. What general planning information can I ask about, and what should they confirm personally?” Let the institution explain any permission it needs.",
             "可以这样开头：“我在帮助家人准备来访。我可以代问哪些一般行程信息，哪些事项需要本人亲自确认？”请机构说明需要什么授权。"),
            ("If you arrive separately", "如果分开抵达",
             "Agree where and when you will reconnect, and write that plan in both calendars. If directions for a particular entrance or meeting point matter, ask for the current wording before either of you relies on an older description.",
             "商量好会合地点和时间，记入双方日历。如果某个入口或集合点的指引很关键，请先询问最新说明，避免依赖旧描述。"),
            ("If only one of you gets a reply", "只有一方收到回复时",
             "Pass on the wording of the reply and label anything you have added as your own reminder. A message that says a question was received can be easy to misremember later as an answer to that question.",
             "转述时保留回复原话，自己加的提醒要单独标明。时间一久，一条“已收到问题”的消息，很容易被记成问题已有答案。"),
            ("Make space for preferences", "尊重本人的偏好",
             "Before finalising a shared plan, ask whether the visitor wants to handle any conversation privately. Write down who will keep the travel information, who will hold the contact details, and how either of you will flag a change.",
             "敲定共同计划前，问问来访者是否希望单独处理某些沟通。记清谁保存行程、谁保管联系方式，以及有变化时怎样提醒对方。"),
            ("Review before setting out", "出行前一起复核",
             "Read the most recent arrangements together and ask each person to name their next task. If you give different answers, settle the difference while you still have time to check with the official contact.",
             "一起读最新安排，各自说出下一项任务。如果理解不一致，趁仍有时间向官方联系人核对时把分歧澄清。"),
        ]
    },
    "referral": {
        "title": ("A practical handover for a cross-border referral", "跨境转介交接要点"),
        "facts": ("Service information for the referring team", "供转介团队参考的服务信息"),
        "short": ("Identify the receiving contact, the unresolved administrative question and the person responsible for following up before closing the handover.", "交接结束前，明确接收方联系人、尚待答复的行政问题，以及负责跟进的人。"),
        "sections": [
            ("Define the handover", "界定交接事项",
             "Start with the administrative decision that the referring team needs from the receiving institution. Record who owns that question, where the reply should go, and what the visitor can reasonably be told while the answer is pending.",
             "先明确转介团队等待接收机构答复的行政事项，记录谁负责追问、回复应发给谁，以及答复前可以向来访者说明什么。"),
            ("Clarify the receiving route", "核实接收渠道",
             "Ask which official contact handles general coordination questions and which route, if any, is designated for information relating to an individual. Check the visitor’s permission and the applicable process before moving personal material between teams.",
             "询问一般协调问题应联系哪个官方渠道，以及个案信息是否有专用接收途径。在团队间传递个人资料前，应先核对来访者授权与适用流程。"),
            ("Use a compact handover note", "使用简明交接记录",
             "A working note can contain five fields: reason for contact, administrative question, current status, receiving contact, and next owner. Leave the status open if the only information available is that a message has been sent.",
             "交接记录可以设五栏：联系事由、行政问题、当前状态、接收联系人、下一位负责人。如果只知道消息已发出，状态应继续标为待跟进。"),
            ("Example for a partner desk", "给合作方服务台的消息示例",
             "“We are clarifying the planning steps for an overseas visitor. Which team should receive the initial coordination question, and how should we verify that the handover has reached the right person?” Start with the process before discussing individual details.",
             "“我们正在了解一位海外来访者的准备步骤。最初的协调问题应由哪个团队接收，又该如何核实交接已到达正确负责人？”可以先谈流程，再讨论个案。"),
            ("Confirm the meaning of acceptance", "确认“接收”的具体含义",
             "When a partner acknowledges a message, record exactly what was acknowledged. Receipt of an enquiry, acceptance for review and confirmation of an appointment are different milestones. Ask which milestone the reply refers to before updating the visitor.",
             "收到回应后，记录对方具体确认了什么。收到咨询、接受审核和确认预约是不同进度。向来访者更新之前，先问清回复对应哪一步。"),
            ("When ownership changes", "负责人变更时",
             "Give the new coordinator the original question, the latest response and the next action already agreed. Ask them to acknowledge ownership of that action so that both institutions know where the next update should originate.",
             "把原问题、最新答复以及已约定的下一步交给新协调人。请其确认接手该行动，让双方机构都清楚下一条更新应由谁发起。"),
            ("Close out the exchange", "结束本轮沟通",
             "Set a checkpoint in the referring team’s own workflow. At that point, review what was answered and what still needs an owner. Record any date mentioned by the receiving institution in its original time zone.",
             "由转介团队在自己的流程中设复核点，届时查看哪些问题已答、哪些仍需明确负责人。记录接收机构提到的日期时，应保留其原时区。"),
        ]
    },
    "checklist": {
        "title": ("A saveable checklist for an international visit", "国际就诊准备清单"),
        "facts": ("Keep these service details beside your checklist", "把这些服务信息与准备清单放在一起"),
        "short": ("☐ Mark each item as ready, waiting for a reply or still to do. Leave space for the wording of the answer.", "☐ 将每项标为已就绪、等待答复或尚待办理，并留出记录答复原话的地方。"),
        "sections": [
            ("☐ Set the travel window", "☐ 写下出行时间范围",
             "Write down your preferred dates and any dates you cannot travel. In a second column, leave space for the date the institution actually confirms. Keeping these entries separate helps when a travel option is available only briefly.",
             "写下偏好的日期和无法出行的日期，再用另一栏记录机构最终确认的日期。这样在某项交通选择只能短暂保留时，也能区分偏好和确认。"),
            ("☐ Prepare your first question", "☐ 准备第一个问题",
             "Pick the question that would change your next decision. Write it as one sentence, then add the minimum background needed to understand it. Leave a blank line underneath for the institution’s reply and the date received.",
             "选择会影响下一步决定的问题，用一句话写清，仅补充理解问题所需的背景。在下面留一行，记下机构答复和收到日期。"),
            ("☐ Check the contact route", "☐ 核对联系渠道",
             "Find the institution’s official contact information and save it with your travel note. If you need to ask about a particular visit, check which channel the institution wants you to use before entering any personal details.",
             "找到机构官方联系方式，和行程笔记一起保存。如果要询问某次具体来访的事，在填写任何个人信息前，先核实机构希望使用哪个渠道。"),
            ("☐ Read back the details", "☐ 复述关键细节",
             "Repeat the date, local time and location as you understand them. Leave a box beside each detail and tick it only when you have the answer you need. Note whose reply you relied on for the most recent update.",
             "按自己的理解复述日期、当地时间和地点。每项旁边留一个勾选框，得到所需答复后再勾选，并记下最新信息来自谁。"),
            ("☐ Keep a change record", "☐ 保留变更记录",
             "If a plan changes, write the old arrangement on one line and the new question directly below it. After the response arrives, update the copy you will take with you and tell any companion who is relying on it.",
             "如果计划变化，先用一行记下原安排，再在下方写出新问题。收到答复后，更新随身携带的版本，并告知依赖这份计划的陪同者。"),
            ("☐ Make an offline copy", "☐ 准备离线副本",
             "Before departure, keep the latest relevant reply somewhere you can reach without searching a long message thread. Include the official contact details so you can check a change of time or location while travelling.",
             "出发前，把最新相关回复存到方便找到的位置，避免翻找很长的聊天记录。同时保存官方联系方式，便于途中核对时间或地点变化。"),
            ("☐ Do one final review", "☐ 做最后一次复核",
             "Look for blank boxes. For each one, write the person who can answer it and the action you can take next. If it affects a hard-to-change travel decision, put it at the top of your remaining list.",
             "查看仍空着的勾选框。逐项写下谁能答复、自己下一步能做什么。若涉及难以变更的旅行安排，把它移到剩余清单的第一项。"),
        ]
    },
}

# One theme per fact. The same pair supplies a neutral FAQ heading and a
# practical follow-up. The question does not imply the answer is known.
THEMES = [
    ("pathology", r"patholog|tissue|biopsy|病理|切片", "Which pathology materials should I ask about?", "需要问清哪些病理材料？",
     "If the referral mentions pathology, ask which material the receiving team wants and how it should be identified. Note the distinction between a written report and the material to which it refers.",
     "如转介涉及病理材料，可询问接收团队需要哪种材料，以及如何标识。注意区分书面报告及其所指的具体材料。"),
    ("imaging", r"imaging|radiolog|dicom|scans?|影像|影像片", "Should I ask about images, written reports, or both?", "应该问影像本身、书面报告，还是两者都要问？",
     "Ask whether the team needs an imaging report, the images themselves, or both, and which format it can review. Keep the answer next to the request so a colleague can follow it without guessing.",
     "询问团队需要影像报告、影像本身还是二者都需要，以及可审阅什么格式。将答复与请求放在一起，方便同事按说明操作。"),
    ("second_opinion", r"second[ -]opinion|第二(?:诊疗)?意见|二诊", "How can I start a second-opinion request?", "怎样开始申请第二诊疗意见？",
     "Write the question the referring clinician hopes the review will address. Ask the receiving team how that question should accompany the request, who will receive the reply, and which step signals that review can begin.",
     "写明转介医生希望此次审阅解决的问题，询问接收团队应怎样随申请提交、结果发给谁，以及哪一步表示可以开始审阅。"),
    ("reschedule", r"reschedul|change.{0,22}(?:travel|visit|appointment)|travel (?:plans?|dates?) change|行程变|改约|改期", "What if travel plans change?", "行程变化时怎么办？",
     "If the travel window changes, include the date you asked about and the date you now have in mind. Ask which arrangement is still current before you update shared travel notes.",
     "若出行窗口发生变化，说明之前咨询的日期及当前希望的日期。更新共享行程前，先核实哪项安排仍有效。"),
    ("referral", r"referr|转介|转诊", "How do I ask about a referral?", "怎样了解转介安排？",
     "If a referring team has already prepared a letter, ask what the next recipient needs it for and which route to use. Keep a note of who will follow up after the handover.",
     "如果转介团队已备妥转诊信，询问接收方需要它办理什么事项、应使用哪个渠道，并记录交接后由谁跟进。"),
    ("records", r"records?|summar(?:y|ies)|病历|病例摘要|就诊摘要", "Which records should I ask the team about?", "我应该向团队询问哪些就诊记录？",
     "List the documents already available using their dates and titles. Ask which of these the institution actually needs before arranging further paperwork, and where questions about a missing item should go.",
     "按日期和名称列出已有文件，在办理额外材料前先问机构实际需要哪些，并明确遇到缺项时应向谁咨询。"),
    ("receipt", r"receipt|acknowledg|受理|回执|签收", "How will I know what the team has received?", "怎样知道团队已经收到了哪些材料？",
     "Ask what an acknowledgement confirms. If it only records arrival of a message, note that separately from the point when the institution says the file is ready for review.",
     "询问一条回执具体确认了什么。如果只表示消息已收到，应与机构表示材料可进入审阅的时间点分别记录。"),
    ("secure", r"secure|private portal|privacy|安全渠道|专用通道|隐私", "Where should I ask about sharing private information?", "应该向哪里咨询个人信息的递交渠道？",
     "Before entering personal details, check who operates the route and what the receiving team expects there. A public question can simply ask where to find the institution’s own instructions.",
     "填写个人信息前先核对渠道的运营方和接收团队对材料的要求。公开提问可以只询问去哪里查找机构官方说明。"),
    ("language", r"interpreter|language|english|译员|翻译|英文|英语", "How do I ask about language support?", "怎样询问语言支持安排？",
     "Ask about the language of the particular step you are planning. The language used for a booking question may be a separate issue from the language of written instructions or a later conversation.",
     "针对自己正在准备的具体环节询问语言安排。预约咨询所用的语言，与书面说明或后续沟通所用的语言可能需要分别核实。"),
    ("preparation", r"checklist|prepar|清单|准备", "Is there a checklist I can use before travelling?", "出行前有没有可以参考的准备清单？",
     "When you receive a preparation note, mark which items are already ready and which need clarification. Ask about an item you cannot identify before spending time obtaining something the institution may not need.",
     "拿到准备说明后，标出哪些已就绪、哪些仍不明白。遇到无法辨认的项目先询问，再决定是否花时间办理。"),
    ("fees", r"fees?|costs?|billing|payment|收费|费用|支付", "What should I ask about charges?", "费用方面我应该了解什么？",
     "Ask what the quoted amount covers, which currency is used, and whether any items need to be checked separately. Keep the date and wording of the reply with your own planning note.",
     "询问所述金额涵盖哪些事项、使用什么币种、哪些项目需要另行核实，并在自己的记录中保留答复的日期与原话。"),
    ("schedule", r"appointment|booking|booked|预约|挂号", "How should I check an appointment?", "怎样核实预约？",
     "A useful question is: “Which detail will show me that my requested time has been confirmed?” Keep that answer beside your preferred date so you can tell the two apart when arranging travel.",
     "可以问：“哪条信息表示我申请的时间已经确认？”把答案与希望的日期并排记录，安排行程时就能区分二者。"),
    ("access", r"accessib|wheelchair|无障碍|轮椅", "How do I check access arrangements?", "怎样核实无障碍通行安排？",
     "Describe the part of the journey you are planning and ask where to check the current access arrangements. Written directions can make it easier for a companion to find the same entrance or meeting point.",
     "说明正在计划哪一段行程，询问在哪里核实当前通行安排。书面指引有助于陪同者找到同一入口或会合点。"),
    ("other", r".", "What else should I know before contacting the desk?", "联系服务台前，还有哪些事项值得了解？",
     "Choose the detail that matters most to your plans and quote it when you ask a follow-up. That gives the person replying a precise starting point and helps you keep the answer with the original information.",
     "选择对计划最重要的那项信息，追问时引用原话。这样，回复者可以针对问题作答，自己也能把答复和原始说明放在一起。"),
]
THEME_BY_ID = {row[0]: row for row in THEMES}
PATTERNS = [(row[0], re.compile(row[1], re.I)) for row in THEMES]
FOLLOWUP = ("A question worth asking", "值得进一步问清的问题")
EXTRA = ("For your next contact", "下一次联系时")
CHANNEL_PRIORITY = {"instagram": [0, 1, 2], "facebook": [1, 0, 2], "linkedin": [2, 0, 1]}
FOCUS_NAMES = ("decision", "followup", "communication")


def classify(fact):
    source = fact["en"] + " " + fact["zh"]
    return next((key for key, pattern in PATTERNS if pattern.search(source)), "other")


def focus_choices(style):
    return {key: STYLES[style]["sections"][i][0] for i,key in enumerate(FOCUS_NAMES)}


MICRO = {
    "instagram": ("Save the questions that apply to your own plans and bring them to your next conversation.", "收藏适用于自己行程的问题，下次咨询时拿出来核对。"),
    "facebook": ("If a companion is helping, agree which of you will ask the next question and where you will keep the answer.", "如有亲友帮忙，先商量谁来追问，以及答复应保存在哪里。"),
    "linkedin": ("Before handing the question to a colleague, record who is following up and which decision is still open.", "把问题交给同事前，记录谁负责跟进，以及哪项决定仍悬而未决。"),
}


def translation_memory(brief=None, facts=()):
    result = {FOLLOWUP[0]: FOLLOWUP[1], EXTRA[0]: EXTRA[1]}
    result.update(dict(MICRO.values()))
    result["Can I ask about booking in English?"] = "我可以用英语咨询预约吗？"
    result["I have a referral letter. What should I do with it?"] = "我已有转诊信，接下来应怎样处理？"
    if brief and brief.get("copyStyle") in STYLES:
        for channel in CHANNEL_PRIORITY:
            bank = frame_options(brief,channel,facts)
            result.update(dict([*bank["titles"], *bank["intros"]]))
    for style in STYLES.values():
        for key in ("title", "facts", "short"):
            en, zh = style[key]
            result[en] = zh
        for heading, label, text, translation in style["sections"]:
            result[heading] = label
            result[text] = translation
    for heading, label, text, translation in evidence_sections((brief or {}).get("copyStyle","patient_guide"),facts):
        result[heading] = label
        result[text] = translation
    for _, _, heading, label, text, translation in THEMES:
        result[heading] = label
        result[text] = translation
    return result


def facts_block(style, selected, channel, render_fact):
    grouped = OrderedDict()
    for fact in selected:
        grouped.setdefault(classify(fact), []).append(render_fact(fact))
    if style == "faq":
        qa = []
        for key, lines in grouped.items():
            question = THEME_BY_ID[key][2]
            block = " ".join(lines).casefold()
            if key == "language" and "english" in block and ("booking" in block or "appointment" in block):
                question = "Can I ask about booking in English?"
            if key == "referral" and "referral letter" in block:
                question = "I have a referral letter. What should I do with it?"
            qa.append("\n".join([question,*lines]))
        return "\n\n".join(qa)
    mark = {"instagram": "• ", "facebook":"– ", "linkedin":""}[channel]
    return STYLES[style]["facts"][0] + "\n" + "\n".join(mark + render_fact(f) for f in selected)


def metrics(draft):
    count = word_count(draft["body"])
    total = characters(draft["title"], draft["body"], draft["cta"])
    draft.update(wordCount=count, characterCount=total)
    if draft.get("length") in RANGES:
        lower, upper = RANGES[draft["length"]]
        notes = []
        used, available = len(draft.get("factIds", [])), draft.get("candidateFactCount", 0)
        if available and used < available:
            notes.append(f"本稿引用 {used}/{available} 条机构事实，其他资料保留在事实库。")
        if not lower <= count <= upper:
            notes.append(f"当前正文 {count} 词，所选目标为 {lower}–{upper} 词。")
        if draft["channel"] == "instagram" and total > 2200:
            notes.append("Instagram 文案超过 2200 字符，请先缩短后再签核。")
        draft["lengthNote"] = " ".join(notes)
    return draft


def compose(brief, channel, frame, candidates, render_fact):
    style, length = brief["copyStyle"], brief["length"]
    plan = STYLES[style]
    lower, upper = RANGES[length]
    title, opening, cta = frame["title"], frame["intro"], frame["cta"]
    budget = INSTAGRAM_BUDGET if channel == "instagram" else 7200
    selected = []
    for fact in candidates:
        sample = selected + [fact]
        raw = opening + "\n\n" + facts_block(style, sample, channel, render_fact)
        # Leave space for at least one style-specific action. Preserve whole source sentences.
        if not selected or (word_count(raw) + 14 <= upper and characters(title,raw,cta) <= budget - 80):
            selected = sample
    base = opening + "\n\n" + facts_block(style, selected, channel, render_fact)
    parts = [base]
    def size():
        return word_count("\n\n".join(parts))
    def append(text):
        body = "\n\n".join([*parts, text])
        if word_count(body) <= upper and characters(title,body,cta) <= budget:
            parts.append(text)
            return True
        return False
    priority = list(CHANNEL_PRIORITY[channel])
    if frame.get("focus") in FOCUS_NAMES:
        first = FOCUS_NAMES.index(frame["focus"])
        priority = [first, *[i for i in priority if i != first]]
    ranked = [*priority, 3, 4, 5, 6]
    themes = list(dict.fromkeys(classify(f) for f in selected))
    specialist = [t for t in themes if t in ("second_opinion","pathology","imaging","referral","records","secure","receipt")]
    theme_order = specialist + [t for t in themes if t not in specialist]
    followups = [THEME_BY_ID[t][4] for t in theme_order]
    if length == "short":
        append(plan["short"][0])
        if size() < lower:
            for text in followups:
                if append(text):
                    break
    else:
        def section(index):
            heading, _, text, _ = plan["sections"][index]
            return heading + "\n" + text
        # Alternate guidance specific to the selected service facts with genre-specific tools.
        domain = [heading+"\n"+text for heading, _, text, _ in evidence_sections(style, selected)]
        choices = []
        if domain:
            choices.extend([domain[0], section(ranked[0])])
            choices.extend(domain[1:3] if length == "deep" else domain[1:2])
            choices.append(section(ranked[1]))
        else:
            choices.extend([section(ranked[0]), FOLLOWUP[0]+"\n"+followups[0], section(ranked[1])])
            if length == "deep" and len(specialist) >= 2:
                choices.append(EXTRA[0]+"\n"+followups[1])
        choices.extend(section(i) for i in ranked[2:])
        choices.append(plan["short"][0])
        target = lower + (10 if length == "standard" else 15)
        for text in choices:
            if size() >= target:
                break
            append(text)
    if size() < lower:
        # Fill a narrow residual gap without repeating a longer question or truncating a sentence.
        append(MICRO[channel][0])
    body = "\n\n".join(parts)
    if length != "short":
        weave = getattr(domain_sections,"weave_evidence",None)
        if weave:
            body = weave(body,style,selected,render_fact)
    draft = {"channel":channel,"title":title,"body":body,"cta":cta,"factIds":[f["id"] for f in selected],
             "candidateFactCount":len(candidates),"copyStyle":style,"length":length,"editorialFocus":plan["sections"][ranked[0]][0] if length != "short" else None,
             "status":"pending","review":None,"version":1}
    return metrics(draft)

STYLE_FRAME = {
    "patient_guide": [("Before {subject}: a patient’s guide","{subjectZh}前的患者指南"),
                      ("Helping someone prepare for {subject}","帮助亲友准备{subjectZh}"),
                      ("Briefing patients about {subject}","向患者说明{subjectZh}的准备事项")],
    "appointment": [("Which booking details should I check for {subject}?","为{subjectZh}预约时应核实哪些细节？"),
                    ("Booking {subject}: what families can check together","预约{subjectZh}时家属可以一起核对什么"),
                    ("Coordinating {subject}: from request to confirmation","协调{subjectZh}：从申请到确认")],
    "faq": [("What can I ask about {subject}?","我可以就{subjectZh}问些什么？"),
            ("Questions families ask before {subject}","家属在{subjectZh}前常问的问题"),
            ("Questions from patients planning {subject}","计划{subjectZh}的患者常问什么")],
    "family": [("A companion’s guide to {subject}","{subjectZh}陪同指南"),
               ("Helping a relative prepare for {subject}","协助家人准备{subjectZh}"),
               ("How can teams include a companion when planning {subject}?","安排{subjectZh}时团队怎样与陪同者协作？")],
    "referral": [("Planning {subject}: a referral checklist","准备{subjectZh}时的转介核对清单"),
                 ("Helping someone navigate a referral for {subject}","协助亲友办理{subjectZh}转介"),
                 ("Requesting {subject}: a handover guide","申请{subjectZh}的转介交接指南")],
    "checklist": [("What belongs on a checklist for {subject}?","{subjectZh}准备清单应包括哪些内容？"),
                  ("A shared checklist for {subject}","一起核对{subjectZh}准备清单"),
                  ("A coordination checklist for {subject}","{subjectZh}协调清单")],
}


def frame_options(brief, channel, facts):
    """A grounded subject and two bilingual alternatives for each channel frame."""
    evidence = " ".join(f["zh"]+" "+f["en"] for f in facts)
    combined = brief["topic"] + " " + evidence
    required = ""
    if re.search(r"second[ -](?:medical )?opinion|第二(?:诊疗)?意见",combined,re.I):
        oncology = bool(re.search(r"oncolog|cancer|肿瘤",evidence,re.I))
        subject,zh = ("an oncology second opinion","肿瘤专科第二意见") if oncology else ("a second opinion","第二诊疗意见")
        required = "second_opinion"
    elif brief["topic"] == "预约前常见问题":
        subject,zh = "an appointment request","提交预约申请"
    elif brief["topic"] == "国际就诊服务介绍":
        subject,zh = "an international medical visit","国际就诊"
    elif re.search(r"首次.{0,12}就诊|first.{0,18}(?:visit|appointment)",brief["topic"],re.I):
        subject,zh = "a first clinic visit in China","首次来华就诊"
        required = "first_visit"
    else:
        subject,zh = "an international medical visit","国际就诊"
    style = brief.get("copyStyle", "patient_guide")
    ci = ("instagram","facebook","linkedin").index(channel)
    title_en,title_zh = STYLE_FRAME[style][ci]
    alt_en,alt_zh = STYLE_FRAME[style][(ci+2)%3]
    titles = [(en.format(subject=subject),cn.format(subjectZh=zh)) for en,cn in ((title_en,title_zh),(alt_en,alt_zh))]
    if required == "first_visit" and style == "patient_guide" and channel == "instagram":
        titles[0] = ("Before your first clinic visit in China","首次来华就诊前，需要了解什么")
    market = "Singapore" if brief["market"]=="SG" else "the United States"
    place = "新加坡" if brief["market"]=="SG" else "美国"
    name,zname = brief["institutionEn"],brief["institution"]
    intros = {
        "instagram": [(f"If you are in {market} and preparing for {subject}, use these notes from {name} to decide what to ask before you book.",
                       f"如果您正在{place}筹备{zh}，可以参考{zname}的服务说明，想清楚预约前需要问什么。"),
                      (f"Start with the questions that matter for {subject}. These service details from {name} can help readers in {market} prepare their first enquiry.",
                       f"从与{zh}有关的问题开始。{place}读者可参考{zname}的服务信息准备首次咨询。")],
        "linkedin": [(f"When a patient in {market} asks about {subject}, the following service details from {name} can guide the first coordination call.",
                      f"当{place}的患者咨询{zh}安排时，协调人员可参考{zname}的以下服务说明准备首次沟通。"),
                     (f"Use these service notes from {name} when briefing a colleague in {market} about {subject}.",
                      f"与{place}的同事沟通{zh}安排时，可以参考{zname}的这些服务说明。")],
        "facebook": [(f"If a relative in {market} is considering {subject}, read these notes from {name} together and decide which questions to raise.",
                      f"如果{place}的家人正在考虑{zh}，可以共同阅读{zname}的服务说明，商量需要询问什么。"),
                     (f"Is a family member in {market} preparing for {subject}? These service details from {name} can help you plan your first conversation.",
                      f"您在{place}的家人正在准备{zh}吗？可以参考{zname}的服务信息，商量首次沟通要问什么。")],
    }[channel]
    paired_only = style == "referral"
    if paired_only:
        if channel == "linkedin":
            capital_subject = subject[:1].upper() + subject[1:]
            titles = [(f"Requesting {subject}: a handover guide", f"申请{zh}的转介交接指南"),
                      (f"{capital_subject}: what the referring team should hand over", f"{zh}：转介团队需要交接什么")]
        intros = [(f"For referring teams in {market}, these service details from {name} can help frame the first enquiry about {subject}.",
                   f"在{place}协助转介的团队，可以参考{zname}的以下服务说明，准备与{zh}有关的首次咨询。"),
                  (f"When preparing a referral for {subject}, teams in {market} can use these notes from {name} to identify what to ask the receiving team.",
                   f"在{place}为{zh}准备转介时，可以参考{zname}的以下说明，整理需要向接收团队询问的问题。")]
    return {"titles":titles,"intros":intros,"required":required,"subject":subject,"pairedOnly":paired_only}


def grounded_frame(title, intro, bank, facts, name):
    """The subject and facility type in a headline must follow the actual brief."""
    if bank.get("pairedOnly"):
        return title in dict(bank["titles"]) and intro in dict(bank["intros"])
    title_l = title.casefold()
    required = bank.get("required")
    if required == "second_opinion" and not re.search(r"second[ -]opinion",title_l):
        return False
    if required == "first_visit" and (not re.search(r"first",title_l) or
            not re.search(r"clinic|appoint|medic|outpatient|hospital|healthcare|patient care|consultation",title_l)):
        return False
    if required:
        # A hospital brand containing Medical does not by itself make a travel sentence clinical.
        bare_intro = intro.casefold().replace(name.casefold(),"")
        if not re.search(r"clinic|appoint|medic|outpatient|hospital|patient|second[ -]opinion|book|referr|consult|care", bare_intro):
            return False
    support = " ".join(facts).casefold() + " " + name.casefold()
    service_promise = re.compile(r"\b(?:offers?|provides?|sends?|issues?|publishes?)\s+(?:(?:a|an|the|our|its|free|detailed|comprehensive|personalised|personalized|dedicated|tailored|complete)\s+){0,5}(?:guides?|booklets?|consultations?|interpreters?|care plans?|treatment plans?|interpretation services?|appointment slots?)\b",re.I)
    for claim in service_promise.finditer(intro):
        if claim[0].casefold() not in support:
            return False
    for venue in re.findall(r"\b(?:cancer|oncology|specialist|speciali[sz]ed) (?:cent[er]+|clinics?|hospitals?)\b", title+" "+intro,re.I):
        if venue.casefold() not in support:
            return False
    return True
