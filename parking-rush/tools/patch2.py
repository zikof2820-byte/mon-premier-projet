import sys
p='/home/user/mon-premier-projet/parking-rush/src/game.html'
s=open(p,encoding='utf-8').read()
def rep(old,new):
    global s
    if s.count(old)!=1:
        import re as _re
        o2=_re.sub(r'(^|\n)  ',r'\1 ',old)
        if s.count(o2)==1: old=o2
        else: sys.exit(f'COUNT {s.count(old)}: '+old[:100])
    s=s.replace(old,new)

# ===== startLevel : modes =====
rep("""function startLevel(L,daily){AU.init();
  let lv;""","""let MODE=null; // null = partie normale ; {kind:'chrono'|'precis',...}
function startLevel(L,daily,keepMode){AU.init();if(!keepMode)MODE=null;
  let lv;""")
rep("""  $('gTitle').textContent=daily?'Défi du jour':CHAPTERS[Math.floor((L-1)/50)];
  $('gTag').textContent=daily?todayStr():'Niveau '+L;
  $('gOpt').textContent=G.opt;$('gMoves').textContent=0;
  $('gGoal').innerHTML=`${diffName(G.opt)} · ⭐⭐⭐ en ${G.opt} coups`+(daily?'':(S.best[L]?` · record ${S.best[L]}`:''));""",
"""  $('gTitle').textContent=daily?'Défi du jour':CHAPTERS[Math.floor((L-1)/50)];
  $('gTag').textContent=daily?todayStr():'Niveau '+L;
  $('gOpt').textContent=G.opt;$('gMoves').textContent=0;
  $('gGoal').innerHTML=`${diffName(G.opt)} · ⭐⭐⭐ en ${G.opt} coups`+(daily?'':(S.best[L]?` · record ${S.best[L]}`:''));
  $('game').classList.toggle('timed',!!(MODE&&MODE.kind==='chrono'));$('gTime').classList.remove('urgent');
  if(MODE&&MODE.kind==='chrono'){$('gTitle').textContent='Chrono';$('gTag').textContent='Parking n°'+(MODE.solved+1);$('gGoal').innerHTML=`Sors un max de voitures · +${CHRONO_BONUS} s par sortie`}
  if(MODE&&MODE.kind==='precis'){G.limit=G.opt+PRECIS_MARGIN;$('gOpt').textContent=G.limit;$('gTitle').textContent='Sans faute';$('gTag').textContent='Série : '+MODE.streak;$('gGoal').innerHTML=`Sors en <b>${G.limit}</b> coups maximum`}
  updHint();""")

# ===== pointerdown : mémoriser pour le toucher rapide =====
rep("""G.drag={i,start:v.p,a0:v.h?x:y,lo,hi,bumped:0,id:e.pointerId};""","""G.drag={i,start:v.p,a0:v.h?x:y,lo,hi,bumped:0,id:e.pointerId,t0:performance.now(),maxd:0};""")
rep("""  const raw=d.start+((v.h?x:y)-d.a0);let c=""","""  const raw=d.start+((v.h?x:y)-d.a0);d.maxd=Math.max(d.maxd,Math.abs((v.h?x:y)-d.a0));let c=""")

# ===== endDrag : toucher rapide + modes =====
rep("""function endDrag(e){const d=G&&G.drag;if(!d||e.pointerId!==d.id)return;G.drag=null;const v=G.V[d.i];const tgt=Math.max(d.lo,Math.min(d.hi,Math.round(v.x)));
  v.p=tgt;if(tgt!==d.start){G.moves++;G.hist.push({i:d.i,from:d.start});G.hint=null;$('gMoves').textContent=G.moves;pop($('gMovesPill'));AU.snap();vib(12);dust(d.i,tgt>d.start?1:-1);
   if(v.hero&&tgt===4)win();}}""",
"""function endDrag(e){const d=G&&G.drag;if(!d||e.pointerId!==d.id)return;G.drag=null;const v=G.V[d.i];let tgt=Math.max(d.lo,Math.min(d.hi,Math.round(v.x)));
  // toucher rapide (sans glisser) : la voiture file jusqu'au bout, du côté touché
  if(e.type==='pointerup'&&d.maxd<.15&&performance.now()-d.t0<350){const side=d.a0-(d.start+v.len/2),canF=d.hi>d.start,canB=d.lo<d.start;
   if(canF&&(side>=0||!canB))tgt=d.hi;else if(canB)tgt=d.lo;else{AU.err();v.sq=.6}}
  v.p=tgt;if(tgt!==d.start){G.moves++;G.hist.push({i:d.i,from:d.start});G.hint=null;$('gMoves').textContent=G.moves;pop($('gMovesPill'));AU.snap();vib(12);dust(d.i,tgt>d.start?1:-1);
   if(v.hero&&tgt===4)win();
   else if(MODE&&MODE.kind==='precis'&&G.moves>=G.limit)setTimeout(()=>{if(G&&!G.won)precisFail()},350);}}""")

