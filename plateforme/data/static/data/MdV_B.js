// Écran MdV_B : sensibilité de la valeur au taux, valeur de réalisation.
(function () {
  const r = Commun.donnees();
  if (!r) return;
  const B = r.B;

  // ---------------------------------------------------------------- 1. Sensibilité au taux
  (function sensibilite() {
    const W = 640, H = 250, g = 64, d = 24, h = 16, bas = 40;
    const t0 = B.taux, pas = 0.0005;
    // Prix réel d'une vente tirée au hasard : il se place sur la courbe, au taux qui le donnerait
    const tr = r.vente && r.vente.taux_implicite >= 0.02 && r.vente.taux_implicite <= 0.15 ? r.vente.taux_implicite : null;
    const debut = Math.max(0.02, Math.min(t0 - 0.015, tr ? tr - 0.003 : 1));
    const fin = Math.max(t0 + 0.015, tr ? tr + 0.003 : 0);
    const taux = [];
    for (let t = debut; t <= fin + 1e-9; t += pas) taux.push(t);
    const val = (t) => B.loyer_an / t - B.cout_dpe;
    const vs = taux.map(val);
    const ymin = Math.min(...vs) * 0.95, ymax = Math.max(...vs) * 1.03;
    const x = (t) => g + (t - taux[0]) / (taux[taux.length - 1] - taux[0]) * (W - g - d);
    const y = (v) => h + (ymax - v) / (ymax - ymin) * (H - h - bas);
    const s = Commun.svg(W, H);
    document.getElementById("graph-sensibilite").appendChild(s);   // dans la page tout de suite : on mesure les textes

    // Grille horizontale discrète, sur des valeurs rondes (5, 10, 20, 25, 50 k€...)
    const brut = (ymax - ymin) / 4, puissance = Math.pow(10, Math.floor(Math.log10(brut)));
    const pasY = [1, 2, 2.5, 5, 10].map((m) => m * puissance).find((p) => p >= brut);
    for (let v = Math.ceil(ymin / pasY) * pasY; v <= ymax; v += pasY) {
      s.appendChild(Commun.el("line", { x1: g, x2: W - d, y1: y(v), y2: y(v), stroke: Commun.FILET }));
      s.appendChild(Commun.el("text", { x: g - 8, y: y(v) + 4, "text-anchor": "end", class: "discret" }, Commun.keuros(v)));
    }
    [-0.01, -0.005, 0, 0.005, 0.01].forEach((e) => {
      const t = t0 + e;
      if (t < taux[0]) return;
      s.appendChild(Commun.el("text", { x: x(t), y: H - bas + 18, "text-anchor": "middle", class: "discret" }, Commun.pct(t, 2)));
    });
    s.appendChild(Commun.el("text", { x: (g + W - d) / 2, y: H - 4, "text-anchor": "middle", class: "discret" }, "Taux de rendement retenu"));

    const chemin = taux.map((t, i) => `${i ? "L" : "M"}${x(t).toFixed(1)},${y(val(t)).toFixed(1)}`).join(" ");
    s.appendChild(Commun.el("path", { d: chemin, fill: "none", stroke: Commun.NUIT, "stroke-width": 2 }));

    // Les points d'abord, les étiquettes ensuite : chacune prend la première place libre autour de son point
    // (ni sur une autre étiquette, ni sur un point, ni sur la courbe ; si possible pas sur les pointillés).
    const etiquettes = [], obstacles = [], pointilles = [];
    const point = (px, py, rayon) => obstacles.push({ x0: px - rayon, x1: px + rayon, y0: py - rayon, y1: py + rayon });
    [[-0.005, "Taux −0,5 pt"], [0.005, "Taux +0,5 pt"]].forEach(([e, nom]) => {
      const t = t0 + e, v = val(t);
      if (t < taux[0]) return;
      Commun.bulle(s.appendChild(Commun.el("circle", { cx: x(t), cy: y(v), r: 4.5, fill: "#fff", stroke: Commun.NUIT, "stroke-width": 2 })),
        `${nom} : ${Commun.euros(v)} (${Commun.pct(v / B.valeur - 1)})`);
      point(x(t), y(v), 4.5);
      etiquettes.push({ px: x(t), py: y(v), ordre: 3, attrs: { class: "discret" }, texte: `${e < 0 ? "+" : ""}${Commun.pct(v / B.valeur - 1)}` });
    });
    if (tr) {
      const px = x(tr), py = y(r.vente.prix);
      s.appendChild(Commun.el("line", { x1: px, x2: px, y1: py, y2: H - bas, stroke: Commun.NEGATIF, "stroke-dasharray": "4 3" }));
      s.appendChild(Commun.el("line", { x1: g, x2: px, y1: py, y2: py, stroke: Commun.NEGATIF, "stroke-dasharray": "4 3" }));
      pointilles.push({ x0: px - 1, x1: px + 1, y0: py, y1: H - bas }, { x0: g, x1: px, y0: py - 1, y1: py + 1 });
      Commun.bulle(s.appendChild(Commun.el("path", { d: `M${px},${py - 6} L${px + 6},${py} L${px},${py + 6} L${px - 6},${py} Z`, fill: Commun.NEGATIF })),
        `Prix réel : ${Commun.euros(r.vente.prix)}, soit un taux de ${Commun.pct(tr, 2)}`);
      point(px, py, 6);
      etiquettes.push({ px, py, ordre: 2, attrs: { "font-weight": 600, style: `fill:${Commun.NEGATIF}` },
                        texte: `Prix réel ${Commun.euros(r.vente.prix)} · taux ${Commun.pct(tr, 2)}` });
    }
    Commun.bulle(s.appendChild(Commun.el("circle", { cx: x(t0), cy: y(B.valeur), r: 6, fill: Commun.NUIT })),
      `Valeur B : ${Commun.euros(B.valeur)} au taux de ${Commun.pct(t0, 2)}`);
    point(x(t0), y(B.valeur), 6);
    etiquettes.push({ px: x(t0), py: y(B.valeur), ordre: 1, attrs: { "font-weight": 600 }, texte: Commun.euros(B.valeur) });

    const courbe = taux.map((t) => [x(t), y(val(t))]);
    const dansLeCadre = (bx) => bx.x0 >= g && bx.x1 <= W - 2 && bx.y0 >= 0 && bx.y1 <= H - bas - 2;
    const surCourbe = (bx) => courbe.some(([cx, cy]) => cx > bx.x0 && cx < bx.x1 && cy > bx.y0 - 2 && cy < bx.y1 + 2);
    const libre = (bx) => dansLeCadre(bx) && !surCourbe(bx) && obstacles.every((o) => !Commun.croise(o, bx));
    const libreStrict = (bx) => libre(bx) && pointilles.every((o) => !Commun.croise(o, bx));
    etiquettes.sort((a, c) => a.ordre - c.ordre).forEach((e) => {
      const t = s.appendChild(Commun.el("text", e.attrs, e.texte));
      // la courbe descend : en haut à droite et en bas à gauche du point, la place est libre
      const proches = [[10, -10, "start"], [-10, 20, "end"], [10, -26, "start"], [-10, 36, "end"], [-10, -10, "end"],
                       [10, 20, "start"], [10, -42, "start"], [-10, 52, "end"]]
        .map(([dx, dy, ancre]) => ({ x: e.px + dx, y: e.py + dy, ancre }));
      // repli : le coin haut droit, toujours vide puisque la courbe y est au plus bas (la couleur relie texte et point)
      const coin = [14, 30, 46].map((dy) => ({ x: W - d, y: h + dy, ancre: "end", loin: true }));
      obstacles.push(Commun.poser(t, proches.concat(coin),
        (bx, c) => !c.loin && libreStrict(bx), (bx, c) => !c.loin && libre(bx), libre, dansLeCadre));
    });
  })();

  // ---------------------------------------------------------------- 2. Valeur de réalisation
  (function realisation() {
    const bloc = document.getElementById("realisation");
    if (!bloc) return;
    const valeur = parseFloat(bloc.dataset.valeur), curseur = document.getElementById("delai");
    const maj = () => {
      const mois = parseInt(curseur.value, 10);
      const decote = (0.025 + 0.015) * mois / 12 + 0.03;   // mêmes paramètres que modeles/modules.py
      document.getElementById("delai-sortie").textContent = mois;
      document.getElementById("decote").textContent = Commun.pct(decote);
      document.getElementById("valeur-realisation").textContent = Commun.euros(valeur * (1 - decote));
    };
    curseur.addEventListener("input", maj);
    maj();
  })();
})();
