"""Where hands sink into cloth, in every move: hands.py [name of the picture] [moves...]"""
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); os.makedirs('build/tmp', exist_ok=True)
import json,subprocess,sys; B='build/tmp/'; out=sys.argv[1] if len(sys.argv)>1 else 'hd'
N=sys.argv[2:] or ['fold','think','stretch','annoyed','hip','hips','front','braid','hair','yawn','peace','poke','pat','greet']; ps=[]
for k in range(3):
    j=N[k::3]
    if j: json.dump([dict(play=n,seconds=3.2) for n in j],open(B+f'{out}{k}.json','w')); ps.append((j,k,subprocess.Popen(['python3','tools/check_body.py',B+f'{out}{k}',B+f'{out}{k}.json','760','--hands'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)))
files=[]
import os,glob
for j,k,p in ps:
    t=p.communicate()[0]; print(''.join(l for l in t.splitlines(True) if l.strip() and 'saved' not in l),end=''); pics=[l.split()[0] for l in t.splitlines() if 'worst' in l and 'worst 0 ' not in l]
    for i,n in enumerate(pics): files+=['-label',n,B+f'{out}{k}-{i}.png']
if files: subprocess.run(['magick','montage','-background','#59606e','-fill','white',*files,'-tile','5x','-geometry','+3+3',B+out+'.png'])
