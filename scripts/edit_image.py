#!/usr/bin/env python3
"""Edit images with gpt-image-2 directly through Codex Responses."""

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
    image_file_to_data_url,
    post_responses_stream,
    resolve_size,
)


def edit_image(
    prompt: str,
    image_paths: list[str],
    mask_path: str | None,
    size: str,
    ratio: str | None,
    quality: str,
    background: str,
    moderation: str,
    output_format: str,
    output_compression: int,
) -> list[bytes]:
    resolved_size = resolve_size(size, ratio)
    image_urls = [image_file_to_data_url(path) for path in image_paths]
    tool: dict[str, object] = {
        "type": "image_generation",
        "action": "edit",
        "model": DEFAULT_IMAGE_TOOL_MODEL,
        "size": resolved_size,
        "quality": quality,
        "background": background,
        "output_format": output_format,
        "moderation": moderation,
    }
    if output_format in {"jpeg", "webp"}:
        tool["output_compression"] = output_compression
    if mask_path:
        tool["input_image_mask"] = {"image_url": image_file_to_data_url(mask_path)}

    print(f"Editing {len(image_paths)} image(s) @ {resolved_size}, quality={quality}, bg={background}")
    print(f"Prompt: {prompt[:160]}{'...' if len(prompt) > 160 else ''}")
    started = time.time()
    event = post_responses_stream(build_image_request(prompt, tool, images=image_urls))
    image_response = extract_images(event, response_format="b64_json")
    images = decode_image_items(image_response)
    print(f"Edited {len(images)} image(s) in {time.time() - started:.1f}s")
    return images


def main() -> None:
    parser = argparse.ArgumentParser(description="Edit images with gpt-image-2 without CLIProxyAPI")
    parser.add_argument("prompt", help="edit instruction")
    parser.add_argument("--image", "-i", action="append", required=True, help="source image; can repeat")
    parser.add_argument("--mask", "-m", default=None, help="optional mask image")
    parser.add_argument("--size", "-s", default="1k", help="auto, 1k, 2k, 4k, or valid WxH")
    parser.add_argument("--ratio", "-r", default=None, help="aspect ratio for shorthand sizes")
    parser.add_argument("--quality", "-q", default="medium", choices=["low", "medium", "high"])
    parser.add_argument("--bg", "--background", default="auto", choices=["opaque", "auto"])
    parser.add_argument("--moderation", default="auto", choices=["auto", "low"])
    parser.add_argument("--format", "-f", default="png", choices=["png", "webp", "jpeg"])
    parser.add_argument("--compression", type=int, default=100, help="0-100 for jpeg/webp")
    parser.add_argument("--output", "-o", default=None, help="output file path")
    parser.add_argument("--output-dir", default=None, help="output directory for multiple results")
    args = parser.parse_args()

    for image in args.image:
        if not Path(image).expanduser().is_file():
            print(f"Error: image not found: {image}", file=sys.stderr)
            sys.exit(1)
    if args.mask and not Path(args.mask).expanduser().is_file():
        print(f"Error: mask not found: {args.mask}", file=sys.stderr)
        sys.exit(1)

    try:
        images = edit_image(
            prompt=args.prompt,
            image_paths=args.image,
            mask_path=args.mask,
            size=args.size,
            ratio=args.ratio,
            quality=args.quality,
            background=args.bg,
            moderation=args.moderation,
            output_format=args.format,
            output_compression=args.compression,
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

    out_dir = Path(args.output_dir or "/tmp/gpt-image-2-skill-edits").expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    for i, img in enumerate(images):
        out_path = out_dir / f"edit_{ts}_{i}.{ext}"
        out_path.write_bytes(img)
        print(f"Saved: {out_path} ({len(img) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
