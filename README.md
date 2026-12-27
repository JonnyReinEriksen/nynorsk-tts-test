# Nynorsk TTS test

*Ein test av om talesyntese les nynorsk som nynorsk. Testen er open: setningane, skripta og
metoden ligg her. Resultat vi publiserer, kjem frå eit sett med setningar som er haldne attende,
slik at ingen kan ha trena mot dei. Vil du ha ditt system testa på det, skriv til oss.*

A test of whether a text-to-speech system reads **Nynorsk** as Nynorsk. Not whether the voice
sounds pleasant, but whether it reads the written standard correctly. The common failure is a
voice built for Bokmål that slips Bokmål forms into Nynorsk text (*ikke* for *ikkje*) and expands
abbreviations and numbers in Bokmål (*mellom annet* for *m.a.*, *syttende mai* for *17. mai*).

Any system can be tested: the scoring only needs one WAV file per sentence.

**Status: version 0.1.** Maintained by [Taleklar](https://taleklar.com).

## Two sets

| Set | Sentences | Where |
|---|---|---|
| Development | 39 | Here (`dev.tsv`). Use it to try the method and test your own system. |
| Held out | 37, growing | Kept back. Published results come from this set, so no system can have been tuned to it. Scored on request. |

The two sets are written the same way and cover the same groups. Once a year the held-out
sentences are added to the development set here, and new held-out sentences are written.

| Group | Development | What it tests |
|---|---|---|
| form | 10 | Everyday words where Nynorsk differs: *eg, ikkje, kva, korleis, berre, mykje, sjølv* |
| inflection | 8 | Nynorsk plurals and verb forms: *gutane, lærarane, skreiv, gjekk, vart* |
| numbers | 6 | Times, prices, years, dates, ordinals, *ein/eitt*, minus |
| abbreviations | 4 | *t.d., m.a., osb., dvs., jf., o.l., kl.* |
| names | 4 | Nynorsk writers and places in Nynorsk areas |
| punctuation | 4 | Both kinds of quotation marks, dashes, parentheses, an ellipsis |
| long | 3 | School, municipal and story registers |

`dev.tsv` columns: `id`, `category`, `text` (what the system is given), `spoken` (what a careful
Nynorsk reader says, lowercase, in words; alternatives separated by ` || `), `focus` (the words the
sentence tests).

## Running it

```sh
pip install -r requirements.txt
# 1. audio from the system under test: any command, {text_file} in, {out} WAV out
python synth.py --out runs/mysystem --cmd 'my-tts --text-file {text_file} --wav {out}'
# 2. score it (NB-Whisper is downloaded on first use, about 1 GB)
python score.py --audio runs/mysystem --label "My system"
```

`score.py` writes `transcripts.tsv`, `results.json` and `report.md` next to the audio.

## What the scores mean

- **Nynorsk chosen** is the number to compare systems by. For each word with a Bokmål twin
  (*ikkje/ikke, vere/være, mellom anna/mellom annet*), the recognizer scores the reference sentence
  with the Nynorsk word and with the Bokmål word swapped in, against the same audio. The share
  where Nynorsk fits better is reported per group, and the words that lost are listed, worst first.
- **WER, CER, focus words written, Bokmål written** come from a free transcript.

Why both: asked for a free transcript, NB-Whisper writes Bokmål for plain Nynorsk speech, with or
without its Nynorsk setting. Audio saying "korleis kan vi gjere dette betre" came back as "hvordan
kan vi gjøre dette bedre". So the free-transcript columns measure the recognizer as much as the
voice. The forced choice asks only which of two given sentences was said, and the sound decides.

It is a screen, not a judge:

- The recognizer writes numbers as digits, so the numbers group also accepts the written digits,
  and a wrongly formed number with the right value passes. Some of its other spellings count as
  the words read (`SAME` in `score.py`): *25 %* for *25 prosent*, *andreplass* for *andre plass*,
  an abbreviation written back with its dots (*t.d.*, *ca.*), a hyphenated name heard as two words.
  A voice that spells an abbreviation letter by letter (*T D*) still loses.
- Its lean towards Bokmål shows in small margins. Calibrate it on a human Nynorsk reading of the
  same sentences: what it gets wrong on human speech is its own floor.
- Norwegian's two word tones can't be seen in a transcript.

## The listening test

Automatic scores pick what to listen to; people decide.

- **Listeners:** 5-10 people who write Nynorsk every day, on headphones.
- **Blind:** systems shown as letters in a random order per listener, with a human reading hidden
  among them.
- **Per sentence:** (1) Was any word read wrong? Mark it, and say how: a Bokmål form, a wrong
  stress or tone, a misread number or abbreviation, a sound that shouldn't be there. (2) Did it
  sound like Nynorsk, Bokmål or a mix? (3) How natural was it, 1-5?
- **Report:** errors per 100 words by kind, the share of sentences heard as Nynorsk, and the mean
  naturalness with its spread, per system and group.

## Limits

- Standard Nynorsk read clearly, not dialect.
- A few dozen sentences find large differences, not small ones.
- If you report results on the development set, say so: it is public, and systems may have seen it.

## Testing your system on the held-out set

Send us the audio for the held-out sentences (we send you the text), or access to your system. You
get the same report, for every system scored with the same method and recognizer. Write to
hello@taleklar.com.

## Licence and citing

- Sentences (`dev.tsv`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (`LICENSE-DATA`).
- Scripts: MIT (`LICENSE`).
- NB-Whisper, used for scoring, is the National Library of Norway's model, under Apache 2.0:
  https://huggingface.co/NbAiLab/nb-whisper-small
- To cite: see `CITATION.cff`.
