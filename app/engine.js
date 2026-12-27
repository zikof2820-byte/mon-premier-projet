// Charge le moteur WebAssembly. Une instance par page ou par tâche de fond.
export async function loadEngine() {
  const res = await fetch(new URL("arena.wasm", import.meta.url));
  if (!res.ok) throw new Error("Moteur introuvable");
  const { instance } = await WebAssembly.instantiate(await res.arrayBuffer(), {});
  const x = instance.exports, enc = new TextEncoder(), dec = new TextDecoder();
  return (req) => {
    const b = enc.encode(JSON.stringify(req));
    const p = x.alloc(b.length);
    new Uint8Array(x.memory.buffer, p, b.length).set(b);
    const n = x.call(p, b.length);
    const out = JSON.parse(dec.decode(new Uint8Array(x.memory.buffer, x.result_ptr(), n)));
    if (out.error) throw new Error(out.error);
    return out;
  };
}
/** Partie d'équipe : mêmes combattants des deux côtés, côtés alternés. */
export function seriesGame(i, { mode, map, foe, delay }, nf) {
  let s = (i >> 1) * 7919 + 13;
  const r = () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648;
  if (mode === "survie") {
    return { req: { op: "new", mode, map, picks: Array.from({ length: 10 }, () => Math.floor(r() * nf)), players: ["arena", ...Array(9).fill(foe)], delay_ms: delay, seed: i + 1 }, side: 0 };
  }
  const comp = [0, 1, 2].map(() => Math.floor(r() * nf)), side = i % 2;
  return { req: { op: "new", mode, map, picks: [...comp, ...comp], players: Array.from({ length: 6 }, (_, k) => ((k / 3) | 0) === side ? "arena" : foe), delay_ms: delay, seed: i + 1 }, side };
}
