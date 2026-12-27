#!/usr/bin/env python3
"""Score a text-to-speech system on the Nynorsk test set (dev.tsv; heldout.tsv where it is kept).

The audio comes from any system: one WAV per sentence, named <id>.wav (make them with synth.py).
A Norwegian speech recognizer (NB-Whisper, Apache-2.0, asked for Nynorsk) writes down what it
hears, and that is compared with what a careful Nynorsk reader would say:

- WER and CER against the spoken reference (the best of its accepted readings);
- focus words: the words each sentence is there to test, found or not;
- Bokmål written: Bokmål forms in the free transcript where the text has the Nynorsk form;
- Nynorsk chosen (forced choice): for each word with a Bokmål twin, whether the audio fits the
  sentence with the Nynorsk word or the one with the Bokmål word better, by the recognizer's
  likelihood of each. This is the number to compare systems by.

Why both: asked for a free transcript, NB-Whisper writes Bokmål for plain Nynorsk speech
("Hvordan kan vi gjøre" for "korleis kan vi gjere"), so "Bokmål written" mostly measures the
recognizer. The forced choice asks it only which of two given sentences it heard, where the sound
decides. It is still a screen: calibrate on a human reading and judge by ear (README.md).

    python score.py --audio DIR [--set dev] [--out DIR] [--asr NbAiLab/nb-whisper-small]
    python score.py --transcripts DIR/transcripts.tsv   # score again without free transcription
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Nynorsk form -> Bokmål forms a reader (or a voice trained on Bokmål) slips in. Only words in the
# test set; a Bokmål form that is also correct Nynorsk is left out.
DRIFT = {
    "ikkje": ["ikke"], "eg": ["jeg"], "kva": ["hva"], "korleis": ["hvordan"], "kvifor": ["hvorfor"],
    "kven": ["hvem"], "kvar": ["hvor"], "berre": ["bare"], "nokre": ["noen"], "nokon": ["noen"],
    "noko": ["noe"], "heime": ["hjemme"], "heile": ["hele"], "saman": ["sammen"], "sjølv": ["selv"],
    "mykje": ["mye"], "meir": ["mer"], "no": ["nå"], "vanleg": ["vanlig"], "mogleg": ["mulig"],
    "venleg": ["vennlig"], "dei": ["de"], "kjem": ["kommer"], "fridomen": ["friheten"],
    "kjærleiken": ["kjærligheten"], "hennar": ["hennes"], "gjekk": ["gikk"], "fleire": ["flere"],
    "timar": ["timer"], "vore": ["vært"], "kyrkja": ["kirken", "kirka"], "vegen": ["veien"],
    "vegane": ["veiene"], "gutane": ["guttene"], "golvet": ["gulvet"], "framleis": ["fremdeles"],
    "lærarane": ["lærerne"], "elevane": ["elevene"], "eit": ["et"], "ein": ["en"], "ei": ["en"],
    "skreiv": ["skrev"], "frå": ["fra"], "vatn": ["vann"], "bilane": ["bilene"],
    "naboane": ["naboene"], "spørsmåla": ["spørsmålene"], "vanskelegare": ["vanskeligere"],
    "viktigare": ["viktigere"], "vere": ["være"], "vart": ["ble"], "borna": ["barna"],
    "medan": ["mens"], "tilboda": ["tilbudene"], "veke": ["uke"], "gjere": ["gjøre"],
    "betre": ["bedre"], "enno": ["ennå"], "teke": ["tatt"], "sommaren": ["sommeren"],
    "anna": ["annet"], "leikte": ["lekte"], "sjå": ["se"], "dagar": ["dager"], "seie": ["si"],
    "startar": ["starter"], "kostar": ["koster"], "prøvane": ["prøvene"], "opplæringa": ["opplæringen"],
    "vaksne": ["voksne"], "kjende": ["kjente"], "vite": ["vete"], "seljer": ["selger"],
    "dømes": ["eksempel"], "høgskulen": ["høyskolen"], "skulane": ["skolene"], "hausten": ["høsten"],
    "studiestader": ["studiesteder"], "fekk": ["fikk"], "samla": ["samlet"], "budde": ["bodde"],
    "eigne": ["egne"], "samandrag": ["sammendrag"], "vedteke": ["vedtatt"], "åleine": ["alene"],
    "stove": ["stue"], "heldt": ["holdt"], "visste": [], "regna": ["regnet"], "tek": ["tar"],
    "motteken": ["mottatt"], "søknaden": [], "spurde": ["spurte"], "auke": ["økning"],
    "assistentar": ["assistenter"], "syttande": ["syttende"], "femtande": ["femtende"],
    "kvart": ["hvert"], "fyrste": ["første"], "grunnlova": ["grunnloven"], "skriven": ["skrevet"],
    "låg": ["lå"], "las": ["leste"], "åt": ["spiste"], "sendt": [], "ringde": ["ringte"],
    "fall": ["falt"], "trass": ["tross"], "vêret": ["været"], "att": ["igjen"], "liknande": ["lignende"],
}


def load_sentences(name: str, path: Path | None = None) -> list[dict]:
    files = [path] if path else [HERE / f"{n}.tsv" for n in (["dev", "heldout"] if name == "all" else [name])]
    rows = []
    for f in files:
        if not f.exists():
            sys.exit(f"{f.name} isn't here: the held-out sentences are kept back; score them on request")
        rows += list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"))
    return rows


# how the recognizer writes some words that were read in full, abbreviations as it writes them
# (a voice spelling "t.d." letter by letter is heard as "T D", which must not pass as "til dømes")
SAME = {"andreplass": "andre plass", "tredjeplass": "tredje plass", "ca": "cirka", "jf": "jamfør",
        "nr": "nummer", "kl": "klokka", "td": "til dømes", "ma": "mellom anna", "ol": "og liknande",
        "osb": "og så bortetter", "dvs": "det vil seie"}


def norm(text: str, same: dict[str, str] | None = None) -> list[str]:
    """Lowercase words; punctuation and hyphens go (e-post = epost), decimal points too (14.30 = 1430).
    % is prosent, a dash between numbers a hyphen (2–1 = 2-1), and SAME's spellings the words read."""
    text = text.replace("%", " prosent").replace("‰", " promille")
    text = re.sub(r"(?<=\d)\s*[–—]\s*(?=\d)", "-", text)
    text = text.lower().replace("−", "-")
    # an abbreviation the recognizer writes with its dots (t.d., f.eks.) was heard as one: td, feks
    text = re.sub(r"\b([^\W\d_]{1,3})\.([^\W\d_]{1,3})\.", r"\1\2", text)
    text = re.sub(r"(?<=\d)[.,:](?=\d)", "", text)
    text = re.sub(r"(?<=\w)-(?=\w)", "", text)
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "", text)  # 1 200 = 1200
    same = SAME if same is None else same
    return [w for t in re.findall(r"[\wæøåéèêòóô]+", text) for w in same.get(t, t).split()]


