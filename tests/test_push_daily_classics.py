import contextlib
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest import mock

import push_daily_classics as pusher


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def make_valid_explanation():
    sections = [
        "【原文要义】" + "义" * 150,
        "【人生启迪】" + "悟" * 280,
        "【今日一事】" + "行" * 100,
        "【自省一问】" + "问" * 80,
    ]
    return "\n\n".join(sections)


class FakeGeminiResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")


class GeneratedContentValidationTests(unittest.TestCase):
    def test_accepts_valid_content_and_trims_whitespace(self):
        result = pusher.validate_generated_content({
            "translation": "  这是一段长度足够的现代白话译文。  ",
            "explanation": f"  {make_valid_explanation()}  "
        })

        self.assertIsNotNone(result)
        self.assertEqual(result["translation"], "这是一段长度足够的现代白话译文。")
        self.assertGreaterEqual(len(result["explanation"]), pusher.MIN_EXPLANATION_LENGTH)

    def test_rejects_wrong_types_and_short_explanation(self):
        self.assertIsNone(pusher.validate_generated_content([]))
        self.assertIsNone(pusher.validate_generated_content({
            "translation": ["不是字符串"],
            "explanation": "足够长" * 300
        }))
        self.assertIsNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": "过短"
        }))

    def test_rejects_excessively_long_explanation(self):
        self.assertIsNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": "长" * (pusher.MAX_EXPLANATION_LENGTH + 1)
        }))

    def test_requires_life_insight_sections_in_order(self):
        self.assertIsNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": "没有指定栏目。" + "解" * 700,
        }))
        self.assertIsNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": (
                "【人生启迪】" + "悟" * 300
                + "【原文要义】" + "义" * 200
                + "【今日一事】" + "行" * 100
                + "【自省一问】" + "问" * 100
            ),
        }))


    def test_accepts_relaxed_explanation_length_bounds(self):
        short_valid = "\n\n".join([
            "【原文要义】" + "义" * 100,
            "【人生启迪】" + "悟" * 180,
            "【今日一事】" + "行" * 80,
            "【自省一问】" + "问" * 60,
        ])
        long_valid = "\n\n".join([
            "【原文要义】" + "义" * 300,
            "【人生启迪】" + "悟" * 650,
            "【今日一事】" + "行" * 250,
            "【自省一问】" + "问" * 200,
        ])
        self.assertIsNotNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": short_valid,
        }))
        self.assertIsNotNone(pusher.validate_generated_content({
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": long_valid,
        }))


class GeminiRequestTests(unittest.TestCase):
    def test_uses_current_model_schema_and_api_key_header(self):
        generated = {
            "translation": "这是一段长度足够的现代白话译文。",
            "explanation": make_valid_explanation()
        }
        api_payload = {
            "candidates": [{
                "content": {
                    "parts": [{"text": json.dumps(generated, ensure_ascii=False)}]
                }
            }]
        }
        captured_request = None

        def fake_urlopen(request, timeout):
            nonlocal captured_request
            captured_request = request
            self.assertEqual(timeout, pusher.REQUEST_TIMEOUT_SECONDS)
            return FakeGeminiResponse(api_payload)

        with mock.patch("push_daily_classics.urllib.request.urlopen", side_effect=fake_urlopen):
            result = pusher.call_gemini_api("prompt", "system", ["secret-key"])

        self.assertEqual(result, generated)
        self.assertEqual(pusher.MODEL_CANDIDATES[0], "gemini-3.8-flash")
        self.assertIn("gemini-4-hydrogen", pusher.MODEL_CANDIDATES)
        self.assertIn("gemini-3.5-flash-lite", pusher.MODEL_CANDIDATES)
        self.assertIn(pusher.MODEL_CANDIDATES[0], captured_request.full_url)
        self.assertNotIn("secret-key", captured_request.full_url)
        self.assertEqual(captured_request.get_header("X-goog-api-key"), "secret-key")

        request_body = json.loads(captured_request.data.decode("utf-8"))
        generation_config = request_body["generationConfig"]
        self.assertEqual(generation_config["responseMimeType"], "application/json")
        self.assertEqual(generation_config["maxOutputTokens"], 8192)
        self.assertEqual(
            generation_config["responseSchema"]["required"],
            ["translation", "explanation"]
        )


class CommandLineTests(unittest.TestCase):
    def test_dry_run_does_not_send(self):
        output = io.StringIO()
        with (
            mock.patch("push_daily_classics.load_gemini_api_keys", return_value=[]),
            mock.patch("push_daily_classics.send_via_webhook") as send_mock,
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(io.StringIO())
        ):
            pusher.main(["--dry-run"])

        send_mock.assert_not_called()
        self.assertIn("DRY RUN: NO MESSAGE SENT", output.getvalue())

    def test_real_push_requires_gemini_key(self):
        with (
            mock.patch("push_daily_classics.load_gemini_api_keys", return_value=[]),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as raised
        ):
            pusher.main([])

        self.assertEqual(raised.exception.code, 1)


class TanjingDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (PROJECT_ROOT / "data" / "tanjing.json").open(encoding="utf-8") as source:
            cls.data = json.load(source)

    def test_has_all_ten_chapters_in_order(self):
        self.assertEqual(
            [chapter["title"] for chapter in self.data["chapters"]],
            [
                "自序品第一",
                "般若品第二",
                "决疑品第三",
                "定慧品第四",
                "妙行品第五",
                "忏悔品第六",
                "机缘品第七",
                "顿渐品第八",
                "护法品第九",
                "付嘱品第十",
            ],
        )

    def test_chapter_titles_are_not_embedded_in_paragraphs(self):
        text = "".join(
            paragraph
            for chapter in self.data["chapters"]
            for paragraph in chapter["paragraphs"]
        )
        for title in ("决疑品第三", "妙行品第五", "护法品第九"):
            self.assertNotIn(title, text)

    def test_reviewed_body_matches_snapshot(self):
        text = "".join(
            paragraph
            for chapter in self.data["chapters"]
            for paragraph in chapter["paragraphs"]
        )
        self.assertEqual(len(text), 24532)
        self.assertEqual(
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "0af388905e1c662246765ba62288030a407cdbe53fca859069e607ea31b7e0d1",
        )


class ZhonglunDataTests(unittest.TestCase):
    def test_is_registered_in_pusher_with_commentary_lineage(self):
        self.assertIn("zhong-lun.json", pusher.CLASSICS_FILES)
        self.assertIn("zhong-lun.json", pusher.BOOK_MASTERS)

    def test_has_preface_and_all_27_chapters_and_extracts_cleanly(self):
        with (PROJECT_ROOT / "data" / "zhong-lun.json").open(encoding="utf-8") as source:
            data = json.load(source)

        chapters = data["chapters"]
        self.assertEqual(len(chapters), 28)
        self.assertEqual(chapters[0]["title"], "釋僧叡序")
        self.assertEqual(chapters[1]["title"], "1 觀因緣品")
        self.assertEqual(chapters[-1]["title"], "27 觀邪見品")

        orig, _, _ = pusher.extract_meaningful_paragraph(chapters[1], 1)
        self.assertGreaterEqual(len(orig), 60)


class WorkflowTests(unittest.TestCase):
    def test_daily_schedule_is_enabled_for_real_push(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "daily_classics.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("schedule:", workflow)
        self.assertIn("cron: '27 23 * * *'", workflow)
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow)


if __name__ == "__main__":
    unittest.main()
