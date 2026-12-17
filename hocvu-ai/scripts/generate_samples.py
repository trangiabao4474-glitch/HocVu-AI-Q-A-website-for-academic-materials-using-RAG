"""Regenerate optional demo copies without modifying the frozen benchmark PDFs."""

import argparse
import json
import os
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--font", type=Path, default=Path(os.getenv("WINDIR", ".")) / "Fonts/arial.ttf"
    )
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/generated")
    args = parser.parse_args()
    if not args.font.is_file():
        parser.error("Pass --font with the path to a Vietnamese TrueType font")
    args.output.mkdir(parents=True, exist_ok=True)
    specs = json.loads((ROOT / "data/sample-source.json").read_text(encoding="utf8"))
    for spec in specs:
        destination = args.output / spec["filename"]
        if destination.exists():
            raise FileExistsError(
                f"Refusing to overwrite {destination}. Choose another --output."
            )
        with pymupdf.open() as doc:
            for number, section in enumerate(spec["pages"], 1):
                page = doc.new_page()
                page.insert_font(fontname="VN", fontfile=str(args.font))
                page.insert_text(
                    (50, 35),
                    "DỮ LIỆU MINH HỌA · HOCVU AI",
                    fontname="VN",
                    fontsize=10,
                    color=(0.18, 0.34, 0.9),
                )
                page.insert_text((50, 80), spec["title"], fontname="VN", fontsize=14)
                page.insert_text(
                    (50, 103),
                    spec["code"] + " · " + spec["effectiveDate"],
                    fontname="VN",
                    fontsize=9,
                )
                body = "\n\n".join([section["heading"], *section["paragraphs"]])
                space = page.insert_textbox(
                    (50, 130, 545, 760),
                    body,
                    fontname="VN",
                    fontsize=11,
                    lineheight=1.45,
                )
                if space < 0:
                    raise ValueError(
                        "Text does not fit the page. Choose a narrower font."
                    )
                page.insert_text(
                    (470, 795),
                    f"Trang {number} / {len(spec['pages'])}",
                    fontname="VN",
                    fontsize=10,
                )
            doc.subset_fonts()
            doc.save(destination, garbage=4, deflate=True)
            print(destination.name)


if __name__ == "__main__":
    main()
