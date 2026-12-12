# Third-party notices

Checked against the official pages on 12 December 2026. This is a summary, not legal advice. Read the linked terms before you use anything.

**This repository contains no model weights, no audio and no dataset transcripts.** The scripts download them from their sources. The original source code here is under the [MIT License](LICENSE), which covers only that code. Everything below keeps its own licence.

**Commercial use:** hishab's model and Bangla Speech Corpus v1 do not allow it without permission, and we treat BanSpeech the same way. A full pipeline that uses hishab is therefore non-commercial, even though this code is MIT. tugstugi, Mozilla and OpenAI models are under permissive licences.

## Models

| Model | Licence | Used for | Included here |
| --- | --- | --- | --- |
| [hishab/titu_stt_bn_conformer_large](https://huggingface.co/hishab/titu_stt_bn_conformer_large) | CC-BY-NC-4.0 | Benchmark, provisional choice | No |
| [nvidia/stt_en_conformer_ctc_large](https://huggingface.co/nvidia/stt_en_conformer_ctc_large) | CC-BY-4.0 | Base of the hishab model, not used directly | No |
| [bengaliAI/tugstugi_bengaliai-asr_whisper-medium](https://huggingface.co/bengaliAI/tugstugi_bengaliai-asr_whisper-medium) | Apache-2.0 | Benchmark | No |
| [mozilla-ai/whisper-large-v3-turbo-bn](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn) | Apache-2.0 | Benchmark, current pipeline model | No |
| [shhossain/whisper-large-v3-turbo-bn](https://huggingface.co/shhossain/whisper-large-v3-turbo-bn) | Apache-2.0 | 20-clip benchmark | No |
| [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | MIT | 20-clip benchmark | No |
| [openai/whisper-medium](https://huggingface.co/openai/whisper-medium) | Apache-2.0 on Hugging Face, MIT in [OpenAI's repository](https://github.com/openai/whisper) | Whisper medium, the size tugstugi uses; not used directly | No |
| [omniASR CTC 300M](https://github.com/facebookresearch/omnilingual-asr) | Apache-2.0 | 20-clip benchmark | No |

## Datasets

| Dataset | Licence | Used for | Included here |
| --- | --- | --- | --- |
| [SUST-CSE-Speech/banspeech](https://huggingface.co/datasets/SUST-CSE-Speech/banspeech) | **Conflicting:** the metadata says CC-BY-NC-4.0, the page text says CC BY 4.0. Treated as CC-BY-NC-4.0 | Main benchmark | No audio or transcripts. See below |
| [pr0mila-gh0sh/MediBeng](https://huggingface.co/datasets/pr0mila-gh0sh/MediBeng) | CC-BY-4.0 | 10 synthetic mixed clips | No. Pronunciations of its English words are in `bench/data/en_pronunciations.tsv` |
| [ragibhasan/bangla_speech_corpus_v1](https://huggingface.co/datasets/ragibhasan/bangla_speech_corpus_v1) | **No licence granted.** The page rules out redistribution and commercial use without permission from the broadcasters | 10 broadcast clips, evaluation only | No |
| [Common Voice](https://commonvoice.mozilla.org/), [OpenSLR 53](https://www.openslr.org/53/) (CC BY-SA 4.0), Kaggle Bengali speech competition data | See each source | Training data of some models. Not downloaded or used as test data here | No |

**What is derived from datasets:** score tables, clip IDs, a few single words quoted as examples, and `bench/data/banspeech_english.tsv`, a list of single English words found in BanSpeech transcripts with their English spelling. That list is credited to BanSpeech and should be used under its non-commercial terms.

BanSpeech citation: Samin et al., "BanSpeech: A Multi-Domain Bangla Speech Recognition Benchmark Toward Robust Performance in Challenging Conditions", IEEE Access 12, 2024, doi 10.1109/ACCESS.2024.3371478.

## Software

None of this code is copied into the repository. Swift packages are fetched by Swift Package Manager, at the versions in `Package.resolved`.

| Package | Licence | Used for |
| --- | --- | --- |
| [argmax-oss-swift (WhisperKit)](https://github.com/argmaxinc/argmax-oss-swift) | MIT | Speech recognition in Swift |
| [swift-transformers](https://github.com/huggingface/swift-transformers), [swift-jinja](https://github.com/huggingface/swift-jinja) | Apache-2.0 | Needed by WhisperKit |
| [swift-argument-parser](https://github.com/apple/swift-argument-parser), [swift-asn1](https://github.com/apple/swift-asn1), [swift-collections](https://github.com/apple/swift-collections), [swift-crypto](https://github.com/apple/swift-crypto) | Apache-2.0 | Needed by WhisperKit |
| [yyjson](https://github.com/ibireme/yyjson) | MIT | Needed by WhisperKit |
| [whisperkittools](https://github.com/argmaxinc/whisperkittools) | MIT | Core ML conversion |
| [coremltools](https://github.com/apple/coremltools) | BSD-3-Clause | Core ML conversion |
| [NVIDIA NeMo](https://github.com/NVIDIA/NeMo) | Apache-2.0 | Running hishab |
| [PyTorch](https://github.com/pytorch/pytorch) | BSD-style, with bundled components under other licences | Running models |
| [Transformers](https://github.com/huggingface/transformers), [safetensors](https://github.com/huggingface/safetensors), [huggingface_hub](https://github.com/huggingface/huggingface_hub) | Apache-2.0 | Running and downloading models |
| [omnilingual-asr](https://github.com/facebookresearch/omnilingual-asr) | Apache-2.0 | Running omniASR |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause, with bundled components under other licences | Audio and scoring |
| [Apache Arrow (pyarrow)](https://github.com/apache/arrow) | Apache-2.0 | Reading datasets |
| [python-soundfile](https://github.com/bastibe/python-soundfile) | BSD-3-Clause. Its packages bundle libsndfile, LGPL-2.1 | Reading and writing audio |

If an app is released, its notices must also cover the packages shipped inside it.
