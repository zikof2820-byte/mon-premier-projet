import { loadEngine, seriesGame } from "./engine.js";
onmessage = async ({ data }) => {
  try {
    const call = await loadEngine();
    let wins = 0, draws = 0, ranks = 0;
    for (let i = 0; i < data.games; i++) {
      const { req, side } = seriesGame(i, data, data.nf);
      call(req);
      const o = call({ op: "finish" }).outcome;
      if (data.mode === "survie") { ranks += o.rank[0]; wins += o.rank[0] === 1; }
      else if (o.winner === null) draws++;
      else wins += o.winner === side;
      postMessage({ done: i + 1, wins, draws, rank: ranks / (i + 1) });
    }
  } catch (e) { postMessage({ error: String(e.message || e) }); }
};
