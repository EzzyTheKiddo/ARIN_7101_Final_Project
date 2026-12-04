"""Offline tests for local configuration and single-attempt Qwen transport."""

from contextlib import closing
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import quote

import m4_qwen_client as client


class QwenClientTests(unittest.TestCase):
    def test_workspace_path_is_normalized_and_key_has_no_repr(self):
        key = "offline-test-key"
        with TemporaryDirectory() as directory:
            env = Path(directory) / ".env"
            env.write_text(
                "DASHSCOPE_API_KEY=" + key + "\n"
                "DASHSCOPE_BASE_URL=https://llm-test.cn-hongkong.maas.aliyuncs.com/api/v1\n",
                encoding="utf-8",
            )
            pinned = client.load_settings(env)
        self.assertEqual(pinned.base_url, "https://llm-test.cn-hongkong.maas.aliyuncs.com/compatible-mode/v1")
        self.assertNotIn(key, repr(pinned))

    def test_non_official_endpoint_is_rejected_without_echoing_secret(self):
        key = "offline-test-key"
        for url in (
            "http://cn-hongkong.dashscope.aliyuncs.com",
            "https://cn-hongkong.dashscope.aliyuncs.com.example",
            "https://cn-hongkong.dashscope.aliyuncs.com@unrelated.example",
            "https://dashscope.aliyuncs.com",
            "https://cn-hongkong.dashscope.aliyuncs.com:444",
            "https://cn-hongkong.dashscope.aliyuncs.com?secret=" + key,
        ):
            with self.subTest(url=url.replace(key, "[hidden]")), self.assertRaises(client.ConfigurationError) as err:
                client.Settings(url, key)
            self.assertNotIn(key, str(err.exception))

    def test_response_echo_redaction_includes_encoded_key(self):
        key = "offline+test"
        data = {
            "model": client.MODEL, "usage": {"prompt_tokens": 61, "completion_tokens": 11},
            "choices": [{"message": {"content": key + " " + quote(key, safe="")}, "finish_reason": "stop"}],
        }
        with patch.object(client, "_post", return_value=(200, json.dumps(data).encode())) as post:
            response = client.send_request(client.Settings(client.DEFAULT_BASE_URL, key), [])
        post.assert_called_once()
        self.assertEqual(response["status"], "ok")
        self.assertEqual(response["content"], "[REDACTED] [REDACTED]")
        self.assertEqual(response["usage"], data["usage"])
        self.assertNotIn(key, repr(response))

    def test_connection_failure_does_not_send_twice(self):
        connection = MagicMock()
        connection.getresponse.side_effect = http.client.RemoteDisconnected("offline")
        settings = client.Settings(client.DEFAULT_BASE_URL, "offline-test-key")
        messages = [{"role": "user", "content": "Return JSON."}]
        with patch.object(client, "_connection_for", return_value=connection):
            record = client.send_request(settings, messages)
        self.assertEqual(record["status"], "transport_error")
        connection.request.assert_called_once()
        connection.close.assert_called_once()
        api_payload = json.loads(connection.request.call_args.kwargs["body"])
        self.assertEqual(api_payload["model"], client.MODEL)
        self.assertEqual(api_payload["max_completion_tokens"], 32)
        self.assertIs(api_payload["enable_thinking"], False)
        self.assertEqual(api_payload["response_format"], {"type": "json_object"})

    def test_http_errors_are_unsuccessful_without_raw_provider_message(self):
        key = "offline-test-key"
        error = json.dumps({"error": {"code": "RateLimitExceeded", "message": key}}).encode()
        with patch.object(client, "_post", return_value=(429, error)):
            record = client.send_request(client.Settings(client.DEFAULT_BASE_URL, key), [])
        self.assertEqual(record["http_status"], 429)
        self.assertEqual(record["status"], "http_error")
        self.assertEqual(record["error_code"], "RateLimitExceeded")
        self.assertIsNone(record["raw_response"])
        self.assertNotIn(key, repr(record))

    def test_same_thread_reuses_https_proxy_tunnel(self):
        fake_local = SimpleNamespace()
        host = "llm-test.cn-hongkong.maas.aliyuncs.com"
        with patch.object(client, "getproxies", return_value={"https": "http://proxy.example:8888"}), \
                patch.object(client, "proxy_bypass", return_value=False), \
                patch.object(client, "_CONNECTION", fake_local), \
                patch.object(client.http.client.HTTPConnection, "connect"), \
                closing(client._connection_for(host)) as connection:
            self.assertIs(client._connection_for(host), connection)
            self.assertEqual((connection.host, connection.port), ("proxy.example", 8888))
            self.assertEqual((connection._tunnel_host, connection._tunnel_port), (host, 443))


if __name__ == "__main__":
    unittest.main()
