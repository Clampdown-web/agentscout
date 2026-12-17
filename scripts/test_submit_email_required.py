#!/usr/bin/env python3
"""Maker email is mandatory on the submit form (TASK-43).

The generated submit.html must carry a required email input with no
"(optional)" on its label, the inline JS must reject a missing/invalid
email in every mode (new, update, prompt), and the builder source and
privacy copy must agree.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SubmitEmailRequiredTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.submit = (ROOT / "submit.html").read_text(encoding="utf-8")
        cls.builder = (ROOT / "build_tasks.py").read_text(encoding="utf-8")
        cls.privacy = (ROOT / "privacy.html").read_text(encoding="utf-8")

    def test_email_input_is_required(self):
        m = re.search(r'<input id="email"[^>]*>', self.submit)
        self.assertIsNotNone(m)
        self.assertIn(" required", m.group(0))
        self.assertIn('aria-required="true"', m.group(0))

    def test_email_label_not_optional(self):
        m = re.search(r'for="email">(.*?)</label>', self.submit)
        self.assertIsNotNone(m)
        self.assertNotIn("(optional)", m.group(1))
        self.assertIn("(required)", m.group(1))

    def test_js_rejects_missing_and_invalid_email_all_modes(self):
        # Prompt mode and tool/update mode each check missing then invalid.
        self.assertEqual(self.submit.count('!m?"Please add your maker email."'), 2)
        self.assertEqual(self.submit.count('"Please add a valid email."'), 2)
        self.assertNotIn('nlOpt==="yes"&&!m', self.submit)

    def test_builder_source_requires_email(self):
        self.assertIn('f("email",', self.builder)
        self.assertNotIn('"Your email (maker)","email",False', self.builder)
        self.assertIn('"email",True', self.builder)

    def test_privacy_copy_says_email_required(self):
        self.assertIn("your email address (required", self.privacy)
        self.assertNotIn("if you left an email", self.privacy)


if __name__ == "__main__":
    unittest.main()
