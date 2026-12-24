"""Trembling cloth, braid and bows in every move, three moves at a time: jitter.py [JSON list of jobs, see check-jitter.html]. Always run it with rough (uneven frames) and mouse too."""
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); os.makedirs('build/tmp', exist_ok=True)
import json,subprocess,sys; B='build/tmp/'
names=[None,'greet','stretch','think','fold','annoyed','hip','hips','front','braid','hair','yawn','peace','poke','pat']; secs={None:4}
jobs=json.loads(sys.argv[1]) if len(sys.argv)>1 else [dict(play=n,seconds=secs.get(n,2.6),rough=1,mouse=1) for n in names]; N=3; ps=[]
for k in range(N):
    j=jobs[k::N]
    if j: json.dump(j,open(B+f'jj{k}.json','w')); ps.append(subprocess.Popen(['python3','tools/check_body.py',B+f'jj{k}',B+f'jj{k}.json','380','--jitter'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True))
for p in ps: print(''.join(l for l in p.communicate()[0].splitlines(True) if l.strip() and 'saved' not in l),end='')
