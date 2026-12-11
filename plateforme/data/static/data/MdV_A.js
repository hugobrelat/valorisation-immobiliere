// Écran MdV_A : la fourchette et la décomposition du prix (SHAP).
(function () {
  const r = Commun.donnees();
  if (!r) return;
  const A = r.A;

  // ---------------------------------------------------------------- 1. La fourchette
  (function fourchette() {
    const reel = r.vente ? r.vente.prix : null;
    // Repères sous l'axe : le modèle A, la valeur prudente (biens en revue), le modèle B, le prix réel
    const reperes = [{ v: A.valeur, texte: "A " + Commun.euros(A.valeur), forme: "plein" }];
    if (A.vers_A_bis) reperes.push({ v: A.q25, texte: "Valeur prudente " + Commun.euros(A.q25), forme: "creux" });
    reperes.push({ v: r.B.valeur, texte: "B " + Commun.euros(r.B.valeur), forme: "creux" });
    if (reel) reperes.push({ v: reel, texte: "Prix réel " + Commun.euros(reel), forme: "losange" });

    const W = 640, g = 24, d = 24, y = 34, ya = y + 30, rang0 = ya + 28, pasRang = 16;
    const points = [A.p10, A.p90].concat(reperes.map((p) => p.v));
    const min = Math.min(...points) * 0.96, max = Math.max(...points) * 1.02;
    const x = (v) => g + (v - min) / (max - min) * (W - g - d);
    const s = Commun.svg(W, rang0 + 10);
    document.getElementById("graph-fourchette").appendChild(s);   // dans la page tout de suite : on mesure les textes

    // Ligne 1 : les bornes de la fourchette, au-dessus de la bande
    const t10 = s.appendChild(Commun.el("text", { x: x(A.p10), y: y - 16, "text-anchor": "start", class: "discret" }, "P10 " + Commun.euros(A.p10)));
    const t90 = s.appendChild(Commun.el("text", { x: x(A.p90), y: y - 16, "text-anchor": "end", class: "discret" }, "P90 " + Commun.euros(A.p90)));
    if (t10.getComputedTextLength() + t90.getComputedTextLength() + 12 > x(A.p90) - x(A.p10)) {   // bande étroite : bornes à l'extérieur
      t10.setAttribute("text-anchor", "end");
      t90.setAttribute("text-anchor", "start");
    }
    // Ligne 2 : la bande P10 - P90 et la valeur centrale
    Commun.bulle(s.appendChild(Commun.el("rect", { x: x(A.p10), y: y - 10, width: x(A.p90) - x(A.p10), height: 20, fill: Commun.BANDE, rx: 2 })),
      `Fourchette à 80 % : ${Commun.euros(A.p10)} – ${Commun.euros(A.p90)}`);
    if (A.vers_A_bis) {
      s.appendChild(Commun.el("line", { x1: x(A.q25), x2: x(A.q25), y1: y - 10, y2: y + 10, stroke: Commun.NUIT, "stroke-dasharray": "3 2" }));
    }
    Commun.bulle(s.appendChild(Commun.el("rect", { x: x(A.valeur) - 1.5, y: y - 13, width: 3, height: 26, fill: Commun.NUIT })),
      `Modèle A : ${Commun.euros(A.valeur)}`);
    if (reel) {   // le prix réel traverse la bande : dedans ou dehors se voit d'un coup d'œil
      s.appendChild(Commun.el("line", { x1: x(reel), x2: x(reel), y1: y - 13, y2: ya, stroke: Commun.NEGATIF, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
    }
    // Ligne 3 : l'axe et les repères. Les étiquettes se rangent sous l'axe, sur une ou plusieurs lignes,
    // sans se toucher et sans qu'un trait de rappel traverse un texte. Au plus quatre étiquettes : on essaie
    // toutes les combinaisons (ligne x alignement) et on garde la plus compacte.
    s.appendChild(Commun.el("line", { x1: g, x2: W - d, y1: ya, y2: ya, stroke: Commun.FILET }));
    const etiquettes = reperes.map((p) => {
      const cx = x(p.v);
      let m;
      if (p.forme === "losange") {
        m = Commun.el("path", { d: `M${cx},${ya - 6} L${cx + 6},${ya} L${cx},${ya + 6} L${cx - 6},${ya} Z`, fill: Commun.NEGATIF });
      } else {
        m = Commun.el("circle", { cx, cy: ya, r: 5, fill: p.forme === "plein" ? Commun.NUIT : "#fff", stroke: Commun.NUIT, "stroke-width": 2 });
      }
      Commun.bulle(s.appendChild(m), p.texte);
      const fort = p.forme !== "creux";
      const t = s.appendChild(Commun.el("text", { class: fort ? "" : "discret", "font-weight": fort ? 600 : 400 }, p.texte));
      return { cx, t, w: t.getComputedTextLength() };
    });
    const n = etiquettes.length;
    const options = etiquettes.map(({ cx, w }) => {
      const o = [];
      for (let rang = 0; rang < n; rang++) {
        for (const ancre of ["middle", "start", "end"]) {
          const x0 = ancre === "end" ? cx - w : ancre === "middle" ? cx - w / 2 : cx;
          const b = { x0: x0 - 5, x1: x0 + w + 5, t0: x0, t1: x0 + w };   // x0-x1 : avec la marge ; t0-t1 : le texte seul
          if (b.x0 >= 2 && b.x1 <= W - 2) o.push({ rang, ancre, b });
        }
      }
      return o;
    });
    // marge : écart minimal entre un trait de rappel et le texte qu'il longe
    const compatibles = (marge) => (i, oi, j, oj) => {
      const ci = etiquettes[i].cx, cj = etiquettes[j].cx;
      if (oi.rang === oj.rang) return oi.b.x1 <= oj.b.x0 || oj.b.x1 <= oi.b.x0;   // même ligne : côte à côte
      if (oi.rang > oj.rang) return !(ci > oj.b.t0 - marge && ci < oj.b.t1 + marge);   // le trait de i passe sous le texte de j
      return !(cj > oi.b.t0 - marge && cj < oi.b.t1 + marge);
    };
    const cout = (sel) => 1000 * Math.max(...sel.map((o) => o.rang)) + 10 * sel.reduce((a, o) => a + o.rang, 0)
                          + sel.filter((o) => o.ancre !== "middle").length;
    const chercher = (ok) => {
      let meilleur = null;
      const sel = [];
      (function etape(i) {
        if (i === n) {
          const c = cout(sel);
          if (!meilleur || c < meilleur.c) meilleur = { c, sel: sel.slice() };
          return;
        }
        for (const o of options[i]) {
          if (sel.slice(0, i).every((oj, j) => ok(i, o, j, oj))) { sel[i] = o; etape(i + 1); }
        }
      })(0);
      return meilleur && meilleur.sel;
    };
    // Deux repères presque confondus (A et prix réel à quelques euros près) : on réduit la marge, le trait
    // longe alors le bout du texte au lieu de le traverser.
    const choix = [5, 2, 0].reduce((trouve, marge) => trouve || chercher(compatibles(marge)), null)
      || etiquettes.map(({ cx }, i) => ({ rang: i, ancre: cx > W * 0.75 ? "end" : cx < W * 0.25 ? "start" : "middle" }));
    etiquettes.forEach(({ cx, t }, i) => {
      const yt = rang0 + choix[i].rang * pasRang;
      t.setAttribute("x", cx);
      t.setAttribute("y", yt);
      t.setAttribute("text-anchor", choix[i].ancre);
      s.insertBefore(Commun.el("line", { x1: cx, x2: cx, y1: ya + 7, y2: yt - 12, stroke: Commun.FILET }), t);
    });
    const rangMax = Math.max(0, ...choix.map((o) => o.rang));
    s.setAttribute("viewBox", `0 0 ${W} ${rang0 + rangMax * pasRang + 10}`);
  })();

  // ---------------------------------------------------------------- 2. Pourquoi ce prix ?
  (function cascade() {
    const e = A.explication;
    // La décomposition est faite sur une copie du modèle : son petit écart avec la valeur estimée
    // est rangé dans "Autres caractéristiques", pour que la cascade finisse sur la valeur affichée.
    const ecart = A.valeur - e.total;
    const lignes = [{ libelle: "Départ : prix moyen au m² × surface", euros: e.base, base: true }]
      .concat(e.contributions.map((c) => ({ libelle: c.libelle, euros: c.euros })))
      .concat([{ libelle: "Autres caractéristiques", euros: e.autres + ecart,
                 detail: `dont ${Commun.euros(ecart)} d'écart entre la décomposition et le modèle` },
               { libelle: "Valeur estimée", euros: A.valeur, total: true }]);

    const W = 640, gauche = 270, droite = 70, h = 26, H = lignes.length * h + 26;
    let bornes = [e.base, A.valeur], cumul = e.base;
    lignes.forEach((l) => { if (!l.base && !l.total) { cumul += l.euros; bornes.push(cumul); } });
    const min = Math.min(...bornes) * 0.97, max = Math.max(...bornes) * 1.01;   // axe tronqué : les barres de base et de total partent du bord
    const x = (v) => gauche + (v - min) / (max - min) * (W - gauche - droite);
    const s = Commun.svg(W, H);

    cumul = 0;
    lignes.forEach((l, i) => {
      const y = 8 + i * h;
      let a, b, couleur;
      if (l.base || l.total) { a = min; b = l.euros; couleur = l.total ? Commun.NUIT : Commun.BANDE; cumul = l.base ? l.euros : cumul; }
      else { a = cumul; b = cumul + l.euros; cumul = b; couleur = l.euros >= 0 ? Commun.NUIT : Commun.NEGATIF; }
      const x0 = x(Math.min(a, b)), x1 = x(Math.max(a, b));
      s.appendChild(Commun.el("text", { x: gauche - 10, y: y + 13, "text-anchor": "end", "font-weight": l.total ? 600 : 400 }, l.libelle));
      Commun.bulle(s.appendChild(Commun.el("rect", { x: x0, y: y + 2, width: Math.max(1.5, x1 - x0), height: h - 10, fill: couleur, rx: 2,
        opacity: (l.base || l.total) ? 1 : 0.85 })), `${l.libelle} : ${l.base || l.total ? Commun.euros(l.euros) : (l.euros > 0 ? "+" : "") + Commun.euros(l.euros)}${l.detail ? " (" + l.detail + ")" : ""}`);
      const txt = l.base || l.total ? Commun.euros(l.euros) : (l.euros > 0 ? "+" : "−") + Commun.euros(Math.abs(l.euros));
      s.appendChild(Commun.el("text", { x: x1 + 6, y: y + 13, class: l.base || l.total ? "" : "discret" }, txt));
    });
    document.getElementById("graph-shap").appendChild(s);
  })();
})();
