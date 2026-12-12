# BanSpeech comparison

150 development clips of real Bangladeshi speech, 12 December 2026, on an Apple M2 with 8 GB of memory.
The dataset and the choice of clips are described in [BANSPEECH_DATASET.md](BANSPEECH_DATASET.md). The earlier 20-clip test is in [MODEL_COMPARISON.md](MODEL_COMPARISON.md).

**Provisional.** Human validation of the references is pending, so error rates include reference mistakes. No model has been run on the 50 holdout clips.

Labels used below:
- **Measured:** computed from saved model output or a timer on the test machine.
- **Estimate:** depends on a rule or word list of ours.
- **Hypothesis:** our reading of the evidence, not tested.

## Main results

- **tugstugi 16.6%, hishab 18.8%, Mozilla 41.7%** normalized word error rate (WER). Mozilla, the app's current model, is clearly worst.
- **tugstugi and hishab are not reliably separated.** Nearly all of the gap comes from one drama show. Without it they score 14.7% and 14.9%.
- **hishab is about nine times faster** per clip than tugstugi on the test machine.
- **Splitting at pauses did not lower the error rate.**
- **BanSpeech cannot answer the English question.** It has many single English words, little real code-switching, and no Latin letters.

## Method

- Every model got the same 16 kHz files, alone in its own process, with greedy decoding and Bengali set as the language. Settings: `bench/banspeech/config.json`.
- An empty or failed output counts as every word deleted. No run failed. Mozilla returned empty text for 5 clips.
- **Strict** WER ignores only punctuation and Unicode form. **Normalized** WER also treats digits and number words as equal, merges letters that sound the same, ignores a final ো, and ignores where words are joined. Rules: `scripts/banspeech/textnorm.py`.
- **95% ranges** come from a paired bootstrap, done twice: by clip, and by recording. Clips from one recording share speakers and sound, so **the range by recording is the one to trust**. With 13 recordings, it is rough.

## Accuracy (measured)

WER in %, lower is better.

| Model | Normalized | Strict | Character errors | Wrong words | Missing words | Extra words |
| --- | --- | --- | --- | --- | --- | --- |
| tugstugi | **16.6** | 21.8 | 7.0 | 11.5 | 4.0 | 1.0 |
| tugstugi + pause split | 17.6 | 22.6 | 7.7 | 11.6 | 4.7 | 1.3 |
| hishab | 18.8 | 24.6 | 7.7 | 14.0 | **3.5** | 1.2 |
| Mozilla turbo-bn | 41.7 | 46.5 | 19.4 | 31.0 | 8.1 | 2.6 |

### By domain (normalized WER)

| Model | Drama (60) | Interviews (45) | Lectures (23) | Talk show (15) | News (7) |
| --- | --- | --- | --- | --- | --- |
| tugstugi | 19.6 | 11.7 | 18.8 | 16.7 | 13.8 |
| tugstugi + pause split | 21.8 | 11.5 | 20.3 | 15.4 | 13.8 |
| hishab | 25.2 | 10.9 | 19.5 | 22.4 | 8.5 |
| Mozilla | 54.0 | 35.5 | 32.6 | 34.0 | 33.0 |
| Recordings | 1 | 4 | 4 | 1 | 3 |

Drama and the talk show are one recording each, so those columns describe one show, not a genre. News is 94 words.

### Is the difference real?

Difference in normalized WER, in points. A range that includes 0 means the order is not established.

| Comparison | Difference | Range by clip | Range by recording | Established? |
| --- | --- | --- | --- | --- |
| hishab − tugstugi | +2.2 | 0.1 to 4.5 | −1.6 to 4.3 | No |
| hishab − tugstugi + pause split | +1.2 | −0.9 to 3.4 | −2.3 to 3.1 | No |
| pause split − tugstugi | +1.0 | 0.1 to 1.9 | −0.3 to 1.8 | No |
| hishab − Mozilla | −22.9 | −26.9 to −19.1 | −27.2 to −14.3 | Yes |
| tugstugi − Mozilla | −25.1 | −28.9 to −21.4 | −30.6 to −15.3 | Yes |

Clip by clip, tugstugi is better on 43, hishab on 34, and they tie on 73. By recording, tugstugi leads on 6 and hishab on 7.
"Not established" is not "equal": hishab could be up to about 4 points worse.

### Failures

| Model | Median clip WER | Worst 10% start at | Perfect clips | Empty | Cut off at the end | Start missing | Clips with invented text | Malformed words |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tugstugi | 13.3 | 42.1 | 29.3% | 0 | 1 | 1 | 0 | 0 |
| tugstugi + pause split | 13.3 | 46.7 | 29.3% | 0 | 1 | 2 | 0 | 0 |
| hishab | 15.0 | 50.0 | 26.0% | 0 | 0 | 0 | 0 | 11 |
| Mozilla | 40.0 | 75.0 | 10.0% | 5 | 0 | 1 | 3 | 2 |

