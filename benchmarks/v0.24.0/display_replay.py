import csv,os,tiktoken,json,subprocess,re,shutil
from fixture import fixture
from pathlib import Path
e=tiktoken.get_encoding("o200k_base")
rows=[]
for i in range(5):
 d,*_=fixture(i)
 rows.extend((p.name,p.read_text()) for p in sorted(d.iterdir()))
 shutil.rmtree(d)
results=json.loads(subprocess.check_output(['node','js-replay.cjs'],input=json.dumps(rows),text=True))
with (Path(os.environ['O'])/'Display.csv').open('w') as f:
 w=csv.writer(f);w.writerow('file raw_chars displayed_chars raw_o200k displayed_o200k saved_o200k'.split())
 for (name,raw),v in zip(rows,results,strict=True):
  a,b=map(lambda t:len(e.encode_ordinary(t)),(raw,v))
  assert raw==v or a-b>=96 and 5*b<=4*a
  assert re.sub(r'\[tuh:repeat (\d+) times\]\n(.*?)\[tuh:end\]\n',lambda m:int(m[1])*m[2],v,flags=re.S)==raw
  w.writerow([name,len(raw),len(v),a,b,a-b])