# ===== win : modes =====
rep("""function win(){G.won=true;const hero=G.V[0];hero.exiting=true;hero.vel=.02;AU.vroom();vib([30,40,60]);""",
"""function win(){G.won=true;const hero=G.V[0];hero.exiting=true;hero.vel=.02;AU.vroom();vib([30,40,60]);
 S.played++;if(G.moves<=G.opt)S.perfects=(S.perfects||0)+1;save();
 if(MODE){const m=MODE,lvL=G.L;
  if(m.kind==='chrono'){m.solved++;m.end+=CHRONO_BONUS*1000;floatText('+'+CHRONO_BONUS+' s','#3ddc84')}
  else{m.streak++;floatText('Série '+m.streak+' 🔥','#ffc93c')}
  setTimeout(()=>{if(MODE!==m||cur!=='game')return;AU.coin();confetti(40);checkAch();nextModeLevel()},950);return}""")
rep("""  S.coins+=reward;S.played++;S.winAd=(S.winAd||0)+1;save();updCoins();""","""  S.coins+=reward;S.winAd=(S.winAd||0)+1;save();updCoins();setTimeout(checkAch,1800);""")

# ===== défi du jour : série de jours =====
rep("""if(!S.daily[d]){S.daily[d]=1;reward=60;first=true;S.gems=(S.gems||0)+10;setTimeout(()=>toast('+10 💎 bonus du défi'),1600)}""",
"""if(!S.daily[d]){S.daily[d]=1;const y=new Date();y.setDate(y.getDate()-1);const ys=y.getFullYear()+'-'+String(y.getMonth()+1).padStart(2,'0')+'-'+String(y.getDate()).padStart(2,'0');
  S.streak={n:S.streak.last===ys?S.streak.n+1:1,last:d};S.dailyN=(S.dailyN||0)+1;reward=60+10*Math.min(S.streak.n-1,7);first=true;S.gems=(S.gems||0)+10;
  setTimeout(()=>toast(S.streak.n>1?`🔥 ${S.streak.n} jours de suite ! +10 💎`:'+10 💎 bonus du défi'),1600)}""")

# ===== secousse =====
rep(""" G.shake=0;
""",""" if(G.shake>.3){c.translate((Math.random()-.5)*G.shake,(Math.random()-.5)*G.shake);G.shake*=.82}else G.shake=0;
""")

# ===== chrono : affichage du temps =====
rep(""" if(!G.won)$('gTime').textContent=fmtTime(Date.now()-G.t0);""",
""" if(MODE&&MODE.kind==='chrono'){const left=Math.max(0,MODE.end-Date.now());$('gTime').textContent=fmtTime(left+999);$('modeBarFill').style.width=Math.min(100,left/CHRONO_TIME*100)+'%';
  const urg=left<15000;$('gTime').classList.toggle('urgent',urg);if(urg&&Math.ceil(left/1000)!==MODE.tick){MODE.tick=Math.ceil(left/1000);AU.tone(880,.05,'square',.04)}
  if(left<=0&&!MODE.over)chronoEnd();return}
 if(!G.won)$('gTime').textContent=fmtTime(Date.now()-G.t0);""")

