#!/usr/bin/env python3
"""Generate images with gpt-image-2 directly through Codex Responses."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from codex_api import (
    DEFAULT_IMAGE_TOOL_MODEL,
    CodexAPIError,
    build_image_request,
    decode_image_items,
    extract_images,
    post_responses_stream,
    resolve_size,
)


def generate(
    prompt: str,
    size: str,
    ratio: str | None,
    quality: str,
    background: str,
    moderation: str,
    output_format: str,
    output_compression: int,
    n: int,
) -> list[bytes]:
    resolved_size = resolve_size(size, ratio)
    tool: dict[str, object] = {
        "type": "image_generation",
        "action": "generate",
        "model": DEFAULT_IMAGE_TOOL_MODEL,
        "size": resolved_size,
        "quality": quality,
        "background": background,
        "output_format": output_format,
        "moderation": moderation,
    }
    if output_format in {"jpeg", "webp"}:
        tool["output_compression"] = output_compression
    if n > 1:
        tool["partial_images"] = 0

    print(f"Generating {n} image(s) @ {resolved_size}, quality={quality}, bg={background}, format={output_format}")
    print(f"Prompt: {prompt[:160]}{'...' if len(prompt) > 160 else ''}")
    started = time.time()

    images: list[bytes] = []
    for _ in range(n):
        event = post_responses_stream(build_image_request(prompt, tool))
        image_response = extract_images(event, response_format="b64_json")
        images.extend(decode_image_items(image_response))

    print(f"Generated {len(images)} image(s) in {time.time() - started:.1f}s")
    return images


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate images with gpt-image-2 without CLIProxyAPI")
    parser.add_argument("prompt", help="Image prompt")
    parser.add_argument("--size", "-s", default="1k", help="auto, 1k, 2k, 4k, or valid WxH")
    parser.add_argument("--ratio", "-r", default=None, help="1:1, 4:3, 3:4, 16:9, 9:16, 3:2, 2:3, 4:5, 5:4, 21:9")
    parser.add_argument("--quality", "-q", default="medium", choices=["low", "medium", "high"])
    parser.add_argument("--bg", "--background", default="auto", choices=["opaque", "auto"])
    parser.add_argument("--moderation", default="auto", choices=["auto", "low"])
    parser.add_argument("--format", "-f", default="png", choices=["png", "webp", "jpeg"])
    parser.add_argument("--compression", type=int, default=100, help="0-100 for jpeg/webp")
    parser.add_argument("-n", type=int, default=1, help="number of images")
    parser.add_argument("--output", "-o", default=None, help="output file path for one image")
    parser.add_argument("--output-dir", default=None, help="output directory for multiple images")
    args = parser.parse_args()

    try:
        images = generate(
            prompt=args.prompt,
            size=args.size,
            ratio=args.ratio,
            quality=args.quality,
            background=args.bg,
            moderation=args.moderation,
            output_format=args.format,
            output_compression=args.compression,
            n=args.n,
        )
    except (CodexAPIError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if not images:
        print("Error: no images returned", file=sys.stderr)
        sys.exit(1)

    ext = args.format
    if args.output and len(images) == 1:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(images[0])
        print(f"Saved: {out_path} ({len(images[0]) / 1024:.0f} KB)")
        return

    out_dir = Path(args.output_dir or "/tmp/gpt-image-2-skill-images").expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    for i, img in enumerate(images):
        out_path = out_dir / f"gen_{ts}_{i}.{ext}"
        out_path.write_bytes(img)
        print(f"Saved: {out_path} ({len(img) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
