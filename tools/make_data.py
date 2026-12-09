import sys, os, json, re
sys.path.insert(0,"/workspace/scores/colonel-bogey-march-brass-sextet/work/eng_bb")
import data_bb as D
w=D.build_all()
STEPN=["C","D","E","F","G","A","B"]
NOTE_SEMI={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
def midi_of(name):
    m=re.match(r"([A-G])(#|b)?(-?\d)$",name)
    return 12*(int(m.group(3))+1)+NOTE_SEMI[m.group(1)]+{'#':1,'b':-1,None:0}[m.group(2)]
def norm(base, acc):
    # base like "F4", acc like "♯" or None
    name=base
    a={'♯':'#','♭':'b','#':'#','b':'b'}.get(acc or '','')
    if a: name=name[0]+a+name[1:]
    return name
pn=json.load(open("/workspace/work/bogey-practice-web/_analysis/pdfnotes.json"))
PARTS=["P1","P2","P3","P4","P5","P6"]
OFF={"P1":2,"P2":2,"P3":14,"P4":14,"P5":0,"P6":26}
data={}
bad=[]
for p in PARTS:
    evs=[]
    for n in range(1,45):
        slots=[]
        for k,b in enumerate((2*n-2, 2*n-1)):
            for e in w[p][b]:
                slots.append((e["onset"]*0.5 + 2.0*k, e["dur"]*0.5))
        slots.sort()
        # merge consecutive identical onset
        merged=[]
        for t,d in slots:
            if merged and abs(merged[-1][0]-t)<0.01: continue
            merged.append([t,d])
        # fix overlapping (extend until next onset)
        for i in range(len(merged)-1):
            maxd=merged[i+1][0]-merged[i][0]
            if merged[i][1]>maxd+0.001: merged[i][1]=maxd
        last=merged[-1]; last[1]=min(last[1], 4.0-last[0])
        # clip to 4 beats
        merged=[m for m in merged if m[0]<3.999]
        pdf=[norm(x["p"], x["acc"]) for x in pn[str(n)][p]["notes"]]
        if not pdf:
            evs.append([]); continue
        if len(pdf)==len(merged):
            use=merged
        elif len(pdf)<len(merged):
            k=len(pdf)
            keep=merged[:k-1]
            # last pdf note takes from merged[k-1].t to the end of the last slot
            end=merged[-1][0]+merged[-1][1]
            keep.append([merged[k-1][0], end-merged[k-1][0]])
            use=keep
        else:
            # split longest slots
            use=[list(m) for m in merged]
            extra=len(pdf)-len(merged)
            idx=sorted(range(len(use)), key=lambda i:-use[i][1])
            for i in idx:
                if extra<=0: break
                if use[i][1]>=1.0:
                    half=use[i][1]/2
                    use[i][1]=half
                    use.insert(i+1,[use[i][0]+half, half])
                    extra-=1
            while len(use)<len(pdf):
                use.append([use[-1][0]+0.25,0.25])
            use=use[:len(pdf)]
            use.sort()
        use.sort()
        for i in range(len(use)-1):
            use[i][1]=min(use[i][1], use[i+1][0]-use[i][0])
        bar=[]
        for (t,d),pt in zip(use,pdf):
            m=midi_of(pt)-OFF[p]
            d=min(d, 4.0-t)
            if d<=0: continue
            bar.append({"t":round(t,3),"d":round(d,3),"m":m,"p":pt})
        evs.append(bar)
    data[p]=evs
# validation
for p in PARTS:
    for i,bar in enumerate(data[p]):
        if not bar: continue
        end=max(e["t"]+e["d"] for e in bar)
        if end>4.02: bad.append((p,i+1,end))
print("overfull:",bad[:10], len(bad))
print(json.dumps(data["P1"][2],ensure_ascii=False))
print(json.dumps(data["P6"][2],ensure_ascii=False))
json.dump(data, open("/workspace/work/bogey-practice-web/_analysis/note_data.json","w"), ensure_ascii=False)
