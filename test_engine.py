import io
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import engine
from server import Handler, Store, ThreadingHTTPServer


def sample():
    return {"brief": {**engine.BRIEF, "landingUrl": ""}, "facts": deepcopy(engine.FACTS), "channels": list(engine.CHANNELS), "mode": "local"}


def decide(run, **changes):
    return {"runId": run["runId"], "channel": "instagram", "reviewer": "演示编辑", "note": "已核对来源", "action": "approve", **changes}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "test.sqlite3")

    def test_copy_grounded_in_actual_input_and_market(self):
        spec = sample()
        spec["brief"].update(market="US", topic="Travel coordination", goal="Ask about referral coordination")
        spec["facts"] = [{"id": "NEW", "zh": "访客可以索取英文接待说明。", "en": "Visitors may request an English welcome guide.", "source": "Visitor services"}]
        run = self.store.generate(spec)
        self.assertEqual(3, len(set(d["title"] for d in run["drafts"])))
        for draft in run["drafts"]:
            self.assertEqual(["NEW"], draft["factIds"])
            self.assertIn(spec["facts"][0]["en"], draft["body"])
            self.assertIn("United States", draft["body"])
            self.assertIn(spec["brief"]["topic"], draft["title"])
            self.assertIn(spec["brief"]["goal"], draft["cta"])
            self.assertFalse(draft["findings"])

    def test_approve_edit_block_and_recover(self):
        run = self.store.generate(sample())
        with self.assertRaisesRegex(engine.InputError, "人工批准"):
            engine.export_copy(run)
        approved = self.store.review(decide(run, version=1))
        exported = engine.export_copy(approved)
        self.assertIn("Instagram", exported)
        self.assertNotIn("## LinkedIn", exported)
        self.assertIn("模拟签审", exported)
        self.assertIn("未配置官方承接页", exported)
        replayed = self.store.review(decide(run, version=1))
        self.assertEqual(1, len(replayed["history"]))
        with self.assertRaisesRegex(engine.InputError, "新版本"):
            self.store.review(decide(run, action="save", version=1, title="Changed"))
        altered = self.store.review(decide(run, action="save", cta="We guarantee the best results."))
        self.assertEqual("pending", altered["drafts"][0]["status"])
        self.assertTrue(any(f["level"] == "block" for f in altered["drafts"][0]["findings"]))
        with self.assertRaisesRegex(engine.InputError, "阻断"):
            self.store.review(decide(altered))
        corrected = self.store.review(decide(altered, action="save", cta="Ask the desk how to book."))
        restored = self.store.review(decide(corrected))
        self.assertIn("Ask the desk how to book.", engine.export_copy(restored))
        self.assertEqual(5, restored["drafts"][0]["version"])

    def test_claim_and_evidence_rules_across_title_body_cta(self):
        run = self.store.generate(sample())
        for column, text in [("title", "100% recovery"), ("cta", "DM your medical records."), ("body", "There is nothing else."),
                             ("title", "We offer same-day surgery.")]:
            with self.subTest(column=column):
                with self.assertRaisesRegex(engine.InputError, "阻断"):
                    self.store.review(decide(run, **{column: text}))
        warnings = self.store.review(decide(run, action="save", title="Meet our accredited team"))
        self.assertEqual("warn", warnings["drafts"][0]["findings"][0]["level"])

    def test_validate_before_generation(self):
        cases = [
            {"channels": []}, {"channels": ["instagram", "instagram"]},
            {"mode": "unknown"}, {"facts": []},
            {"brief": {**engine.BRIEF, "topic": "一段自由中文"}},
            {"brief": {**engine.BRIEF, "topic": "Patient ID: XQ9911"}},
            {"facts": [engine.FACTS[0], engine.FACTS[0]]},
        ]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(engine.InputError):
                self.store.generate({**sample(), **changes})
        self.assertEqual([], self.store.list_runs())

    def test_concurrent_double_generation(self):
        spec = {**sample(), "requestId": "same_click"}
        with patch("server.produce", wraps=engine.produce) as counted, ThreadPoolExecutor(max_workers=4) as pool:
            ids = [r["runId"] for r in pool.map(self.store.generate, [spec] * 4)]
        self.assertEqual(1, len(set(ids)))
        self.assertEqual(1, counted.call_count)
        with self.assertRaisesRegex(engine.InputError, "其他简报"):
            self.store.generate({**spec, "channels": ["facebook"]})

    def test_referral_export_rejection_and_reopen(self):
        spec = sample()
        spec["brief"]["landingUrl"] = "https://care.example/inquiry?lang=en&utm_medium=old#contact"
        run = self.store.generate(spec)
        returned = self.store.review(decide(run, action="reject", note="核对官网跟踪参数"))
        self.assertEqual("rejected", returned["drafts"][0]["status"])
        with self.assertRaises(engine.InputError):
            engine.export_copy(returned)
        released = engine.export_copy(self.store.review(decide(returned)))
        self.assertIn("lang=en&utm_source=instagram", released)
        self.assertIn("utm_content=instagram-v3#contact", released)
        self.assertNotIn("utm_medium=old", released)
        self.assertIn("共用简介链接仅支持渠道级归因", released)

    def test_compatible_model_uses_json_and_valid_references(self):
        spec = {**sample(), "mode": "model", "channels": ["instagram"]}
        obj = {"frames": [{"channel": "instagram", "title": "Planning a visit?", "intro": "Keep these notes handy.",
                           "cta": "Ask about booking.", "factIds": ["F02"]}]}
        def response(frame):
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(frame)}}]}).encode())
        with patch.dict("os.environ", {"MEDATLAS_MODEL": "fixture", "MEDATLAS_BASE_URL": "http://127.0.0.1:8100/v1"}):
            with patch("engine.urlopen", return_value=response(obj)) as mocked:
                result = engine.produce(spec)
                self.assertEqual("model", result["mode"])
                self.assertEqual(["F02"], result["drafts"][0]["factIds"])
                self.assertTrue(mocked.call_args.args[0].full_url.endswith("/v1/chat/completions"))
            obj["frames"][0]["factIds"] = ["invented"]
            with patch("engine.urlopen", return_value=response(obj)), self.assertRaises(engine.InputError):
                engine.produce(spec)

    def test_translation_guard_numbers_negation_and_language(self):
        from translation import _quality
        cases = [
            ("请提前2天确认预约。", "Confirm your appointment 2 days in advance.", True),
            ("请提前2天确认预约。", "Confirm your appointment 3 days in advance.", False),
            ("请提前2天确认预约。", "Confirm your appointment at least 2 days in advance.", False),
            ("无需提前预约。", "Book in advance.", False),
            ("可先确认预约。", "One can confirm the appointment first.", True),
            ("首次访问中国。", "A first visit to China.", True),
            ("服务台周日关闭。", "The service desk is closed on Monday.", False),
        ]
        for zh,en,ok in cases:
            with self.subTest(zh=zh,en=en):
                self.assertEqual(ok, _quality(zh, en, "zh-en",engine.BRIEF))

    def test_translation_preserves_contact_direction(self):
        from translation import _quality
        samples = [
            ("Ask us about planning your trip.", "问您关于行程规划的事。", False),
            ("Ask us about planning your trip.", "请向我们咨询您的行程安排。", True),
            ("Contact our team before travelling.", "出发前请联系我们的团队。", True),
            ("Tell us which language you prefer.", "请告诉我们您希望使用哪种语言。", True),
            ("We will contact you once your appointment is confirmed.", "我们会联系您以确认预约。", False),
            ("We will contact you once your appointment is confirmed.", "您的预约一经确认，我们将与您联系。", True),
        ]
        for en, zh, expected in samples:
            with self.subTest(en=en,zh=zh):
                self.assertEqual(expected,_quality(en,zh,"en-zh",engine.BRIEF))
        self.assertFalse(_quality("请联系我们。","We will contact you.","zh-en",engine.BRIEF))
        self.assertTrue(_quality("请联系我们。","Please contact us.","zh-en",engine.BRIEF))

    def test_import_bilingual_revision_lineage_and_idempotence(self):
        from translation import PARTS
        mapping = {"预约说明":"Appointment information", "请提前2天确认预约。":"Confirm your appointment 2 days in advance.",
                   "请提前3天确认预约。":"Confirm your appointment 3 days in advance.", "预约提示":"Booking reminder"}
        spec = {"brief":dict(engine.BRIEF),"channel":"instagram","sourceName":"编辑中文原文件","requestId":"imp-01",
                "zh":{"title":"预约说明","body":"请提前2天确认预约。","cta":""}}
        with patch("translation._model_segment", side_effect=lambda s, *args:mapping[s]) as model:
            j=self.store.generate(spec,importing=True)
            self.assertEqual(j["runId"],self.store.generate(spec,importing=True)["runId"])
            self.assertEqual(2,model.call_count)
            q={"runId":j["runId"],"channel":"instagram","version":1}
            self.assertEqual(spec["zh"],self.store.bilingual("read",q)["zh"])
            old = self.store.review(decide(j,version=1))
            self.assertEqual(2,old["drafts"][0]["bilingual"]["version"])
            q["version"]=2
            z={**spec["zh"],"body":"请提前3天确认预约。"}
            preview=self.store.bilingual("preview",{**q,"zh":z})
            self.assertEqual("",preview["en"]["cta"])
            self.assertEqual(3,model.call_count)
            apply={**q,"previewId":preview["previewId"],"en":{"body":"untrusted overwrite"}}
            result=self.store.bilingual("apply",apply)
            self.assertEqual(3,self.store.bilingual("apply",apply)["drafts"][0]["version"])
            d=result["drafts"][0]
            self.assertEqual("pending",d["status"])
            self.assertEqual(mapping[z["body"]],d["body"])
            self.assertIn("3",result["facts"][0]["en"])
            self.assertIn("2",result["sourceVersions"][0]["facts"][0]["en"])
            self.assertEqual(spec["zh"],result["importedSource"]["zh"])
            self.assertEqual(spec["zh"],d["bilingualHistory"][0]["zh"])
            with self.assertRaises(engine.InputError):
                engine.export_copy(result)
            release=self.store.review(decide(result,version=3))
            self.assertIn("3 days",engine.export_copy(release))
            q["version"]=4
            newer=self.store.bilingual("preview",{**q,"zh":{**z,"title":"预约提示"}})
            for k in ("body","cta"):
                self.assertEqual(newer["en"][k],d[k])
            self.assertEqual(4,model.call_count)
            self.store.review(decide(release,action="reject",version=4,note="重新复核"))
            with self.assertRaisesRegex(engine.InputError,"版本"):
                self.store.bilingual("apply",{**q,"previewId":newer["previewId"]})

    def test_old_run_read_uses_sources_and_does_not_reset_approval(self):
        j=self.store.generate(sample())
        # Simulate a persisted, pre-style run. Its editor-written heading is out of vocabulary,
        # and its source facts still use the previous bullet-list layout.
        def old_snapshot(run, db):
            d = run["drafts"][0]
            d["title"] = "Questions for the spring visitor orientation"
            d["body"] = "Notes for the spring visitors.\n\n" + "\n".join("• "+f["en"] for f in run["facts"])
            for key in ("copyStyle","length"):
                run["brief"].pop(key,None)
                d.pop(key,None)
            return run
        revised = self.store.update(j["runId"],old_snapshot)
        approved=self.store.review(decide(revised))
        q={"runId":j["runId"],"channel":"instagram","version":approved["drafts"][0]["version"]}
        def translated(s,*unused):
            return "编辑译文" + s[:2]
        with patch("translation._model_segment",side_effect=translated) as model:
            pair=self.store.bilingual("read",q)
            call_n=model.call_count
            self.assertGreater(call_n,0)
            self.assertIn("• "+engine.FACTS[0]["zh"],pair["zh"]["body"])
            self.assertEqual(pair,self.store.bilingual("read",q))
            self.assertEqual(call_n,model.call_count)
            still=self.store.get(j["runId"])["drafts"][0]
            self.assertEqual(approved["drafts"][0]["status"],still["status"])

    def test_risky_import_chinese_source_blocks_approval(self):
        spec={"brief":engine.BRIEF,"channel":"instagram","zh":{"body":"保证治愈。"}}
        with patch("translation._model_segment",return_value="General information."):
            run=self.store.generate(spec,importing=True)
        d=run["drafts"][0]
        self.assertTrue(any("中文原文" in f["snippet"] for f in d["findings"]))
        with self.assertRaisesRegex(engine.InputError,"阻断"):
            self.store.review(decide(run))
        with self.assertRaisesRegex(engine.InputError,"正文"):
            self.store.generate({**spec,"zh":{"title":"标题","body":" "}},importing=True)

    def test_all_genres_and_lengths_use_actual_evidence(self):
        import editorial
        from domain_sections import evidence_sections
        defaults=engine.bootstrap()
        self.assertEqual(6,len(defaults["copyStyles"]))
        self.assertEqual(3,len(defaults["lengths"]))
        for style in editorial.STYLES:
            for length,(low,high) in editorial.RANGES.items():
                request={**sample(),"brief":{**engine.BRIEF,"copyStyle":style,"length":length}}
                run=engine.produce(request)
                for draft in run["drafts"]:
                    with self.subTest(style=style,length=length,channel=draft["channel"]):
                        self.assertLessEqual(low,draft["wordCount"])
                        self.assertLessEqual(draft["wordCount"],high)
                        joined="\n\n".join([draft["title"],draft["body"],draft["cta"]])
                        self.assertEqual(len(joined),draft["characterCount"])
                        self.assertFalse(draft["findings"])
                        self.assertTrue(draft["factIds"])
                        if draft["channel"]=="instagram":
                            self.assertLessEqual(len(joined),2200)
                        if length!="short":
                            domain=evidence_sections(style,run["facts"])
                            self.assertTrue(any(block[2] in draft["body"] for block in domain))
        source=engine.produce({**sample(),"facts":[{"id":"Z","en":"The desk can explain which entrance is accessible.","zh":"服务台可说明无障碍入口。","source":"入口说明"}]})
        for d in source["drafts"]:
            self.assertEqual(["Z"],d["factIds"])
            self.assertIn("access",d["body"])
            self.assertNotIn(engine.FACTS[0]["en"],d["body"])

    def test_style_and_instagram_review_constraints(self):
        import editorial
        for changes in [{"copyStyle":"unsupported"},{"length":"longer"}]:
            with self.assertRaises(engine.InputError):
                engine.produce({**sample(),"brief":{**engine.BRIEF,**changes}})
        j=self.store.generate(sample())
        draft=j["drafts"][0]
        edit=self.store.review(decide(j,action="save",body=draft["body"]+" Additional information."*110))
        self.assertTrue(any("2200" in f["reason"] for f in edit["drafts"][0]["findings"]))
        with self.assertRaisesRegex(engine.InputError,"阻断"):
            self.store.review(decide(edit))
        b=dict(engine.BRIEF,copyStyle="referral",topic="肿瘤第二意见")
        s=[{"zh":"可咨询肿瘤专科第二意见。","en":"The service desk answers questions about an oncology second opinion."}]
        bank=editorial.frame_options(b,"linkedin",s)
        good=bank["titles"][0][0]
        self.assertIn("oncology second opinion",good)
        self.assertTrue(editorial.grounded_frame(good,bank["intros"][0][0],bank,[s[0]["en"]],b["institutionEn"]))
        self.assertFalse(editorial.grounded_frame("How do referrals reach a cancer center?",bank["intros"][0][0],bank,[s[0]["en"]],b["institutionEn"]))
        self.assertFalse(editorial.grounded_frame("Can my cancer center provide a second opinion?",bank["intros"][0][0],bank,[s[0]["en"]],b["institutionEn"]))

    def test_referral_prevents_unsuitable_free_framing_in_both_model_modes(self):
        import editorial
        chosen="communication"
        bad={"title":"What should teams do when handover oncology second opinion records?",
             "intro":"Before sending a second opinion, the institution recommends these steps for coordination.",
             "focus":chosen}
        brief={**engine.BRIEF,"copyStyle":"referral","topic":"肿瘤专科第二意见","length":"deep"}
        facts=[{"id":"S","zh":"服务台可说明肿瘤第二意见流程。","en":"The desk can explain the process for an oncology second opinion.","source":"资料"}]
        bank=editorial.frame_options(brief,"linkedin",facts)
        for mode in ("model","ondevice"):
            with self.subTest(mode=mode), patch("engine.modes",return_value=["local",mode]), patch("engine.model_frames",return_value={"linkedin":{**bad,"cta":"Ask about the referral process.","factIds":["S"]}}), patch("ondevice.adapter.frames",return_value=[bad]):
                j=engine.produce({"brief":brief,"facts":facts,"channels":["linkedin"],"mode":mode})
                d=j["drafts"][0]
                self.assertIn(d["title"], dict(bank["titles"]))
                self.assertIn(d["body"].split("\n\n")[0],dict(bank["intros"]))
                self.assertEqual({"title":"reviewed","intro":"reviewed"},d["frameSource"])
                self.assertEqual(editorial.focus_choices("referral")[chosen],d["editorialFocus"])

    def test_http_real_routes(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        httpd.store = self.store
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        base = f"http://127.0.0.1:{httpd.server_port}"
        def post(path, payload):
            req = Request(base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            with urlopen(req) as response:
                return json.load(response)
        with urlopen(base + "/api/bootstrap") as r:
            self.assertIn("local", json.load(r)["availableModes"])
        run = post("/api/generate", sample())
        url = base + "/api/runs/" + run["runId"] + "/export"
        with self.assertRaises(HTTPError) as error:
            urlopen(url)
        self.assertEqual(409, error.exception.code)
        post("/api/review", decide(run))
        with urlopen(url) as r:
            self.assertIn("attachment", r.headers["Content-Disposition"])
            self.assertIn("Instagram", r.read().decode())
        with urlopen(base + "/api/runs") as r:
            self.assertEqual(run["runId"], json.load(r)["runs"][0]["runId"])


if __name__ == "__main__":
    unittest.main()
