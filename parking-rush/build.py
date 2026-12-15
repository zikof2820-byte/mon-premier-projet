#!/usr/bin/env python3
"""Assemble le jeu en UN SEUL fichier HTML : dist/Parking_Rush.html
(code de src/game.html + images/niveaux de src/assets.js)."""
import os
here=os.path.dirname(os.path.abspath(__file__))
game=open(os.path.join(here,'src','game.html'),encoding='utf-8').read()
assets=open(os.path.join(here,'src','assets.js'),encoding='utf-8').read()
out=game.replace('/*@@ASSETS@@*/',assets.rstrip('\n'),1)
os.makedirs(os.path.join(here,'dist'),exist_ok=True)
path=os.path.join(here,'dist','Parking_Rush.html')
open(path,'w',encoding='utf-8').write(out)
print('OK ->',path,len(out.encode()),'octets')
