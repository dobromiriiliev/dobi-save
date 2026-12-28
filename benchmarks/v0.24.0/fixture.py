import pathlib,tempfile
def fixture(i):
 d=pathlib.Path(tempfile.mkdtemp(prefix='paired-')).resolve()
 if i==4:
  for name in ('usage.py','excerpt.py'):
   (d/name).write_bytes((pathlib.Path(__file__).resolve().parent/'public'/name).read_bytes())
  return d, 'Inspect the two Python modules using only cat usage.py and cat excerpt.py once each. In usage.py, when openai handles 250 input tokens including 110 cached and 20 cache writes, how many fresh tokens does it return? What is the maximum ID length accepted by label? In excerpt.py, what are the default radius and byte limit, and what exception class is raised for no matches? Return only five space-separated values in that order, without labels or commentary.', '120 80 1 4096 ValueError'
 records=[
 ('build.log',('INFO compiling module core\nINFO lint clean\nINFO running check for dependencies\n'*55)+ 'ERROR code=E724 unit=staging retries=4\n'+('WARN reconnecting to queue\n'*75)+'FINAL state=halted revision=c14d\n','What exact error code, unit, retry count, final state and revision appear in build.log?','E724 staging 4 halted c14d'),
 ('release.txt','stage=canary\n'+('probe eu-west ready 200\nprobe us-east ready 200\n'*85)+'exception region=ap-south status=503 owner=heron\n'+('delay waiting on gate\n'*48)+'decision=rollback incident=INC-971\n','Which region is the exception, what is its status, who owns it, what decision was taken and which incident ID is listed in release.txt?','ap-south 503 heron rollback INC-971'),
 ('pricing.py','def price(n):\n    total = n * 17\n    if n >= 5:\n        total -= 9\n    return total + 4\n','What five integers does price return for arguments 0, 1, 4, 5, 8 respectively in pricing.py?','4 21 72 80 131'),
 ('queue.log','cluster=maple shard=S81\n'+('INFO task waiting for worker on pool 7\n'*525)+'STOP reason=quota code=Q99 pending=218\n','Which cluster, shard, stop reason, code and pending count appear in queue.log?','maple S81 quota Q99 218')]
 name,data,q,ans=records[i]
 (d/name).write_text(data)
 return d, q+' Use only the supplied project. If needed use only the shell command cat '+name+' once. Return only five space-separated values in that order, with no labels or commentary.',ans
