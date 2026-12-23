"""The palette has to name commands that exist."""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        text = f.read()
    return text, json.loads(re.sub(r",(\s*[}\]])", r"\1", re.sub(r"(?m)^\s*//.*$", "", text)))


class Files(unittest.TestCase):
    def test_resources(self):
        with open(os.path.join(ROOT, "whatsapp_formatting.py"), encoding="utf-8") as f:
            code = f.read()
        commands = {re.sub(r"(?<!^)(?=[A-Z])", "_", c).lower() for c in re.findall(r"class (\w+)Command\(", code)}
        _, palette = load("Default.sublime-commands")
        for entry in palette:
            self.assertIn(entry["command"], commands)
