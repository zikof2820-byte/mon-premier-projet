import re,sys
p='/home/user/mon-premier-projet/parking-rush/src/game.html'
s=open(p,encoding='utf-8').read()
def rep(old,new,count=1):
    global s
    if s.count(old)<1: sys.exit('MISSING: '+old[:90])
    s=s.replace(old,new,count)

# ---------- CSS accueil ----------
rep("#logoCar{width:100%;max-width:360px;height:120px;margin-top:6px}",
"""#logoCar{display:block;width:100%;max-width:340px;height:clamp(130px,27vh,240px);margin:10px auto 0}
.logo h1{font-size:clamp(40px,7.2vh,58px)}.logo h1 span{font-size:clamp(50px,8.8vh,72px)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.row2 .btn{font-size:18px;padding:13px 8px;display:flex;flex-direction:column;align-items:center;gap:2px;line-height:1.1}
.row2 .btn small{font-size:13px;font-weight:500;opacity:.8}
.modebtn{background:linear-gradient(180deg,rgba(255,255,255,.16),rgba(0,0,0,.25))}
.streak{color:#ffb347}
.chbar{width:100%;height:8px;border-radius:99px;background:rgba(0,0,0,.3);overflow:hidden;margin-top:6px}
.chbar i{display:block;height:100%;background:linear-gradient(90deg,var(--acc,#ffc93c),#fff3b0);border-radius:99px;transition:width .4s}
.achlist{max-height:52vh;overflow-y:auto;text-align:left;margin:8px -4px 0;padding:0 4px}
.ach{display:flex;gap:10px;align-items:center;padding:9px 6px;border-bottom:1px solid rgba(255,255,255,.08)}
.ach .ic{font-size:28px;width:40px;text-align:center;flex:none}
.ach.lock .ic{filter:grayscale(1);opacity:.35}
.ach b{font-size:16px;display:block}.ach span{font-size:13px;opacity:.75}
.ach .rw{margin-left:auto;font-size:13px;font-weight:700;color:#ffd54a;white-space:nowrap}
.ach.got .rw{color:#3ddc84}
#modeBar{display:none;width:100%;height:10px;border-radius:99px;background:rgba(0,0,0,.35);overflow:hidden}
#modeBar i{display:block;height:100%;width:100%;background:linear-gradient(90deg,#ff5a4d,#ffc93c 30%,#3ddc84);transition:width .25s linear}
#game.timed #modeBar{display:block}
.urgent{animation:pulse .5s infinite;color:#ff6b5b}
@media (prefers-reduced-motion:reduce){*{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
.btn:focus-visible,.lv:focus-visible,.tab:focus-visible{outline:3px solid #fff;outline-offset:2px}""")

# ---------- HTML accueil ----------
rep("""    <span class="pill">⭐ <span id="hStars">0</span></span>
    <button class="btn sq" id="bSettings">⚙️</button>""",
"""    <div class="row"><span class="pill">⭐ <span id="hStars">0</span></span><span class="pill"><i class="ci"></i> <span class="cCoins">0</span></span></div>
    <button class="btn sq" id="bSettings" aria-label="Réglages">⚙️</button>""")
rep("""    <button class="btn" id="bLevels">🗺️ Niveaux</button>
    <button class="btn" id="bDaily">📅 Défi du jour <span id="hDaily"></span></button>
    <button class="btn" id="bShop">🎨 Garage &amp; Skins</button>
  </div>
  <div class="small ts">1000 niveaux · tous résolubles</div>""",
"""    <div class="row2">
      <button class="btn" id="bLevels">🗺️ Niveaux<small id="hLvInfo">1000 parkings</small></button>
      <button class="btn" id="bDaily">📅 Défi du jour<small id="hDaily">Cadeau à gagner</small></button>
    </div>
    <div class="row2">
      <button class="btn modebtn" id="bChrono">⏱️ Chrono<small id="hChrono">3 min, un max de sorties</small></button>
      <button class="btn modebtn" id="bPrecis">🎯 Sans faute<small id="hPrecis">Peu de coups permis</small></button>
    </div>
    <div class="row2">
      <button class="btn" id="bShop">🎨 Garage</button>
      <button class="btn" id="bAch">🏆 Trophées<small id="hAch">0 / 0</small></button>
    </div>
  </div>
  <div class="small ts">Glisse ou touche une voiture pour la déplacer</div>""")

# ---------- niveaux : barre de progression ----------
rep("""<div class="name ts"><b id="chName"></b><span class="small" id="chInfo"></span></div>""",
"""<div class="name ts" style="flex:1;padding:0 10px"><b id="chName"></b><span class="small" id="chInfo"></span><div class="chbar"><i id="chBar" style="width:0"></i></div></div>""")
rep("""$('chInfo').textContent=`Niveaux ${chap*50+1}–${chap*50+50} · ${diffName(Math.round((o1+o2)/2))} · ${cs}/150 ⭐`;""",
"""$('chInfo').textContent=`Niveaux ${chap*50+1} à ${chap*50+50}, ${diffName(Math.round((o1+o2)/2)).toLowerCase()} : ${cs}/150 ⭐`;$('chBar').style.width=(cs/150*100)+'%';""")

# ---------- jeu : barre de temps ----------
rep("""  <div class="goal ts" id="gGoal"></div>""","""  <div id="modeBar"><i id="modeBarFill"></i></div>
  <div class="goal ts" id="gGoal"></div>""")

# ---------- noms de voitures trop proches de vraies marques ----------
rep("s6:['Rossa','Toro Jaune','Bleue Royale'","s6:['Flèche Rouge','Éclair Jaune','Bleue Royale'")
rep("'Sport Blanche','Classe G','Orange Fusion'","'Sport Blanche','Tout-Terrain Chic','Orange Fusion'")

# ---------- sauvegarde : nouveaux compteurs ----------
rep("daily:{},played:0};","daily:{},played:0,music:true,ach:{},perfects:0,dailyN:0,streak:{n:0,last:''},chronoBest:0,precisBest:0,hintsUsed:0};")
rep("if(!S.themes.includes(S.theme))S.themes.push(S.theme);\nfunction save()","if(!S.themes.includes(S.theme))S.themes.push(S.theme);\nif(!S.ach||typeof S.ach!=='object')S.ach={};if(!S.streak||typeof S.streak!=='object')S.streak={n:0,last:''};\nfunction save()")

open(p,'w',encoding='utf-8').write(s)
print('patch1 ok')
