#!/usr/bin/env python3
"""Make one WAV per test sentence with any text-to-speech command, for score.py.

The command is a template: {text_file} is a UTF-8 file holding the sentence, {out} the WAV to
write. The text goes through a file so quotes and dashes reach the system untouched.

    # macOS's own Norwegian voice (Bokmål), as a baseline
    python synth.py --out runs/nora \\
      --cmd 'say -v Nora -f {text_file} -o {out} --file-format=WAVE --data-format=LEI16@22050'
"""
from __future__ import annotations

import argparse
import csv
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score import load_sentences  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cmd", required=True, help="command template with {text_file} and {out}")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--set", default="dev", choices=["dev", "heldout", "all"],
                    help="dev: the public sentences; heldout: the held-back ones (where they are kept); all: both")
    ap.add_argument("--sentences", type=Path, help="another sentence file instead of --set")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    rows = load_sentences(a.set, a.sentences)
    with tempfile.TemporaryDirectory() as tmp:
        for row in rows:
            text_file = Path(tmp) / f"{row['id']}.txt"
            text_file.write_text(row["text"] + "\n", encoding="utf-8")
            out = a.out / f"{row['id']}.wav"
            cmd = a.cmd.format(text_file=shlex.quote(str(text_file)), out=shlex.quote(str(out)))
            subprocess.run(cmd, shell=True, check=True)
    print(f"{len(rows)} files in {a.out}")


if __name__ == "__main__":
    main()
