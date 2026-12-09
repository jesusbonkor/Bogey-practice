import pymupdf, json, math
from collections import defaultdict
P="/workspace/attachments/2026-12-09/보기대령행진곡_금관6중주_총보_트럼펫2유니즌_261209_142721-d9cee24d99d54c3aa29d5fc19b803f6d.pdf"
TREB=["C","D","E","F","G","A","B"]
def deg_name(n):
    # n = diatonic steps below top line F5 (position 0 = F5)
    base=5*7+3  # F5 index: octave5 F -> 5*7+3
    idx=base-n
    octv=idx//7; name=TREB[idx%7]
    return f"{name}{octv}"
d=pymupdf.open(P)
data=[]
for pi,pg in enumerate(d):
    ys=set(); verts=[]
    for dr in pg.get_drawings():
        for it in dr["items"]:
            if it[0]=="l":
                a,b=it[1],it[2]
                if abs(a.y-b.y)<0.35 and abs(a.x-b.x)>20: ys.add(round(a.y,1))
                if abs(a.x-b.x)<0.6 and abs(a.y-b.y)>12: verts.append((round(a.x,1), round(min(a.y,b.y),1), round(max(a.y,b.y),1), round(dr.get("width") or 0,2)))
            elif it[0]=="re":
                r=it[1]
                if r.height<1.6 and r.width>20: ys.add(round(r.y0,1))
    ys=sorted(ys)
    staves=[]
    for y in ys:
        if staves and abs(y-staves[-1][-1]-4.25)<0.4: staves[-1].append(y)
        else: staves.append([y])
    staves=[s for s in staves if len(s)==5]
    # glyphs
    glyphs=[]
    dd=pg.get_text("dict")
    for b in dd["blocks"]:
        for l in b.get("lines",[]):
            for s in l["spans"]:
                if s["font"]!="FreeSerif": continue
                t=s["text"]
                if set(t) <= set("ᴑᴓ") and t:
                    x0,y0,x1,y1=s["bbox"]
                    glyphs.append({"x":round((x0+x1)/2,2),"y":round((y0+y1)/2,2),"w":round(x1-x0,1),"size":round(s["size"],1),"n":len(t)})
                elif t in ("♯","♭","♮"):
                    x0,y0,x1,y1=s["bbox"]
                    glyphs.append({"acc":t,"x":round((x0+x1)/2,2),"y":round((y0+y1)/2,2)})
    data.append({"page":pi+1,"staves":[s[0] for s in staves],"glyphs":glyphs,"verts":verts})
json.dump(data, open("/workspace/work/bogey-practice-web/_analysis/raw.json","w"))
print("pages", len(data))
# quick check: glyph sizes distribution for x>130
from collections import Counter
c=Counter()
for pg in data:
    for g in pg["glyphs"]:
        if "size" in g and g["x"]>130: c[g["size"]]+=1
print(c)
