"""Cuts the recordings into lines and works out how her lips move: voice/takes + voice/letters.json -> app/web/voice/*.ogg and app/web/voice/lines.json
Lips: every word is written below as sounds that follow its letters; the letters' times come from listen.py, how far she opens her mouth also from how loud she is just then.
Run: python3 tools/voice/cut.py"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "voice"); from lines import LINES
SR, RATE, PAD = 48000, 60, .06
# sound: how far open (0..1), how round (-1 drawn wide .. 1 a small round o), how firmly this shape is kept (lips that have to meet: 1)
SHAPE = {"M": (0, .05, 1), "P": (0, .15, 1), "F": (.07, -.05, .9), "W": (.14, .95, .8), "R": (.20, .50, .4), "T": (.17, -.10, .35), "S": (.11, -.25, .6), "L": (.26, 0, .35), "K": (.22, 0, .3), "SH": (.17, .55, .6), "Y": (.18, -.5, .4),
         "A": (.95, .05, .6), "AE": (.80, -.25, .6), "E": (.60, -.22, .6), "I": (.36, -.30, .5), "EE": (.27, -.65, .6), "U": (.58, .02, .5), "O": (.62, .72, .7), "OO": (.27, 1, .75), "ER": (.32, .42, .5), "UH": (.34, .60, .5), "X": (.05, 0, .3)}
SAY = """oh=o:O,h:OO hi=h:A,i:A>EE hey=h:E,e:E>EE,y:EE you=y:Y,o:OO,u:OO took=t:T,o:UH,o:UH,k:K long=l:L,o:A,n:T,g:K enough=e:I,n:T,o:U,u:U,g:F,h:F i=i:A>EE wasn't=w:W,a:U,s:S,n:T,':T,t:T waiting=w:W,a:E,i:EE,t:T,i:I,n:T,g:K for=f:F,o:O,r:R okay=o:O,k:K,a:E,y:EE
hello=h:E,e:E,l:L,l:L,o:O>OO did=d:T,i:I,d:T miss=m:M,i:I,s:S,s:S me=m:M,e:EE eh=e:E,h:E just=j:SH,u:U,s:S,t:T a=a:U little=l:L,i:I,t:T,t:T,l:L,e:L more=m:M,o:O,r:R,e:R hehe=h:E,e:E,h:E,e:E i'm=i:A>EE,':EE,m:M not=n:T,o:A,t:T cat=c:K,a:AE,t:T know=k:T,n:T,o:O>OO,w:OO mmm=m:M,m:M,m:M that's=t:T,h:T,a:AE,t:T,':S,s:S nice=n:T,i:A>EE,c:S,e:S my=m:M,y:A>EE hair=h:E,a:E,i:E,r:R fine=f:F,i:A>EE,n:T,e:T keep=k:K,e:EE,e:EE,p:P going=g:K,o:O>OO,i:I,n:T,g:K
wah=w:W,a:A,h:A get=g:K,e:E,t:T down=d:T,o:A,w:OO,n:T whoa=w:W,h:W,o:O,a:O>OO put=p:P,u:UH,t:T everything=e:E,v:F,e:F,r:R,y:EE,t:T,h:T,i:I,n:T,g:K is=i:I,s:S upside=u:U,p:P,s:S,i:A>EE,d:T,e:T this=t:T,h:T,i:I,s:S funny=f:F,u:U,n:T,n:T,y:EE still=s:S,t:T,i:I,l:L,l:L up=u:U,p:P here=h:EE,e:EE,r:R,e:R ugh=u:U,g:U,h:K head=h:E,e:E,a:E,d:T feels=f:F,e:EE,e:EE,l:L,s:S are=a:A,r:R,e:R to=t:T,o:OO leave=l:L,e:EE,a:EE,v:F,e:F like=l:L,i:A>EE,k:K,e:K
hmph=h:M,m:M,p:P,h:F whatever=w:W,h:W,a:U,t:T,e:E,v:F,e:F,r:ER talking=t:T,a:O,l:O,k:K,i:I,n:T,g:K so=s:S,o:O>OO mean=m:M,e:EE,a:EE,n:T what=w:W,h:W,a:U,t:T looking=l:L,o:UH,o:UH,k:K,i:I,n:T,g:K let=l:L,e:E,t:T go=g:K,o:O>OO ow=o:A,w:OO hard=h:A,a:A,r:R,d:T wait=w:W,a:E,i:EE,t:T where=w:W,h:W,e:E,r:R,e:R we=w:W,e:EE phew=p:F,h:F,e:Y,w:OO finally=f:F,i:A>EE,n:T,a:T,l:L,l:L,y:EE don't=d:T,o:O,n:T,':T,t:T do=d:T,o:OO that=t:T,h:T,a:AE,t:T again=a:U,g:K,a:E,i:E,n:T stop=s:S,t:T,o:A,p:P poking=p:P,o:O>OO,k:K,i:I,n:T,g:K
working=w:W,o:ER,r:ER,k:K,i:I,n:T,g:K on=o:A,n:T bored=b:P,o:O,r:R,e:R,d:T even=e:EE,v:F,e:F,n:T listening=l:L,i:I,s:S,t:S,e:S,n:T,i:I,n:T,g:K forget=f:F,o:ER,r:ER,g:K,e:E,t:T drink=d:T,r:R,i:I,n:T,k:K some=s:S,o:U,m:M,e:M water=w:W,a:A,t:T,e:ER,r:ER take=t:T,a:E>EE,k:K,e:K break=b:P,r:R,e:E,a:E>EE,k:K already=a:O,l:L,r:R,e:E,a:E,d:T,y:EE worried=w:W,o:ER,r:ER,r:R,i:EE,e:EE,d:T or=o:O,r:R anything=a:E,n:T,y:EE,t:T,h:T,i:I,n:T,g:K you've=y:Y,o:OO,u:OO,':OO,v:F,e:F been=b:P,e:I,e:I,n:T staring=s:S,t:T,a:E,r:R,i:I,n:T,g:K at=a:AE,t:T screen=s:S,c:K,r:R,e:EE,e:EE,n:T forever=f:F,o:ER,r:ER,e:E,v:F,e:F,r:ER
look=l:L,o:UH,o:UH,k:K hmm=h:M,m:M,m:M hm=h:M,m:M pay=p:P,a:E>EE,y:EE attention=a:U,t:T,t:T,e:E,n:T,t:SH,i:SH,o:U,n:T it's=i:I,t:S,':S,s:S quiet=q:K,u:W,i:A>EE,e:I,t:T today=t:T,o:UH,d:T,a:E>EE,y:EE should=s:SH,h:SH,o:UH,u:UH,l:UH,d:T sleep=s:S,l:L,e:EE,e:EE,p:P late=l:L,a:E>EE,t:T,e:T"""
WORDS = {w: [(p[0], p[2:]) for p in s.split(",")] for w, s in (e.split("=") for e in SAY.split())}

def lips(words, letters, x, a):
    """Two curves, RATE a second, for the piece x that begins a seconds into what listen.py heard: how far open, how round."""
    marks = []                                                  # (time, open, round, firm)
    for w, L in zip(words, letters):
        P = WORDS[w]; assert [p[0] for p in P] == [l[0] for l in L], (w, P, L)
        for k, ((_, s), (_, t0, t1, _)) in enumerate(zip(P, L)):
            end = L[k + 1][1] if k + 1 < len(L) else min(t1 + .16, t0 + .30); first, _, then = s.partition(">")
            marks.append((t0 - a, end - a, *SHAPE[first])); 
            if then: mid = t0 + (end - t0) * .55; marks[-1] = (t0 - a, mid - a, *SHAPE[first]); marks.append((mid - a, end - a, *SHAPE[then]))
    n = int(len(x) / SR * RATE) + 1; t = np.arange(n) / RATE; o, r, f = np.zeros(n), np.zeros(n), np.full(n, .02)
    for t0, t1, op, ro, fi in marks:                            # every sound reaches a little into its neighbours: lips never wait for their turn
        mid, half = (t0 + t1) / 2, max((t1 - t0) / 2, .030); w = fi ** 1.5 * np.exp(-np.maximum(np.abs(t - mid) - half * .7, 0) ** 2 / (2 * .026 ** 2)); o += w * op; r += w * ro; f += w
    o, r = o / f, r / f
    hop = SR // RATE; e = np.array([np.sqrt((x[max(0, i * hop - 700):i * hop + 1500] ** 2).mean() + 1e-12) if len(x[max(0, i * hop - 700):i * hop + 1500]) else 0 for i in range(n)]); db = 20 * np.log10(e + 1e-6); top = np.percentile(db, 92)
    loud = np.clip((db - top + 34) / 34, 0, 1); o = o * np.clip(loud * 1.75 - .30, 0, 1) * (.72 + .34 * loud ** 2); r = r * np.clip(loud * 3, 0, 1)      # silence shuts her mouth, a shout opens it further
    k = np.exp(-.5 * (np.arange(-4, 5) / 1.15) ** 2); k /= k.sum(); o, r = np.convolve(o, k, "same"), np.convolve(r, np.convolve(k, k), "same"); o[0] = o[-1] = r[-1] = 0; return o, r, loud

letters, out = json.loads(Path("voice/letters.json").read_text()), {}; dest = Path("app/web/voice"); dest.mkdir(exist_ok=True)
for name, take, a, b, words in LINES:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"voice/takes/{take}.mp3", "-ss", str(a), "-to", str(b), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout; x = np.frombuffer(raw, np.float32).copy()
    w = SR // 100; e = 20 * np.log10(np.sqrt((x[:len(x) // w * w].reshape(-1, w) ** 2).mean(1)) + 1e-6); on = np.flatnonzero(e > -46); s, t = max(0, on[0] * w - int(PAD * SR)), min(len(x), (on[-1] + 1) * w + int(.10 * SR)); x = x[s:t]
    q = np.sort(np.array([np.sqrt((x[i:i + 4800] ** 2).mean()) for i in range(0, max(1, len(x) - 4800), 1200)])); soft = 20 * np.log10(q[int(len(q) * .8):].mean() + 1e-6); goal = -19 + (soft + 19) * .35; g = min(10 ** ((goal - soft) / 20), .92 / np.abs(x).max()); x *= g      # all lines about equally loud, but a shout stays louder than a mumble
    m = int(.008 * SR); x[:m] *= np.linspace(0, 1, m); m = int(.06 * SR); x[-m:] *= np.linspace(1, 0, m) ** 1.5
    o, r, loud = lips(words.split(), letters[name]["letters"], x, s / SR); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "libopus", "-b:a", "56k", str(dest / f"{name}.ogg")], input=x.astype(np.float32).tobytes(), check=True)
    out[name] = dict(words=words, at=[round(l[0][1] - s / SR, 2) for l in letters[name]["letters"]], long=round(len(x) / SR, 3), open=[int(round(v * 100)) for v in o], round=[int(round(v * 100)) for v in r], loud=[int(round(v * 9)) for v in loud[::3]])
    print(f"{name:7} {len(x) / SR:4.2f} s  {soft:6.1f} -> {soft + 20 * np.log10(g):6.1f} dB  widest {o.max():.2f}  {words}")
(dest / "lines.json").write_text(json.dumps(dict(rate=RATE, lines=out), separators=(",", ":")))
