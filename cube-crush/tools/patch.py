#!/usr/bin/env python3
"""Fluidité : applique les retouches sur original.html -> dist/Cube_Crush_Infini.html"""
import os
here=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s=open(os.path.join(here,'original.html'),encoding='utf-8').read()
def rep(a,b):
    global s
    n=s.count(a); assert n==1,(n,a[:80]); s=s.replace(a,b)

# 1) Pose d'une pièce : un seul recalcul de mise en page pour relancer le rebond
#    des blocs posés (avant : un recalcul complet par bloc).
rep('el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop");',
    'popEls.push(el);')
rep('  render(refill);\n  p.s.forEach((row, i) => row.forEach((v, j) => {',
    '  render(false);\n  const popEls = [];   // FLUIDE : rebond relancé en un seul passage\n  p.s.forEach((row, i) => row.forEach((v, j) => {')
rep('''      if (snug) { const t = document.createElement("div"); t.className = "thumb"; t.textContent = "👍"; el.appendChild(t); setTimeout(() => t.remove(), 800); }
    }
  }));''','''      if (snug) { const t = document.createElement("div"); t.className = "thumb"; t.textContent = "👍"; el.appendChild(t); setTimeout(() => t.remove(), 800); }
    }
  }));
  if (popEls.length) { popEls.forEach(e => e.classList.remove("pop")); requestAnimationFrame(() => popEls.forEach(e => e.classList.add("pop"))); }''')

# 2) Nouvelles pièces calculées juste APRÈS l'image de la pose (et non pendant) :
#    la pose et l'explosion s'affichent sans attendre la recherche des 3 pièces.
rep('  const refill = run.tray.every(x => !x);\n  if (refill) run.tray = makeTray(run);\n',
    '  const refill = run.tray.every(x => !x);\n')
rep('  store();\n  checkStuck(L.n ? 1000 : 500);\n  return true;',
    '''  if (refill) refillSoon(run, L.n ? 1000 : 500);
  else { store(); checkStuck(L.n ? 1000 : 500); }
  return true;''')
rep('/* ---------- Fin de partie et seconde chance ---------- */',
    '''/* FLUIDE : le plateau s'affiche d'abord ; la recherche des 3 nouvelles pièces se fait
   ensuite en petits morceaux (un par image), sans bloquer les animations. */
let refillGo = null;
function refillSoon(rr, delay) {
  const tk = token, gen = makeTrayG(rr);
  let res = null;
  const finish = () => {
    refillGo = null;
    if (!rr.tray.every(x => !x)) return;
    rr.tray = res;
    if (tk !== token || rr !== run) { if (save[runSlot(rr)] === rr) persist(); return; }
    renderTray(true); store(); checkStuck(delay);
  };
  const step = () => {
    if (res) return;
    const t0 = performance.now(); let r;
    do r = gen.next(); while (!r.done && performance.now() - t0 < 6);   // ~6 ms par tranche, l'écran respire entre deux
    if (r.done) { res = r.value; finish(); } else setTimeout(step, 0);
  };
  refillGo = () => { if (res) return; let r; while (!(r = gen.next()).done); res = r.value; finish(); };
  requestAnimationFrame(() => setTimeout(step, 0));
}
/* ---------- Fin de partie et seconde chance ---------- */''')
# makeTray découpé en étapes (générateur) ; makeTray() garde exactement le même comportement
rep('function makeTray(run, small = false) {', 'function* makeTrayG(run, small = false) {')
rep('''    if (shapes) return shapes.sort(() => Math.random() - .5).map(sh => makePiece(hard, false, need, sh));
  }''', '''    if (shapes) return shapes.sort(() => Math.random() - .5).map(sh => makePiece(hard, false, need, sh));
    yield;
  }''')
rep('    const shapes = bigShapes(run.grid);\n', '    yield;\n    const shapes = bigShapes(run.grid);\n')
rep('/* V18.52 : « Continuer » après une pub', '''function makeTray(run, small = false) { const g = makeTrayG(run, small); let r; while (!(r = g.next()).done); return r.value; }
/* V18.52 : « Continuer » après une pub''')
# sécurité : toute sauvegarde ou sortie avant l'arrivée des pièces les calcule tout de suite
rep('function store() { save[runSlot(run)] = run;',
    'function store() { if (run && run.tray && run.tray.every(x => !x) && refillGo) { refillGo(); return; } save[runSlot(run)] = run;')
rep('    if (ok) place(d.idx, d.at[0], d.at[1]);', '    if (ok) place(d.idx, d.at[0], d.at[1], d.b);')
rep('function place(idx, r, c) {', 'function place(idx, r, c, rect) {')
rep('  const b = $("board").getBoundingClientRect(), size = b.width / N;\n  const px', '  const b = rect || $("board").getBoundingClientRect(), size = b.width / N;\n  const px')
# recherches découpées en petites tranches (une position de départ à la fois)
rep('function clearingShapes(grid) {', 'function* clearingShapes(grid) {\n  let ys = 0;')
rep('function bigShapes(grid) {', 'function* bigShapes(grid) {\n  let ys = 0;')
rep('    for (const st of beam) for (let q = 0; q < PL.length; q++) {\n', '    for (const st of beam) for (let q = 0; q < PL.length; q++) {\n      if (q === 0 && ++ys) yield;\n')
rep('    for (const st of beam) for (const q of order) {\n', '    for (const st of beam) for (const q of order) {\n      if (q === order[0] && ++ys) yield;\n')
rep('    const shapes = clearingShapes(run.grid);', '    const shapes = yield* clearingShapes(run.grid);')
rep('    yield;\n    const shapes = bigShapes(run.grid);', '    yield;\n    const shapes = yield* bigShapes(run.grid);')
open(os.path.join(here,'dist','Cube_Crush_Infini.html'),'w',encoding='utf-8').write(s)
print('OK',len(s.encode()))
