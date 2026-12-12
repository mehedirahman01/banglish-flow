"""Optional: prints what the two sources look like. args: download_dir (after smokeset_download.py)"""
import sys,io,csv,collections
import pyarrow.parquet as pq, soundfile as sf
b=sys.argv[1]
t=pq.read_table(b+"/medibeng/data/test-00000-of-00001.parquet")
rows=t.to_pylist()
print(collections.Counter(r["speaker_name"] for r in rows), len(set(r["text"] for r in rows)))
for r in rows[::80]:
    i=sf.info(io.BytesIO(r["audio"]["bytes"])); print(i.samplerate,i.channels,round(i.duration,1),r["speaker_name"],"|",r["text"],"|",r["translation"])
p=b+"/bsc/data/eval/metadata.csv"
m=list(csv.DictReader(open(p,encoding="utf-8")))
print(len(m),m[0])
for r in m[::30]: print({k:v for k,v in r.items() if len(str(v))<250})
