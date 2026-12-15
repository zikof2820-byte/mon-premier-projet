#!/usr/bin/env python3
"""Remplace les images de décor (DECO) par les versions nettoyées
(sans plateau peint ni véhicules figés). Usage: patch_deco.py <dossier_ai> <dossier_png_originaux>"""
import sys,os,json,io,base64
from PIL import Image
here=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ai,orig=sys.argv[1],sys.argv[2]
p=os.path.join(here,'src','assets.js');lines=open(p,encoding='utf-8').read().split('\n')
i=[k for k,l in enumerate(lines) if l.startswith('const DECO=')][0]
deco=json.loads(lines[i][len('const DECO='):].rstrip(';'))
n=0
for f in sorted(os.listdir(ai)):
    k=f[:-4]
    if k not in deco: continue
    size=Image.open(os.path.join(orig,k+'.png')).size
    im=Image.open(os.path.join(ai,f)).convert('RGB').resize(size,Image.LANCZOS)
    b=io.BytesIO();im.save(b,'WEBP',quality=80,method=6)
    deco[k]='data:image/webp;base64,'+base64.b64encode(b.getvalue()).decode();n+=1
lines[i]='const DECO='+json.dumps(deco)+';'
open(p,'w',encoding='utf-8').write('\n'.join(lines))
print(n,'décors remplacés')