# ===== undo / restart / indice dans les modes =====
rep("""$('gUndo').onclick=()=>{if(!G||G.won||!G.hist.length){AU.err();return}""","""$('gUndo').onclick=()=>{if(MODE&&MODE.kind==='precis'){AU.err();toast('Pas de retour en arrière en Sans faute');return}if(!G||G.won||!G.hist.length){AU.err();return}""")
rep("""$('gRestart').onclick=()=>{if(!G)return;AU.tap();G.daily?playDaily():startLevel(G.L)};""",
"""$('gRestart').onclick=()=>{if(!G)return;if(MODE){if(MODE.kind==='precis'){AU.err();toast('Pas de recommencer en Sans faute');return}if(G.won)return;AU.tap();startLevel(G.L,null,true);return}AU.tap();G.daily?playDaily():startLevel(G.L)};""")
rep("""$('gHint').onclick=()=>{if(!G||G.won)return;AU.init();""","""$('gHint').onclick=()=>{if(!G||G.won)return;AU.init();if(MODE){AU.err();toast('Pas d\\'indice dans ce mode 💪');return}""")
rep("""S.hints--;save();updHint();G.hint=path[0];""","""S.hints--;S.hintsUsed=(S.hintsUsed||0)+1;save();updHint();G.hint=path[0];""")
rep("""$('gBack').onclick=()=>{AU.tap();if(G&&G.daily)show('home');""","""$('gBack').onclick=()=>{AU.tap();if(MODE){const m=MODE;MODE=null;if(G)G.won=true;show('home');if(m.kind==='chrono'&&m.solved)toast('Partie Chrono abandonnée');return}if(G&&G.daily)show('home');""")
rep("""function updHint(){$('gHint').innerHTML=S.hints>0?""","""function updHint(){if(MODE){$('gHint').innerHTML=MODE.kind==='chrono'?`⏱️ <span class="cost">${MODE.solved} sorties</span>`:`🔥 <span class="cost">série ${MODE.streak}</span>`;return}$('gHint').innerHTML=S.hints>0?""")

# ===== achat boutique -> trophées =====
rep("""(isTh?S.themes:S.heroes).push(it.id);AU.coin();confetti(60);toast('Débloqué : '+it.name+' 🎉')}else AU.tap();""",
"""(isTh?S.themes:S.heroes).push(it.id);AU.coin();confetti(60);toast('Débloqué : '+it.name+' 🎉');setTimeout(checkAch,2300)}else AU.tap();""")

# ===== réinitialisation complète =====
rep("""S=Object.assign({},DEF,{daily:{},stars:{},best:{},themes:['b3_0'],heroes:['s0_8']});""","""S=Object.assign({},DEF,{daily:{},stars:{},best:{},themes:['b3_0'],heroes:['s0_8'],ach:{},streak:{n:0,last:''}});""")

# ===== réglages : musique =====
rep("""modal(`<h2>Réglages</h2>${sw('sound','🔊 Sons')}${sw('vib','📳 Vibrations')}""","""modal(`<h2>Réglages</h2>${sw('music','🎵 Musique')}${sw('sound','🔊 Sons')}${sw('vib','📳 Vibrations')}""")
rep("""s.onclick=()=>{S[s.dataset.k]=!S[s.dataset.k];s.classList.toggle('on',S[s.dataset.k]);save();AU.tap();vib(20)});""","""s.onclick=()=>{S[s.dataset.k]=!S[s.dataset.k];s.classList.toggle('on',S[s.dataset.k]);save();AU.tap();vib(20);if(s.dataset.k==='music')MUSIC.sync()});""")

# ===== accueil =====
rep("""function updHome(){$('hStars').textContent=totalStars();$('hLvl').textContent='· Niv. '+Math.min(S.unlocked,1000);$('hDaily').textContent=S.daily[todayStr()]?'✅':'🎁'}""",
"""function updHome(){$('hStars').textContent=totalStars();$('hLvl').textContent='· Niv. '+Math.min(S.unlocked,1000);
 const done=!!S.daily[todayStr()],sk=S.streak&&S.streak.n||0;$('hDaily').innerHTML=done?(sk>1?`<span class="streak">🔥 ${sk} jours</span> ✅`:'Réussi ✅'):(sk>0&&S.streak.last===yesterdayStr()?`<span class="streak">🔥 Garde ta série (${sk})</span>`:'Cadeau à gagner 🎁');
 $('hLvInfo').textContent=Object.keys(S.stars).length+' / 1000 finis';
 $('hChrono').textContent=S.chronoBest?'Record : '+S.chronoBest+' sorties':'3 min, un max de sorties';
 $('hPrecis').textContent=S.precisBest?'Record : série de '+S.precisBest:'Peu de coups permis';
 $('hAch').textContent=ACH.filter(a=>S.ach[a.id]).length+' / '+ACH.length}""")
rep("""$('bShop').onclick=()=>{AU.init();AU.tap();openShop(false)};""","""$('bShop').onclick=()=>{AU.init();AU.tap();openShop(false)};
$('bChrono').onclick=()=>{AU.init();AU.tap();startMode('chrono')};
$('bPrecis').onclick=()=>{AU.init();AU.tap();startMode('precis')};
$('bAch').onclick=()=>{AU.init();AU.tap();showAch()};""")

# ===== boucle : démo + musique =====
rep("""else if(cur==='home')drawLogo();""","""else if(cur==='home')drawDemo();""")

open(p,'w',encoding='utf-8').write(s)
print('patch2 ok')
