from PIL import Image, ImageDraw
import math

def icon(size):
    S=size*4
    im=Image.new("RGBA",(S,S),(0,0,0,0))
    d=ImageDraw.Draw(im)
    # background rounded square: navy gradient
    for y in range(S):
        t=y/S
        r=int(13+(35-13)*t); g=int(22+(45-22)*t); b=int(54+(96-54)*t)
        d.line([(0,y),(S,y)], fill=(r,g,b,255))
    # gold ring
    c=S/2
    d.ellipse([S*.10,S*.10,S*.90,S*.90], outline=(242,193,78,255), width=int(S*.035))
    # trumpet simple shape
    body=[(S*.22,S*.55),(S*.55,S*.55),(S*.55,S*.44),(S*.62,S*.44),(S*.62,S*.55),(S*.70,S*.55)]
    d.rounded_rectangle([S*.20,S*.505,S*.60,S*.60], radius=S*.045, fill=(244,196,81,255))
    # bell
    d.polygon([(S*.60,S*.47),(S*.78,S*.42),(S*.82,S*.60),(S*.60,S*.64)], fill=(255,216,115,255))
    d.ellipse([S*.74,S*.455,S*.82,S*.585], fill=(192,50,44,255))
    # valves
    for i,x in enumerate([0.30,0.38,0.46]):
        d.rounded_rectangle([S*(x),S*.36,S*(x)+S*.055,S*.51], radius=S*.02, fill=(255,233,168,255))
        d.ellipse([S*(x)-S*.005,S*.335,S*(x)+S*.06,S*.395], fill=(192,50,44,255))
    # eyes
    d.ellipse([S*.27,S*.51,S*.35,S*.585], fill=(255,255,255,255))
    d.ellipse([S*.40,S*.51,S*.48,S*.585], fill=(255,255,255,255))
    d.ellipse([S*.295,S*.53,S*.335,S*.57], fill=(32,35,58,255))
    d.ellipse([S*.425,S*.53,S*.465,S*.57], fill=(32,35,58,255))
    # mouth
    d.arc([S*.31,S*.55,S*.44,S*.62], start=10, end=170, fill=(92,61,8,255), width=int(S*.012))
    # rounded mask
    mask=Image.new("L",(S,S),0)
    ImageDraw.Draw(mask).rounded_rectangle([0,0,S-1,S-1], radius=int(S*.22), fill=255)
    im.putalpha(mask)
    return im.resize((size,size), Image.LANCZOS)

for s,name in [(180,"icon-180.png"),(192,"icon-192.png"),(512,"icon-512.png")]:
    icon(s).save(name)
    print(name)
