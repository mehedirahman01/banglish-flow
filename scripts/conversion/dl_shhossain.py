"""Downloads the shhossain checkpoint at the revision that was used, into $HF_HOME."""
from huggingface_hub import snapshot_download
import sys
print(snapshot_download('shhossain/whisper-large-v3-turbo-bn',revision='3bfb1964add2ce4cc3dfcd89ab8487688dc8bd42',ignore_patterns=['runs/*','training_args.bin']))
