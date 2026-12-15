import sys
p='/home/user/mon-premier-projet/parking-rush/src/game.html'
s=open(p,encoding='utf-8').read()
MARK="/* ================= MODAL / TOAST ================= */"
assert s.count(MARK)==1
NEW=r"""/* ================= MODES CHRONO ET SANS FAUTE ================= */
const CHRONO_TIME=180000,CHRONO_BONUS=10,PRECIS_MARGIN=2;
function yesterdayStr(){const y=new Date();y.setDate(y.getDate()-1);return y.getFullYear()+'-'+String(y.getMonth()+1).padStart(2,'0')+'-'+String(y.getDate()).padStart(2,'0')}
function startMode(kind){
 const chrono=kind==='chrono';
 MODE=chrono?{kind,solved:0,end:0,prevBest:S.chronoBest||0,used:{}}:{kind,streak:0,prevBest:S.precisBest||0,used:{}};
 const m=MODE;
 modal(chrono?`<h2>⏱️ Chrono</h2><p>Tu as <b>3 minutes</b> pour sortir le plus de voitures possible.</p><p>Chaque sortie rapporte <b>+${CHRONO_BONUS} secondes</b>. Les parkings deviennent de plus en plus durs.</p><p class="small">Record : ${S.chronoBest||0} sorties</p><div class="row"><button class="btn" id="mBack">Retour</button><button class="btn primary" id="mGo">Démarrer</button></div>`
  :`<h2>🎯 Sans faute</h2><p>Sors ta voiture en <b>${PRECIS_MARGIN} coups de plus</b> que l'idéal, pas un de plus.</p><p>Chaque réussite allonge ta série. Pas d'indice, pas de retour en arrière.</p><p class="small">Record : série de ${S.precisBest||0}</p><div class="row"><button class="btn" id="mBack">Retour</button><button class="btn primary" id="mGo">Démarrer</button></div>`);
 $('mBack').onclick=()=>{AU.tap();closeModal();MODE=null};
 $('mGo').onclick=()=>{AU.tap();closeModal();if(MODE!==m)return;if(chrono)m.end=Date.now()+CHRONO_TIME;nextModeLevel()}}
function nextModeLevel(){const m=MODE;if(!m||m.over)return;const n=m.kind==='chrono'?m.solved:m.streak;
 const lo=Math.min(950,1+n*28),hi=Math.min(1000,lo+40);let L,tries=0;do{L=lo+Math.floor(Math.random()*(hi-lo+1));tries++}while(m.used[L]&&tries<30);m.used[L]=1;
 if(m.kind==='chrono'&&m.solved>(S.chronoBest||0))S.chronoBest=m.solved;
 if(m.kind==='precis'&&m.streak>(S.precisBest||0))S.precisBest=m.streak;save();
 startLevel(L,null,true)}
function modeResult(title,big,label,extra,reward,again){
 if(reward){S.coins+=reward;save();updCoins();setTimeout(()=>AU.coin(),700)}
 modal(`<h2>${title}</h2><div class="bigstars" style="color:#ffd54a;text-shadow:0 4px 0 #c78b00">${big}</div><p>${label}</p>${extra}${reward?`<div class="reward">+${reward} <i class="ci"></i></div>`:''}<div class="row"><button class="btn sq" id="mHome" aria-label="Accueil">☰</button><button class="btn primary" id="mAgain">Rejouer ↻</button></div>`);
 $('mHome').onclick=()=>{AU.tap();closeModal();MODE=null;show('home')};
 $('mAgain').onclick=()=>{AU.tap();closeModal();startMode(again)};
 setTimeout(checkAch,1500)}
function chronoEnd(){const m=MODE;m.over=true;if(G)G.won=true;const n=m.solved,rec=n>m.prevBest;S.chronoBest=Math.max(S.chronoBest||0,n);save();
 $('gTime').classList.remove('urgent');if(rec&&n){AU.win();confetti()}else AU.err();vib([40,40,80]);
 modeResult('Temps écoulé !',n,n>1?'voitures sorties':'voiture sortie',rec&&n?'<p>🏆 Nouveau record !</p>':`<p class="small">Record : ${S.chronoBest}</p>`,n*6,'chrono')}
function precisFail(){const m=MODE;if(!m||m.over)return;m.over=true;G.won=true;G.shake=10;const n=m.streak,rec=n>m.prevBest;S.precisBest=Math.max(S.precisBest||0,n);save();
 AU.err();vib([60,40,60]);
 setTimeout(()=>modeResult('Raté !',n,n>1?'parkings réussis à la suite':'parking réussi',`<p class="small">Tu as atteint ${G.limit} coups sans sortir.</p>`+(rec&&n?'<p>🏆 Nouveau record !</p>':`<p class="small">Record : série de ${S.precisBest}</p>`),n*8,'precis'),500)}

/* ================= TROPHÉES ================= */
const nDone=()=>Object.keys(S.stars).length,n3=()=>Object.values(S.stars).filter(x=>x>=3).length;
const ACH=[
 {id:'w1',ic:'🚗',n:'Premier départ',d:'Termine ton premier niveau',t:()=>nDone()>=1,r:{c:30}},
 {id:'w10',ic:'🅿️',n:'Habitué',d:'Termine 10 niveaux',t:()=>nDone()>=10,r:{c:80}},
 {id:'w50',ic:'🏙️',n:'Roi du quartier',d:'Termine 50 niveaux',t:()=>nDone()>=50,r:{c:200}},
 {id:'w100',ic:'🛣️',n:'Centurion',d:'Termine 100 niveaux',t:()=>nDone()>=100,r:{g:20}},
 {id:'w250',ic:'🌆',n:'Légende urbaine',d:'Termine 250 niveaux',t:()=>nDone()>=250,r:{g:40}},
 {id:'s10',ic:'⭐',n:'Collectionneur',d:'Obtiens 3 étoiles sur 10 niveaux',t:()=>n3()>=10,r:{c:100}},
 {id:'s50',ic:'🌟',n:'Perfectionniste',d:'Obtiens 3 étoiles sur 50 niveaux',t:()=>n3()>=50,r:{g:15}},
 {id:'p25',ic:'🧠',n:'Cerveau',d:'Gagne 25 fois avec le nombre idéal de coups',t:()=>(S.perfects||0)>=25,r:{c:150}},
 {id:'nohint',ic:'💪',n:'Sans aide',d:"Termine 20 niveaux sans jamais prendre d'indice",t:()=>nDone()>=20&&!S.hintsUsed,r:{g:10}},
 {id:'d1',ic:'📅',n:'Rendez-vous',d:'Réussis un défi du jour',t:()=>(S.dailyN||0)>=1,r:{c:50}},
 {id:'d3',ic:'🔥',n:'En feu',d:'Réussis le défi du jour 3 jours de suite',t:()=>(S.streak.n||0)>=3,r:{g:10}},
 {id:'d7',ic:'🗓️',n:'Fidèle',d:'Réussis le défi du jour 7 jours de suite',t:()=>(S.streak.n||0)>=7,r:{g:30}},
 {id:'c5',ic:'⏱️',n:'Rapide',d:'Sors 5 voitures en Chrono',t:()=>(S.chronoBest||0)>=5,r:{c:80}},
 {id:'c12',ic:'⚡',n:'Éclair',d:'Sors 12 voitures en Chrono',t:()=>(S.chronoBest||0)>=12,r:{g:15}},
 {id:'f5',ic:'🎯',n:'Précis',d:'Fais une série de 5 en Sans faute',t:()=>(S.precisBest||0)>=5,r:{c:80}},
 {id:'f12',ic:'🏹',n:"Tireur d'élite",d:'Fais une série de 12 en Sans faute',t:()=>(S.precisBest||0)>=12,r:{g:15}},
 {id:'shop1',ic:'🎨',n:'Nouveau look',d:'Achète un parking ou une voiture',t:()=>S.themes.length+S.heroes.length>=3,r:{c:50}},
 {id:'shop6',ic:'🏎️',n:'Garage plein',d:'Possède 6 voitures',t:()=>S.heroes.length>=6,r:{g:10}}];
const rwTxt=r=>r.g?`+${r.g} 💎`:`+${r.c} <i class="ci"></i>`;
let achQ=[],achBusy=false;
function checkAch(){let got=false;for(const a of ACH){if(S.ach[a.id])continue;let ok=false;try{ok=a.t()}catch(e){}
  if(ok){S.ach[a.id]=1;got=true;if(a.r.g)S.gems=(S.gems||0)+a.r.g;else S.coins+=a.r.c;achQ.push(`🏆 ${a.n} · ${rwTxt(a.r)}`)}}
 if(got){save();updCoins();if(cur==='home')updHome();runAchQ()}}
function runAchQ(){if(achBusy||!achQ.length)return;achBusy=true;const m=achQ.shift();toast(m);AU.star(2);vib([20,30,20]);setTimeout(()=>{achBusy=false;runAchQ()},2300)}
function showAch(){const got=ACH.filter(a=>S.ach[a.id]).length;
 modal(`<h2>Trophées</h2><p class="small">${got} sur ${ACH.length} gagnés</p><div class="achlist">${ACH.map(a=>`<div class="ach ${S.ach[a.id]?'got':'lock'}"><div class="ic">${a.ic}</div><div><b>${a.n}</b><span>${a.d}</span></div><div class="rw">${S.ach[a.id]?'✔':rwTxt(a.r)}</div></div>`).join('')}</div><div class="row"><button class="btn primary" onclick="closeModal()">OK</button></div>`)}

/* ================= MUSIQUE (générée, sans fichier) ================= */
const MUSIC={iv:null,next:0,step:0,
 sync(){const c=AU.c,want=!!(S.music&&c&&!document.hidden);
  if(want&&!this.iv){this.next=c.currentTime+.15;this.iv=setInterval(()=>this.tick(),70)}
  else if(!want&&this.iv){clearInterval(this.iv);this.iv=null}},
 tick(){const c=AU.c;if(!c||c.state!=='running')return;const spb=60/108/2;if(this.next<c.currentTime)this.next=c.currentTime+.05;
  while(this.next<c.currentTime+.3){this.note(this.step,this.next);this.next+=spb;this.step++}},
 play(f,t,d,type,v){const c=AU.c,o=c.createOscillator(),g=c.createGain();o.type=type;o.frequency.value=f;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(v,t+.015);g.gain.exponentialRampToValueAtTime(.0008,t+d);o.connect(g).connect(c.destination);o.start(t);o.stop(t+d+.05)},
 note(i,t){const prog=[[0,4,7],[-3,0,4],[-7,-3,0],[-5,-1,2]],ch=prog[Math.floor(i/16)%4],f=n=>261.63*Math.pow(2,n/12);
  const arp=[0,1,2,1,2,1,0,1][i%8];this.play(f(ch[arp]+12),t,.24,'triangle',.028);
  if(i%4===0)this.play(f(ch[0]-12),t,.45,'sine',.07);
  if(i%32===28||i%32===30)this.play(f(ch[2]+24),t,.3,'sine',.018)}};
document.addEventListener('visibilitychange',()=>{try{if(AU.c){document.hidden?AU.c.suspend():AU.c.resume()}MUSIC.sync()}catch(e){}});

/* ================= ACCUEIL : PARKING QUI SE RÉSOUT TOUT SEUL ================= */
const DEMO_LEVELS=[14,31,52,77,103,160,215];let DEMO=null;
function newDemo(){const k=DEMO?DEMO.k+1:0,L=DEMO_LEVELS[k%DEMO_LEVELS.length],lv=parseLevel(LEVELS[L],L);
 const V=lv.V.map((v,i)=>Object.assign(v,{x:v.p,vel:0,ap:-i*.08}));
 const path=solvePath(V.map(v=>({h:v.h,len:v.len,line:v.line})),encode(V.map(v=>v.p)))||[];
 DEMO={k,V,path,step:0,wait:70,exiting:false,fade:1}}
function drawDemo(){const w=lc.clientWidth,h=lc.clientHeight;if(!w||!h)return;const dpr=Math.min(2,devicePixelRatio||1);
 if(lc.width!==Math.round(w*dpr)||lc.height!==Math.round(h*dpr)){lc.width=Math.round(w*dpr);lc.height=Math.round(h*dpr)}
 if(!DEMO)newDemo();const D=DEMO,th=TH(),hero=HE(),c=lctx;c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,w,h);
 const fr=.3,Sd=Math.floor(Math.min(h/(6+2*fr),w/(6.6+2*fr))),Fd=Math.round(Sd*fr),FW=2*Fd+6*Sd,BW=FW+Math.round(Sd*.6),ox=Math.round((w-BW)/2),oy=Math.round((h-FW)/2);
 c.save();c.globalAlpha=D.fade;c.translate(ox,oy);
 c.fillStyle=th.floor;c.fillRect(FW-Fd,Fd+2*Sd,BW-FW+Fd,Sd);
 drawFrame(c,th,FW,FW,Fd);c.fillStyle=th.floor;c.fillRect(FW-Fd-1,Fd+2*Sd+Sd*.04,BW-FW+Fd+1,Sd*.92);drawFloor(c,th,Fd,Fd,6,6,Sd);
 // flèches de sortie
 c.save();c.strokeStyle=th.exit;c.lineWidth=Sd*.08;c.lineCap='round';for(let k=0;k<2;k++){const ph=((T*.02)+k/2)%1,x=FW-Fd*.3+ph*(BW-FW+Fd*.3);c.globalAlpha=D.fade*Math.sin(ph*Math.PI);c.beginPath();c.moveTo(x-Sd*.08,Fd+2.3*Sd);c.lineTo(x+Sd*.08,Fd+2.5*Sd);c.lineTo(x-Sd*.08,Fd+2.7*Sd);c.stroke()}c.restore();
 // logique : un coup toutes les ~0,6 s
 if(D.wait>0)D.wait--;
 else if(D.step<D.path.length){const m=D.path[D.step++];D.V[m.i].p=m.to;D.wait=D.step===D.path.length?20:36}
 else if(!D.exiting){D.exiting=true;D.V[0].vel=.02}
 for(const v of D.V){if(v.ap<1)v.ap+=.06;if(v===D.V[0]&&D.exiting){v.vel+=.012;v.x+=v.vel;continue}v.vel+=(v.p-v.x)*.24;v.vel*=.6;v.x+=v.vel}
 if(D.exiting&&D.V[0].x>7.5){D.fade-=.05;if(D.fade<=0){newDemo();DEMO.fade=0}}else if(D.fade<1)D.fade=Math.min(1,D.fade+.05);
 for(const v of D.V){if(v.ap<=0)continue;const cx=v.h?Fd+(v.x+v.len/2)*Sd:Fd+(v.line+.5)*Sd,cy=v.h?Fd+(v.line+.5)*Sd:Fd+(v.x+v.len/2)*Sd;
  const o={img:v.hero?(hero.img?getImg('s',hero.img):null):(th.img?getImg('s',npcImg(v)):null),style:th.style,truck:v.len===3,hero:v.hero,deco:v.hero?hero.deco:null,t:T,night:th.night,acc:th.acc[0],scale:easeBack(Math.min(1,v.ap))};
  if(v.hero&&v.x>5)o.alpha=D.fade*Math.max(0,1-(v.x-5)/2.4);
  drawCar(c,cx,cy,v.len*Sd-Sd*.16,Sd*.78,ang(v),v.hero?heroColor(hero,T):th.cars[v.ci%th.cars.length],o)}
 c.restore()}
lc.addEventListener('click',()=>$('bPlay').onclick());

"""
s=s.replace(MARK,NEW+MARK)
# AU.init -> musique
old="init(){if(!this.c){try{this.c=new(window.AudioContext||window.webkitAudioContext)()}catch(e){}}if(this.c&&this.c.state==='suspended')this.c.resume()},"
assert s.count(old)==1
s=s.replace(old,"init(){if(!this.c){try{this.c=new(window.AudioContext||window.webkitAudioContext)()}catch(e){}}if(this.c&&this.c.state==='suspended')this.c.resume();try{MUSIC.sync()}catch(e){}},")
open(p,'w',encoding='utf-8').write(s)
print('patch3 ok')
