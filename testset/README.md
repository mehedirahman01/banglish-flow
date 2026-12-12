# Test sets

The audio and transcripts are not in this repository, because their sources do not allow it or the terms are unclear. The scripts rebuild them here. Commands are in [bench/README.md](../bench/README.md).

| Folder | What | Built by |
| --- | --- | --- |
| `smoke/` | 20 clips: 10 synthetic Bangla-English, 10 real broadcast | `scripts/conversion/smokeset_download.py`, `smokeset_make.py` |
| `banspeech/` | 150 development and 50 holdout clips, plus a side test with pauses | `scripts/banspeech/prepare.py`, `make_joined.py`, `make_subsets.py` |

`banspeech/pool.json` shows how many clips each recording had and how many were picked. `banspeech/exclusions.tsv` lists every clip left out, with the reason.