- hishab sometimes writes impossible spellings such as ছেলেেরা. NeMo's own transcribe function gave the same text on 60 of 60 clips, so this comes from the model, not our code.
- The flags for cut-offs, missing starts and invented text are automatic. They still need a listener.

## Pause splitting

| Test | Whole clip | Split | What changed |
| --- | --- | --- | --- |
| 150 development clips | 16.6 | 17.6 | Slightly worse. BanSpeech clips have almost no pauses, so there is little to gain |
| 30 joined clips, real speech with artificial pauses | 14.3 | 14.3 | No difference (−3.4 to +2.7 by recording). Missing words fell from 5.8% to 2.5%, wrong words rose from 7.9% to 10.9% |
| 10 older synthetic mixed clips, English words missing | 18 of 62 | 1 of 62 | It brought back the lost English sentences in all three clips |

So splitting does prevent dropped sentences after a pause, and it costs accuracy by taking away context (the cause is a hypothesis).
It is not worth turning on for everything. Real dictation with natural pauses is still untested.

On the joined clips hishab scored 15.0 and Mozilla 41.5.

## English words (estimate)

BanSpeech spells English by sound in Bengali letters. We found English with a hand-made word list, so a word missing from the list is not counted.

**How much there is**

| | 150 development clips | All 2,856 clips in the five domains |
| --- | --- | --- |
| Clips with a plain English word | 54 (36%) | 620 (21.7%) |
| Clips with two or more | 29 | 211 |
| Clips with a Bengali ending on an English word | 11 | 131 |
| Clips with three or more English words in a row | not counted | 18 |

Everyday loanwords are left out of this table.

**How the 117 plain English words in the development clips came out**

| Model | Right sound, Bengali letters | Wrong | Missing | Latin letters |
| --- | --- | --- | --- | --- |
| tugstugi | 104 | 12 | 1 | 0 |
| tugstugi + pause split | 102 | 12 | 3 | 0 |
| hishab | 97 | 17 | 3 | 0 |
| Mozilla | 90 | 27 | 0 | 0 |

These labels say how the models treat single English words inside Bengali sentences. They are **not** an English accuracy score:
there is no Latin-letter reference to compare with, and the sample has almost no full English phrases.

### What to use instead

A separate code-switching set is needed. Suggested plan, not started:
1. Write about 100 everyday dictation messages with English phrases, English words with Bengali endings, and switches after a pause.
2. Have at least 5 consenting Bangladeshi speakers say them freely rather than read them, with natural pauses.
3. Write two references per clip: one in Bengali letters, one with the English in Latin letters. Mark every English word.
4. Split by speaker into development and holdout before running any model.

For a free start, look for public Bangla-English speech whose references use Latin letters, and check its licence.

## Speed and memory (measured)

Whole-file time from the start of inference to the finished text. **This is not live dictation delay.**

| Model | Median | 95th percentile | Processing time ÷ audio time | Longest load | Peak process memory |
| --- | --- | --- | --- | --- | --- |
| hishab (CPU) | 0.33 s | 1.01 s | 0.08 | 1.8 s | 2.5 GB |
| tugstugi (GPU) | 2.88 s | 9.94 s | 0.71 | 3.4 s | 5.1 GB |
| tugstugi + pause split (GPU) | 2.52 s | 8.59 s | 0.62 | 2.0 s | 4.1 GB |
| Mozilla (Neural Engine) | 2.14 s | 14.46 s | 0.72 | 13.3 s | not comparable |

- Other apps were open and the machine was swapping, so these are everyday conditions, not best case.
- 20 clips were run a second time. The text was identical. Medians were 0.22, 1.94, 2.43 and 1.60 s in the same order.
  Pause splitting was slower than whole clips there, so its lower time above reflects conditions, not a real gain.
- Mozilla's Neural Engine memory is not counted in its process (131 MB shown), so it is left out.
- Nothing has been tested on an iPhone.

## Reference audit

43 of the 150 development clips have an automatic warning: the models agree on another word, the audio starts or ends abruptly, or the text looks odd.
A warning is a reason to listen, not proof. **No reference was changed.** `evaluate.py` writes the full list to `bench/banspeech/results/dev/reference_audit.tsv`, which is not published because it quotes transcripts.

