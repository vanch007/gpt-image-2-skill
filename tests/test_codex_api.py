#!/usr/bin/env python3

from __future__ import annotations

import base64
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from codex_api import CodexAPIError, decode_image_items, extract_images, resolve_size


class CodexAPITest(unittest.TestCase):
    def test_4k_16_9_maps_to_supported_size(self) -> None:
        self.assertEqual(resolve_size("4k", "16:9"), "3840x2160")

    def test_rejects_4096_edge(self) -> None:
        with self.assertRaisesRegex(ValueError, "Maximum edge length"):
            resolve_size("4096x2304", None)

    def test_extracts_images_from_completed_sse_payload(self) -> None:
        raw = base64.b64encode(b"fake-image").decode("ascii")
        event = {
            "type": "response.completed",
            "response": {
                "created_at": 123,
                "output": [
                    {
                        "type": "image_generation_call",
                        "result": raw,
                        "output_format": "png",
                        "size": "1024x1024",
                    }
                ],
            },
        }
        out = extract_images(event)
        self.assertEqual(out["created"], 123)
        self.assertEqual(out["size"], "1024x1024")
        self.assertEqual(decode_image_items(out), [b"fake-image"])

    def test_missing_image_output_is_error(self) -> None:
        with self.assertRaises(CodexAPIError):
            extract_images({"type": "response.completed", "response": {"output": []}})


if __name__ == "__main__":
    unittest.main()
