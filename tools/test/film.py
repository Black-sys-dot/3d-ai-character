"""Large consecutive frames of moves: film.py OUT move:start:count ...  -> build/tmp/OUT.png"""
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); os.makedirs('build/tmp', exist_ok=True)
import json,subprocess,sys; B='build/tmp/'; ps=[]; out=sys.argv[1]
for k,a in enumerate(sys.argv[2:]):
    n,t,c=a.split(':'); json.dump([dict(play=n,at=[round(float(t)+i/30,3) for i in range(int(c))])],open(B+f'{out}{k}.json','w')); ps.append(subprocess.Popen(['sh','tools/test/strip.sh',f'{out}{k}.json',f'{out}{k}','900',c+'x'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    if len(ps)%3==0: [p.wait() for p in ps]
[p.wait() for p in ps]
rows=[]
for k,a in enumerate(sys.argv[2:]):
    c=int(a.split(':')[2]); f=[B+f'{out}{k}-{i}.png' for i in range(c)]; r=B+f'{out}-r{k}.png'; subprocess.run(['magick','montage',*f,'-crop','620x520+150+330','+repage','-background','#59606e','-tile',f'{c}x','-geometry','+2+2',r]); rows.append(r)
subprocess.run(['magick',*rows,'-append',B+out+'.png'])