- `bs_talkshow_d11`: the reference says প্রতিবন্ধী (disabled) where all models hear প্রতিমন্ত্রী (state minister). The sentence fits the second.
- Likely typing errors: বুজছেন, নির্বচনের, অনেকই, ড্রন, রেড়ার.
- `bs_drama_d20`: no model heard the four-word phrase at one point in the reference.
- `bs_drama_d39`: the models agree with each other against the start of the reference.

| Normalized WER | hishab | tugstugi | Pause split | Mozilla |
| --- | --- | --- | --- | --- |
| 107 clips without a warning | 16.6 | 13.7 | 14.4 | 42.6 |
| 43 clips with a warning | 22.8 | 21.8 | 23.2 | 40.0 |

The order of the models is the same in both groups. Model disagreement helps raise the warnings, so the first row is not a fair corrected score.

## The twelve questions

1. **Best on casual speech?** tugstugi scores best on drama plus interviews, 16.1% against 18.9% for hishab [measured]. The range by recording is −2.0 to +4.9, so it is a lean, not a result.
2. **Best on drama and interviews?** Drama: tugstugi, 19.6% against 25.2%, in one show. Interviews: hishab 10.9%, tugstugi 11.7%, too close to call [measured].
3. **Best on spontaneous speech?** Interviews, lectures and talk shows together: tugstugi 14.8%, hishab 15.4%. A tie [measured]. Mozilla is at 34.3%.
4. **Least content loss?** hishab misses the fewest words, 3.5% against 4.0% for tugstugi, and has no empty or cut-off clips [measured]. The gap is 10 words, so treat them as equal. Mozilla loses most.
5. **Does pause splitting help?** Not overall [measured]. It rescues sentences dropped after a pause and adds wrong words elsewhere. Use it only for long pauses, if at all [hypothesis].
6. **Is hishab accurate enough?** Good enough to prototype with: half the clips have a WER of 15% or less [measured]. Not shown to be good enough for daily use. About one word in five is still wrong, and more in fast drama speech.
7. **Is hishab against tugstugi statistically meaningful?** No, not once recordings are taken into account [measured]. By clip alone it just reaches significance, but that treats 60 clips from one show as independent.
8. **Is BanSpeech like everyday Bangladeshi dictation?** Only partly [hypothesis]. The speech is real and colloquial. But it is broadcast audio of people talking to each other, cut into short pieces, with few recordings and no natural pauses. Nobody is dictating into a laptop or phone.
9. **English code-switching coverage?** Single words: good. Phrases and switching: insufficient. Latin-letter scoring: impossible [estimate].
10. **Which errors could post-processing solve?** Spelling variants, number forms and word joins: 116 of hishab's 498 strict errors (23%) and 104 of tugstugi's 441 (24%) [measured]. English in Bengali letters is not an error here, but the app would need to convert it. Some of hishab's malformed spellings look fixable by rule [hypothesis].
11. **Which need a better speech model?** Words that came out clearly different, went missing or were added: 237 (48%) for hishab, 213 (48%) for tugstugi [estimate]. The rest, 145 and 124, are near misses such as হলে / হল. Some may be fixable from context, and some are faulty references [hypothesis].
12. **hishab, tugstugi, or keep searching?** See below.

## Provisional recommendation

**Stop searching for models. Use hishab as the working choice for the Mac prototype, and keep tugstugi as the fallback.**

- **Why hishab:** accuracy is not reliably different from tugstugi, and it is about nine times faster with about half the memory. On an 8 GB Mac that matters.
- **Why not final:** tugstugi has the better overall score and leads clearly in the one drama we have. If fast, casual speech turns out to be most of the dictation, that may outweigh speed.
- **Licence:** hishab is non-commercial only. For commercial use, choose tugstugi (Apache-2.0).
- **Either one beats the current Mozilla model by a wide margin.** The app has not been changed.

**What would change this:** the human review showing hishab's drama errors are real and serious, or the holdout set, which contains a different drama, showing the same gap again.

## What remains uncertain

- The references. Until clips are reviewed, every error rate includes some reference mistakes.
- Drama and talk shows beyond one show each.
- English phrases and real code-switching.
- Natural pauses, background noise, and phone or laptop microphones.
- Live delay on the Mac, and anything on an iPhone.
- Training overlap. One overlapping recording was found and removed, but tugstugi learned from YouTube audio and the published list may be incomplete. Any remaining overlap would favour tugstugi.

## Next steps

1. Review the 25 clips in `bench/banspeech/review_first_dev.tsv` in the dashboard.
2. Recalculate, freeze the settings, then run the holdout once.

Commands are in [bench/README.md](bench/README.md).

BanSpeech is by Samin et al. (IEEE Access, 2024, doi 10.1109/ACCESS.2024.3371478) and is used here for non-commercial evaluation. Single words are quoted from it as examples.
