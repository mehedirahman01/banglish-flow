"""Step 2 of the 20-clip set: picks the clips (seed 7). args: download_dir out_dir. macOS only (afconvert)."""
import sys,io,csv,random,os,subprocess
import pyarrow.parquet as pq, soundfile as sf, numpy as np
from huggingface_hub import hf_hub_download
from smokeset_download import BSC
b,out=sys.argv[1:3]; os.makedirs(out+"/audio",exist_ok=True); random.seed(7)
ref=[]
rows=pq.read_table(b+"/medibeng/data/test-00000-of-00001.parquet").to_pylist()
g={}
for r in rows: g.setdefault(r["text"],[]).append(r)
texts=sorted(t for t in g if any("ঀ"<=c<="৿" for c in t) and any(c.isascii() and c.isalpha() for c in t)); random.shuffle(texts)
print(len(g),len(texts))
for k,t in enumerate(texts[:10],1):
    c=[r for r in g[t] if r["speaker_name"]==("Female","Male")[k%2]]; r=random.choice(c)
    x,sr=sf.read(io.BytesIO(r["audio"]["bytes"])); assert sr==16000 and x.ndim==1
    i=f"medibeng_{k:02d}"; sf.write(f"{out}/audio/{i}.wav",x,16000,subtype="PCM_16"); ref.append((i,t))
p=b+"/bsc/data/eval/metadata.csv"
m=list(csv.DictReader(open(p,encoding="utf-8")))
for src in ("dw_bangla_10","somoy_tv_06"):
    c=[r for r in m if r["source_id"]==src and 4<=float(r["duration"])<=12]
    for r in sorted(random.sample(c,5),key=lambda r:r["segment_id"]):
        f=hf_hub_download(filename="data/eval/"+r["file_name"],repo_type="dataset",**BSC)
        subprocess.run(["/usr/bin/afconvert","-f","WAVE","-d","LEI16@16000","-c","1",f,f"{out}/audio/{r['segment_id']}.wav"],check=True)
        ref.append((r["segment_id"],r["transcript"]))
with open(out+"/reference.tsv","w",encoding="utf-8") as fh:
    fh.write("id\tbangla\n")
    for i,t in ref: fh.write(i+"\t"+" ".join(t.split())+"\n")
for i,_ in ref:
    s=sf.info(f"{out}/audio/{i}.wav"); print(i,s.samplerate,s.channels,s.subtype,round(s.duration,2))
