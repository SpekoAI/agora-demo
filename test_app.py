"""Exercise the real SDK builder and token generator without making paid calls."""

import unittest
from unittest.mock import patch

from agora_agent.agents.client import AgentsClient

from app import create_app


class VoiceDemoTests(unittest.TestCase):
    def setUp(self):
        self.browser = create_app("a" * 32, "b" * 32, "fake-speko-key").test_client()

    def post(self, path, data=None):
        return self.browser.post(path, json=data or {}, headers={"Origin": "http://localhost"})

    @patch.object(AgentsClient, "stop")
    @patch.object(AgentsClient, "start")
    def test_call(self, start, stop):
        start.return_value.agent_id = "demo-agent"
        join = self.post("/join")
        room = join.json
        self.assertNotEqual(room["channel"], self.post("/join").json["channel"])
        self.assertEqual(join.headers["Cache-Control"], "no-store")
        self.assertTrue(room["token"])
        result = self.post("/start", {"ticket": room["ticket"]})
        self.assertEqual(result.status_code, 200)
        for response in (join, result):
            self.assertNotIn(b"fake-speko-key", response.data)
            self.assertNotIn(b"b" * 32, response.data)

        props = start.call_args.kwargs["properties"].model_dump(exclude_none=True)
        self.assertEqual(props["channel"], room["channel"])
        self.assertEqual(props["remote_rtc_uids"], [str(room["uid"])])
        self.assertNotEqual(props["agent_rtc_uid"], str(room["uid"]))
        self.assertEqual(props["asr"]["vendor"], "speko")
        self.assertEqual(props["tts"]["vendor"], "speko")
        self.assertEqual(props["tts"]["params"]["sample_rate"], 16000)
        self.assertEqual(props["llm"]["url"], "https://router.speko.dev/v1/chat/completions")
        self.assertEqual(props["llm"]["params"]["model"], "auto")
        for config in (props["asr"]["params"], props["llm"], props["tts"]["params"]):
            self.assertEqual(config["api_key"], "fake-speko-key")

        self.assertEqual(self.post("/stop", result.json).status_code, 204)
        self.assertEqual(stop.call_args.args, ("a" * 32, "demo-agent"))

    def test_reject_foreign_origin_and_invalid_tickets(self):
        response = self.browser.post("/join", json={}, headers={"Origin": "https://example.org"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.post("/start", {"ticket": "invalid"}).status_code, 400)
        self.assertEqual(self.post("/stop", self.post("/join").json).status_code, 400)

    @patch.object(AgentsClient, "start", side_effect=RuntimeError("fake-speko-key"))
    def test_provider_errors_are_private(self, start):
        result = self.post("/start", self.post("/join").json)
        self.assertEqual(result.status_code, 502)
        self.assertNotIn(b"fake-speko-key", result.data)
