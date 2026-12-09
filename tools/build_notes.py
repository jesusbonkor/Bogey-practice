import pymupdf, json, glob, re
P=glob.glob("/workspace/attachments/2026-12-09/보기대령*.pdf")[0]
d=pymupdf.open(P)
STEPN=["C","D","E","F","G","A","B"]
NOTE_SEMI={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
def pname(treb,pos):
    base = 5*7+3 if treb else 3*7+5
    idx=base-pos
    return f"{STEPN[idx%7]}{idx//7}"
def midi(name):
    m=re.match(r"([A-G])(#|b)?(-?\d)$",name)
    s=STEPN.index(m.group(1)); acc={'#':1,'b':-1,None:0}[m.group(2)]
    return 12*(int(m.group(3))+1)+s+acc

SYSMAP=[(1,0,1),(1,1,3),(2,0,6),(2,1,9),(2,2,11),(3,0,14),(3,1,17),(3,2,20),
        (4,0,22),(4,1,25),(4,2,27),(5,0,29),(5,1,32),(5,2,35),(6,0,37),(6,1,40),(6,2,43)]
BARB={(1,0):[104,342.7,559.3],(1,1):[104,287.1,417.7,559.3],
 (2,0):[104,265.9,406.7,559.3],(2,1):[104,356.5,559.3],(2,2):[104,283.5,415.9,559.3],
 (3,0):[104,269.7,414.5,559.3],(3,1):[104,281.8,418.7,559.3],(3,2):[104,362.4,559.3],
 (4,0):[104,286.3,379.4,559.3],(4,1):[104,309.5,559.3],(4,2):[104,366.1,559.3],
 (5,0):[104,283.5,415.9,559.3],(5,1):[104,265.9,406.7,559.3],(5,2):[104,356.5,559.3],
 (6,0):[104,283.5,415.9,559.3],(6,1):[104,269.7,414.5,559.3],(6,2):[104,314.7,449.4]}
raw=json.load(open("/workspace/work/bogey-practice-web/_analysis/raw.json"))
LIMIT={"P1":("C4","G5"),"P2":("A3","E5"),"P3":("C4","G5"),"P4":("G4","F5"),"P5":("F2","C4"),"P6":("G3","C5")}
def within(p,part):
    lo,hi=LIMIT[part]
    return midi(lo)-1<=midi(p)<=midi(hi)+1
out={}
for (pno,si,first) in SYSMAP:
    pg=d[pno-1]
    tops=raw[pno-1]["staves"][si*6:si*6+6]
    heads=[];stems=[];beams=[];flags=[];dots=[];qrests=[]
    for dr in pg.get_drawings():
        r=dr["rect"];w=r.width;h=r.height;items=[it[0] for it in dr["items"]];fill=dr.get("fill")
        if dr["type"]=="f" and items.count("c")==4 and abs(w-5.6)<0.8 and abs(h-4.4)<0.8:
            heads.append({"x":(r.x0+r.x1)/2,"y":(r.y0+r.y1)/2,"open":False})
        elif dr["type"]=="f" and items.count("c")==4 and 3.5<w<5.5 and 2.0<h<3.2:
            heads.append({"x":(r.x0+r.x1)/2,"y":(r.y0+r.y1)/2,"open":True})
        elif dr["type"]=="f" and items.count("c")==4 and w<2.6 and h<2.6:
            dots.append({"x":(r.x0+r.x1)/2,"y":(r.y0+r.y1)/2})
        elif dr["type"]=="s" and items==["l"] and w<0.6 and h>8:
            stems.append({"x":(r.x0+r.x1)/2,"y0":r.y0,"y1":r.y1})
        elif dr["type"]=="f" and items.count("l")==4 and 1.0<h<13 and w>8:
            beams.append({"x0":r.x0,"x1":r.x1,"y0":r.y0,"y1":r.y1})
        elif dr["type"]=="f" and "c" in items and "l" in items:
            flags.append({"x0":r.x0,"x1":r.x1,"y0":r.y0,"y1":r.y1})
    # quarter-rest glyphs (text layer, size 21.2) and accidentals
    dd=pg.get_text("dict")
    for b in dd["blocks"]:
        for l in b.get("lines",[]):
            for s in l["spans"]:
                if s["font"]!="FreeSerif": continue
                if abs(s["size"]-21.2)<0.6:
                    x0,y0,x1,y1=s["bbox"]; qrests.append({"x":(x0+x1)/2,"y":(y0+y1)/2})
    accs=[]
    for b in dd["blocks"]:
        for l in b.get("lines",[]):
            for s in l["spans"]:
                if s["font"]=="FreeSerif" and s["text"] in ("♯","♭","♮"):
                    x0,y0,x1,y1=s["bbox"]; accs.append({"acc":s["text"],"x":(x0+x1)/2,"y":(y0+y1)/2})
    bounds=BARB[(pno,si)]
    for bi in range(len(bounds)-1):
        bx0,bx1=bounds[bi],bounds[bi+1]
        bar=first+bi
        for pi_ in range(6):
            top=tops[pi_]; treb=(pi_!=4); part="P%d"%(pi_+1)
            hs=[h for h in heads if bx0<=h["x"]<bx1 and top-10<=h["y"]<=top+30]
            hs.sort(key=lambda h:h["x"])
            notes=[]
            for h in hs:
                pos=round((h["y"]-top)/2.125)
                nm=pname(treb,pos)
                if not within(nm,part): continue
                a=None
                for a2 in accs:
                    if abs(a2["y"]-h["y"])<2.2 and -1<(h["x"]-a2["x"])<11: a=a2["acc"]
                st=[s for s in stems if abs(s["x"]-h["x"])<8.5 and (abs(s["y1"]-h["y"])<2.6 or abs(s["y0"]-h["y"])<2.6)]
                nb=0
                for s in st:
                    for bm in beams:
                        if bm["x0"]-1<=s["x"]<=bm["x1"]+1 and (abs(bm["y1"]-s["y0"])<3.4 or abs(bm["y0"]-s["y0"])<3.4 or abs(bm["y1"]-s["y1"])<3.4 or abs(bm["y0"]-s["y1"])<3.4):
                            nb+=1
                fl=[f for f in flags if abs(f["x0"]-h["x"])<7.5 and abs(f["y0"]-h["y"])<9]
                aug=[x for x in dots if 0<(x["x"]-h["x"])<5.5 and abs(x["y"]-h["y"])<2.2]
                notes.append({"p":nm,"acc":a,"open":h["open"],"beams":nb,"flag":len(fl)>0,"dot":len(aug)>0,"x":round(h["x"],1)})
            qr=[q for q in qrests if bx0<=q["x"]<bx1 and top-10<=q["y"]<=top+30]
            out.setdefault(str(bar),{})[part]={"notes":notes,"qrests":[round(q["x"],1) for q in qr]}
json.dump(out,open("/workspace/work/bogey-practice-web/_analysis/pdfnotes.json","w"),ensure_ascii=False)
from collections import Counter
c=Counter()
for b,v in out.items():
    for p,d2 in v.items(): c[len(d2["notes"])]+=1
print("note-count distribution", sorted(c.items()))
print(json.dumps(out["3"],ensure_ascii=False)[:1200])
