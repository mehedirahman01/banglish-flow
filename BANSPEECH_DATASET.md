# BanSpeech: what it is and how we use it

Checked 12 December 2026 against the dataset itself (revision `8d45376b`), its page on Hugging Face, and the paper
([arXiv 2210.12921v3](https://arxiv.org/abs/2210.12921), published in IEEE Access 2024).
Results are in [BANSPEECH_COMPARISON.md](BANSPEECH_COMPARISON.md).

## In short

BanSpeech is real Bangladeshi broadcast speech, and it keeps colloquial forms. It suits a comparison of models on
unscripted Bengali. It does not suit three things: testing pauses, scoring English in Latin letters, and drawing
conclusions about many speakers.

## What we found

| Question | Finding |
| --- | --- |
| Domains | 13. We use `drama_series`, `celebrity_interview`, `class_lecture`, `political_talkshow`, `television_news` |
| Size of those five | 2,856 clips, about 30 minutes each, 2.5 hours in all |
| Audio | 16 kHz, mono, 16-bit WAV. No empty, silent or repeated clips. Neighbouring clips don't overlap |
| Length | 0.7 to 35 s. Very short: the median is 1.6 s for drama and 1.8 to 2.4 s for the others |
| Recordings | Only 19 videos: 2 dramas, 5 interviews, 5 lectures, 3 talk shows, 4 news bulletins |
| Source and speaker | The file name gives the video and the order of the clip. There are no speaker IDs |
| Script | Bengali only. No clip in the five domains has a Latin letter. English is spelled by sound (এক্সপেরিয়েন্স) |
| Colloquial speech | Kept: হয় নাই, পড়তেসে, ঘুরস. Spelling is inconsistent (ভালো and ভাল, ঠিকাছে and ঠিকাসে) |
| Numbers | Mixed: digits in some clips, words in others |
| Licence | The metadata says CC-BY-NC-4.0, the page text says CC BY 4.0. We follow the stricter one: non-commercial, with credit |

**How the transcripts were made (paper).** The audio was cut at every silence of 0.2 s or more. Google Speech-to-Text wrote
a first draft, two annotators corrected it, and a third person checked it.

What that means for us:
- Some of Google's mistakes may have been left in, so the references may lean towards what a recognizer would write.
- There are almost no pauses left inside clips.
- Cuts are tight, and some clips start or end in the middle of a sentence.

## Overlap with the models' training data

| Model | Finding |
| --- | --- |
| tugstugi | Trained on pseudo-labelled YouTube audio ([write-up](https://www.kaggle.com/competitions/bengaliai-speech/writeups/chimege-1st-place-solution)). We searched the 286,125 published training transcripts for runs of six identical words. **`talkshow_banglavision_37_d` is in them**, clip after clip in the same order, so it is excluded. The other 18 recordings only share a few stock phrases. The published list may be incomplete |
| hishab | The model card lists 11 datasets, and BanSpeech is not among them. It does list SUBAK.KO, from the same university. We could not check the audio itself |
| Mozilla | The card lists Common Voice only |

## The evaluation set

200 clips, seed 42. `scripts/banspeech/prepare.py` rebuilds exactly the same set.

| Domain | Development | From | Holdout | From |
| --- | --- | --- | --- | --- |
| Drama | 60 | 1 show | 20 | the other show |
| Interviews | 45 | 4 interviews | 15 | 1 interview |
| Lectures | 23 | 4 lectures | 7 | 1 lecture |
| Talk shows | 15 | 1 show | 5 | 1 show |
| News | 7 | 3 bulletins | 3 | 1 bulletin |
| **All** | **150** (13.2 min, 2,027 words) | 13 recordings | **50** (4.6 min, 810 words) | 5 recordings |

- **No recording is in both parts.** The price is that development has one drama and one talk show. The alternative was to put
  the same show on both sides, and then the holdout would not be a real test.
- **Lengths are balanced on purpose:** 25% under 2 s, 35% from 2 to 5 s, 25% from 5 to 10 s, 15% over 10 s. A purely random
  draw would be mostly one-second fragments, and dictation is longer. If a length band ran out, the next one filled in.
- **Within a domain**, clips are spread evenly over the recordings.
- **Nothing was chosen by looking at model output.** Excluded: 35 clips from the talk show above, and 3 clips over 30 s (Whisper's
  window). `testset/banspeech/exclusions.tsv` lists all 38 with the reason.
- **One whole-set check is open:** the interviews may share a host. There are no speaker IDs to test it.

### Side test with pauses

`make_joined.py` builds `manifest_joined.tsv`, with 30 longer clips. Each one is two to six neighbouring segments from development recordings,
put back together with a near-silent gap of 0.4 to 1.2 s. The speech is real and the pauses are artificial. Half were drawn from
stretches with an English word. They are scored apart from the 150 clips and some segments appear in both.

## Files

| Path | What |
| --- | --- |
| `testset/banspeech/manifest_dev.tsv`, `manifest_holdout.tsv` | Made by `prepare.py`, not published. One row per clip: IDs, source, length, original and normalized reference, English word count, flags. `speaker_id` is empty because the dataset has none |
| `testset/banspeech/audio_*/` | Made by `prepare.py`. Must not be published |
| `testset/banspeech/pool.json` | Clips available and picked, per recording |
| `bench/data/banspeech_english.tsv` | English words found by reading transcripts, with their English spelling. Single words only |
| `bench/banspeech/english_coverage.csv` | English words per domain, all 2,856 clips |

## Credit

Samin et al., "BanSpeech: A Multi-Domain Bangla Speech Recognition Benchmark Toward Robust Performance in Challenging
Conditions", IEEE Access 12, 2024, doi 10.1109/ACCESS.2024.3371478.
