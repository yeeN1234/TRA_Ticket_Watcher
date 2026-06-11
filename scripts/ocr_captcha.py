from __future__ import annotations

import argparse
from pathlib import Path

import ddddocr


def recognize(path: Path) -> str:
    ocr = ddddocr.DdddOcr(show_ad=False)
    image = path.read_bytes()
    return ocr.classification(image)


def main() -> None:
    parser = argparse.ArgumentParser(description="OCR a captured captcha image.")
    parser.add_argument(
        "image",
        nargs="?",
        default="data/captcha/latest.png",
        help="Path to captcha image. Defaults to data/captcha/latest.png",
    )
    args = parser.parse_args()

    path = Path(args.image)
    if not path.exists():
        raise SystemExit(f"image not found: {path}")

    print(recognize(path))


if __name__ == "__main__":
    main()
