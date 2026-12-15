import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import ai


class ProviderConfigTests(unittest.TestCase):
    def setting(self, values):
        return lambda name: values.get(name)

    def test_gemini_key_uses_compatible_endpoint(self):
        config = ai.configure(self.setting({"GEMINI_API_KEY": "gemini-secret"}))
        self.assertEqual(config.provider, "gemini")
        self.assertEqual(config.model, "gemini-3.5-flash-lite")
        self.assertEqual(config.base_url, "https://generativelanguage.googleapis.com/v1beta/openai/")

    def test_groq_key_uses_compatible_endpoint(self):
        config = ai.configure(self.setting({"GROQ_API_KEY": "groq-secret", "GROQ_MODEL": "custom-model"}))
        self.assertEqual(config.provider, "groq")
        self.assertEqual(config.model, "custom-model")
        self.assertEqual(config.base_url, "https://api.groq.com/openai/v1")

    def test_explicit_provider_does_not_use_another_key(self):
        with self.assertRaisesRegex(ValueError, "GROQ_API_KEY"):
            ai.configure(self.setting({"AI_PROVIDER": "groq", "GEMINI_API_KEY": "gemini-secret"}))

    def test_legacy_compatible_provider(self):
        config = ai.configure(self.setting({
            "AI_PROVIDER": "openai", "OPENAI_API_KEY": "openai-secret",
            "OPENAI_BASE_URL": "https://api.deepseek.com", "OPENAI_MODEL": "deepseek-chat",
        }))
        self.assertEqual(config.base_url, "https://api.deepseek.com")
        self.assertEqual(config.model, "deepseek-chat")

    def test_without_key(self):
        self.assertIsNone(ai.configure(self.setting({})))

    def test_ui_without_database_writes_or_api_calls(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fake", "GROQ_API_KEY": "test-key"}):
            with patch("db.init_db"):
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=10)
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertTrue(app.title)
        self.assertFalse(any("GROQ_API_KEY" in message.value for message in app.markdown))


if __name__ == "__main__":
    unittest.main()
