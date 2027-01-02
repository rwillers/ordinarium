"""Extract the New Coverdale Psalter, © 2019 Anglican Church in North America.

For authorized worship planning. Supply the fifth printing PDF locally.
PyMuPDF is needed only for extraction. To check the committed corpus run
python scripts/import_coverdale.py /path/to/book.pdf --check
"""

import argparse
import hashlib
import json
from pathlib import Path

SOURCE = "b304782a708be12220aab4cfc406a777ccf5eaf55fd02e39798c53701ebf4538"
TARGET = Path(__file__).resolve().parents[1] / "ordinarium" / "coverdale.json"


def extract(document):
    psalms = {}
    for page in range(270, 468):
        for block in document[page + 9].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    x, y = span["origin"]
                    # Exclude running footers and the parallel KJV on p. 295.
                    if y >= 500 or (page == 295 and x > 210):
                        continue
                    value = " ".join(span["text"].split())
                    if not value:
                        continue
                    size = round(span["size"], 1)
                    if size == 17:
                        if int(value) != len(psalms) + 1:
                            raise ValueError(f"Unexpected psalm on p. {page}")
                        verses = psalms[value] = []
                    elif size == 6.7:
                        if int(value) != len(verses) + 1:
                            raise ValueError(f"Unexpected verse on p. {page}")
                        verses.append([])
                    elif size == 11.5:
                        verses[-1].append(value)
                    elif size not in (8, 9.8, 12):
                        # Hebrew letters, Latin headings and Office headings.
                        raise ValueError(f"Unknown type size on p. {page}")
    corpus = {
        key: [" ".join(lines) for lines in verses] for key, verses in psalms.items()
    }
    all_verses = [v for verses in corpus.values() for v in verses]
    if (
        len(corpus) != 150
        or len(all_verses) != 2512
        or any(v.count(" * ") != 1 for v in all_verses)
    ):
        raise ValueError("Check psalm boundaries and half-verse marks.")
    return json.dumps(corpus, indent=2, ensure_ascii=False) + "\n"


def main():
    import fitz

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if hashlib.sha256(args.pdf.read_bytes()).hexdigest() != SOURCE:
        parser.error("Use the verified 2019 BCP fifth printing.")
    with fitz.open(args.pdf) as document:
        corpus = extract(document)
    if args.check:
        if TARGET.read_text(encoding="utf-8") != corpus:
            parser.error("Committed psalm text differs from the fifth printing.")
    else:
        TARGET.write_text(corpus, encoding="utf-8")


if __name__ == "__main__":
    main()
