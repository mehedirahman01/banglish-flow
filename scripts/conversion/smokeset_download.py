"""Step 1 of the 20-clip set: downloads the sources at the revisions that were used. args: download_dir"""
import sys
from huggingface_hub import hf_hub_download
b=sys.argv[1]
MEDIBENG=dict(repo_id="pr0mila-gh0sh/MediBeng",revision="c38b52c94e7b0a8ac476fc7dc12c62caa95f552b",local_dir=b+"/medibeng")
BSC=dict(repo_id="ragibhasan/bangla_speech_corpus_v1",revision="43e84c8a128a61360bf788accbce47aa7e2ff94c",local_dir=b+"/bsc")
if __name__=="__main__":
    for src,files in ((MEDIBENG,["README.md","data/test-00000-of-00001.parquet"]),(BSC,["README.md","data/eval/metadata.csv"])):
        for f in files: print(hf_hub_download(filename=f,repo_type="dataset",**src))