def edits(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def score_row(row: dict, hyp: str) -> dict:
    h = norm(hyp)
    spoken = row["spoken"].split(" || ")
    # a hyphenated name heard as two words (Is-slottet, "Is slottet") is the same reading
    spoken += [r.replace("-", " ") for r in spoken if "-" in r]
    refs = [norm(r) for r in spoken]
    # the recognizer writes numbers as digits; the written text's abbreviations read as words
    # (t.d. = til dømes), so a voice spelling them out still loses
    if row["category"] in ("numbers", "abbreviations"):
        refs.append(norm(row["text"]))
    best = min(refs, key=lambda r: edits(r, h) / max(len(r), 1))
    wer = edits(best, h) / max(len(best), 1)
    rc, hc = " ".join(best), " ".join(h)
    cer = edits(list(rc), list(hc)) / max(len(rc), 1)
    focus = row["focus"].split()
    missed = [w for w in focus if w not in h]
    nn_words = set(norm(row["text"])) | {w for r in refs for w in r}
    drift = sorted({bm for nn, bms in DRIFT.items() if nn in nn_words for bm in bms
                    if bm in h and bm not in nn_words})
    flags = []
    if row["category"] == "abbreviations" and re.search(r"\b\w{1,4}\.(\w\.)*", hyp):
        flags.append("the recognizer wrote an abbreviation: listen")
    return {"id": row["id"], "category": row["category"], "text": row["text"], "heard": hyp.strip(),
            "wer": round(wer, 3), "cer": round(cer, 3), "focus": len(focus), "focus_missed": missed,
            "drift": drift, "flags": flags}


def transcribe(audio: Path, rows: list[dict], model: str) -> dict[str, str]:
    from transformers import pipeline

    repo, _, revision = model.partition("@")
    asr = pipeline("automatic-speech-recognition", model=repo, revision=revision or None, device="cpu")
    out = {}
    for i, row in enumerate(rows, 1):
        wav = audio / f"{row['id']}.wav"
        if not wav.exists():
            print(f"missing {wav.name}", file=sys.stderr)
            continue
        x = load16k(wav)
        out[row["id"]] = asr({"raw": x, "sampling_rate": 16000},
                             generate_kwargs={"language": "nn", "task": "transcribe"})["text"]
        print(f"{i}/{len(rows)} {row['id']}: {out[row['id']].strip()}", file=sys.stderr)
    return out


def sentence(words: list[str]) -> str:
    t = " ".join(words)
    return t[:1].upper() + t[1:] + "."


def forced(audio: Path, rows: list[dict], model: str) -> dict[str, list[dict]]:
    """Per sentence, for each Nynorsk word with a Bokmål twin: the recognizer's log-likelihood of the
    spoken reference with the Nynorsk word, less that with the Bokmål word swapped in (all its
    occurrences). Above 0: the audio fits Nynorsk better."""
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    repo, _, revision = model.partition("@")
    proc = WhisperProcessor.from_pretrained(repo, revision=revision or None)
    m = WhisperForConditionalGeneration.from_pretrained(repo, revision=revision or None).eval()
    proc.tokenizer.set_prefix_tokens(language="nn", task="transcribe", predict_timestamps=False)
    n_prefix = len(proc.tokenizer("").input_ids) - 1  # start, language, task, no timestamps

    def logp(enc, text: str) -> float:
        ids = torch.tensor([proc.tokenizer(text).input_ids])
        with torch.no_grad():
            out = m(encoder_outputs=enc, decoder_input_ids=ids[:, :-1]).logits.log_softmax(-1)
        lp = out[0].gather(1, ids[0, 1:, None])[:, 0]
        return float(lp[n_prefix - 1:].sum())

    result = {}
    for i, row in enumerate(rows, 1):
        wav = audio / f"{row['id']}.wav"
        if not wav.exists():
            continue
        words = norm(row["spoken"].split(" || ")[0])
        tests = [(nn, bm) for nn in dict.fromkeys(words) for bm in DRIFT.get(nn, [])[:1]]
        if not tests:
            continue
        feats = proc(load16k(wav), sampling_rate=16000, return_tensors="pt").input_features
        with torch.no_grad():
            enc = m.model.encoder(feats)
        base = logp(enc, sentence(words))
        result[row["id"]] = [{"nn": nn, "bm": bm, "margin": round(base - logp(enc, sentence(
            [bm if w == nn else w for w in words])), 2)} for nn, bm in tests]
        lost = [t["nn"] for t in result[row["id"]] if t["margin"] <= 0]
        print(f"forced {i}/{len(rows)} {row['id']}: Bokmål fits better for {', '.join(lost) or 'none'}", file=sys.stderr)
    return result


def load16k(wav: Path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    x, sr = sf.read(wav, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != 16000:
        g = np.gcd(sr, 16000)
        x = resample_poly(x, 16000 // g, sr // g).astype("float32")
    return x


def report(results: list[dict], label: str) -> str:
    cats: dict[str, list[dict]] = {}
    for r in results:
        cats.setdefault(r["category"], []).append(r)

    def line(name: str, rs: list[dict]) -> str:
        n = len(rs)
        wer = sum(r["wer"] for r in rs) / n
        cer = sum(r["cer"] for r in rs) / n
        f = sum(r["focus"] for r in rs)
        fm = sum(len(r["focus_missed"]) for r in rs)
        d = sum(len(r["drift"]) for r in rs)
        ft = [t for r in rs for t in r.get("forced", [])]
        fc = f"{sum(t['margin'] > 0 for t in ft) / len(ft):.0%} of {len(ft)}" if ft else "–"
        return f"| {name} | {n} | {wer:.1%} | {cer:.1%} | {(f - fm) / max(f, 1):.0%} | {d} | {fc} |"

    rows = [line(c, rs) for c, rs in cats.items()] + [line("**all**", results)]
    lost = [(r["id"], t) for r in results for t in r.get("forced", []) if t["margin"] <= 0]
    forced_lost = ("\n## Words where the audio fits Bokmål better\n\n| Id | Nynorsk | Bokmål | Margin |\n|---|---|---|---|\n"
                   + "\n".join(f"| {i} | {t['nn']} | {t['bm']} | {t['margin']} |" for i, t in sorted(lost, key=lambda x: x[1]["margin"]))
                   + "\n") if lost else ""
    worst = sorted(results, key=lambda r: (-len(r["drift"]), -r["wer"]))[:15]
    detail = "\n".join(f"| {r['id']} | {r['text']} | {r['heard']} | {r['wer']:.0%} | "
                       f"{', '.join(r['focus_missed']) or '–'} | {', '.join(r['drift']) or '–'} |" for r in worst)
    return f"""# Nynorsk test set: {label}

| Category | Sentences | WER | CER | Focus words written | Bokmål written | Nynorsk chosen |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}

WER, CER, focus words and Bokmål written come from the free transcript, which leans to Bokmål by
itself; numbers and abbreviations also accept the written text (digits; an abbreviation the
recognizer writes back, such as t.d., counts as the words read). Nynorsk chosen is the forced choice: the share of
words with a Bokmål twin where the audio fits the Nynorsk word better. A screen to listen from, not
a verdict (README.md).
{forced_lost}

## Sentences to listen to first

| Id | Text | Written down | WER | Focus words missed | Bokmål written |
|---|---|---|---|---|---|
{detail}
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", type=Path, help="folder of <id>.wav")
    ap.add_argument("--transcripts", type=Path, help="transcripts.tsv from an earlier run (skips the recognizer)")
    ap.add_argument("--out", type=Path, help="where to write transcripts.tsv, results.json, report.md")
    ap.add_argument("--asr", default="NbAiLab/nb-whisper-small", help="Hugging Face model, repo[@revision]")
    ap.add_argument("--label", help="the system's name in the report")
    ap.add_argument("--set", default="dev", choices=["dev", "heldout", "all"],
                    help="dev: the public sentences; heldout: the held-back ones (where they are kept); all: both")
    ap.add_argument("--sentences", type=Path, help="another sentence file instead of --set")
    ap.add_argument("--no-forced", action="store_true", help="skip the forced choice")
    a = ap.parse_args()
    rows = load_sentences(a.set, a.sentences)
    if a.transcripts:
        heard = {r["id"]: r["heard"] for r in csv.DictReader(open(a.transcripts, encoding="utf-8"), delimiter="\t")}
        out = a.out or a.transcripts.parent
    elif a.audio:
        heard = transcribe(a.audio, rows, a.asr)
        out = a.out or a.audio
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "transcripts.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["id", "heard"])
            w.writerows([k, v.strip()] for k, v in heard.items())
    else:
        ap.error("give --audio or --transcripts")
    out.mkdir(parents=True, exist_ok=True)
    audio = a.audio or (a.transcripts.parent if a.transcripts else None)
    fc = {} if a.no_forced or not audio else forced(audio, rows, a.asr)
    results = [{**score_row(r, heard[r["id"]]), "forced": fc.get(r["id"], [])} for r in rows if r["id"] in heard]
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    md = report(results, a.label or out.name)
    (out / "report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
