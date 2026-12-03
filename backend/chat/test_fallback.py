from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from .models import Conversation
from .services import llm
from .services.llm import LLMError

User = get_user_model()


class ModelFallbackTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("fallback_user", "f@x.com", "S3cure-pass-99")
        self.client.force_authenticate(self.user)
        env = patch.dict("os.environ", {"GEMINI_API_KEY": "test-key", "OPENAI_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)
        self.conv = Conversation.objects.create(user=self.user)

    def _send(self):
        return self.client.post(f"/api/conversations/{self.conv.id}/send/", {"content": "hello"})

    @patch("chat.views.generate_reply", side_effect=[LLMError("slow"), "backup reply"])
    def test_uses_next_model_when_first_fails(self, mock):
        res = self._send()
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["assistant_message"]["content"], "backup reply")
        self.assertFalse(res.data["assistant_message"]["is_fallback"])
        self.assertEqual(mock.call_count, 2)
        first, second = mock.call_args_list
        self.assertNotEqual(first.kwargs["model"], second.kwargs["model"])

    @patch("chat.views.generate_reply", side_effect=LLMError("down"))
    def test_friendly_message_when_every_model_fails(self, mock):
        res = self._send()
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.data["assistant_message"]["is_fallback"])
        self.assertEqual(mock.call_count, 3)  # the chosen model plus two backups


class PostRetryTests(SimpleTestCase):
    @patch("chat.services.llm.time.sleep")
    @patch("chat.services.llm.requests.post")
    def test_single_attempt_gives_up_at_once(self, post, sleep):
        post.return_value = Mock(status_code=503, text="high demand")
        with self.assertRaises(LLMError):
            llm._post("http://example.test", {}, {}, attempts=1)
        self.assertEqual(post.call_count, 1)
        sleep.assert_not_called()

    @patch("chat.services.llm.time.sleep")
    @patch("chat.services.llm.requests.post")
    def test_default_retries_once_then_succeeds(self, post, sleep):
        ok = Mock(status_code=200)
        ok.json.return_value = {"ok": True}
        post.side_effect = [Mock(status_code=503, text="busy"), ok]
        self.assertEqual(llm._post("http://example.test", {}, {}), {"ok": True})
        self.assertEqual(post.call_count, 2)