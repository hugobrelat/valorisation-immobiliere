// Outils communs aux écrans : formats français, petits graphiques SVG.
const Commun = {
  NUIT: "#10253B", GRIS: "#6b7280", FILET: "#d9dde3", BANDE: "#dfe5ee", NEGATIF: "#9b3b3b",

  // Espace insécable classique : l'espace fine ne s'affiche pas dans les textes SVG
  euros(x) { return Math.round(x).toLocaleString("fr-FR").replace(/[\s\u202f]/g, "\u00a0") + "\u00a0€"; },
  keuros(x) { return Math.round(x / 1000).toLocaleString("fr-FR") + "\u00a0k€"; },
  pct(x, d = 1) { return (x * 100).toFixed(d).replace(".", ",") + "\u00a0%"; },

  // Crée un élément SVG avec ses attributs ; un texte éventuel devient son contenu
  el(nom, attrs = {}, texte) {
    const e = document.createElementNS("http://www.w3.org/2000/svg", nom);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (texte !== undefined) e.textContent = texte;
    return e;
  },
  svg(largeur, hauteur) {
    return Commun.el("svg", { viewBox: `0 0 ${largeur} ${hauteur}`, role: "img" });
  },
  // Infobulle native : survoler un élément affiche son détail
  bulle(element, texte) { element.appendChild(Commun.el("title", {}, texte)); return element; },

  // Placement des étiquettes sans chevauchement. Le SVG doit déjà être dans la page pour mesurer les textes.
  // candidats : [{x, y, ancre}] par ordre de préférence ; tests : fonctions boîte -> booléen, du plus
  // exigeant au plus souple. Renvoie la boîte du premier candidat qui passe un test (sinon le premier).
  poser(texte, candidats, ...tests) {
    const largeur = texte.getComputedTextLength();
    const boite = (c) => {
      const x0 = c.ancre === "end" ? c.x - largeur : c.ancre === "middle" ? c.x - largeur / 2 : c.x;
      return { x0: x0 - 3, x1: x0 + largeur + 3, y0: c.y - 12, y1: c.y + 4 };
    };
    let choix = null;
    for (const libre of tests) {
      choix = candidats.find((c) => libre(boite(c), c));
      if (choix) break;
    }
    choix = choix || candidats[0];
    texte.setAttribute("x", choix.x);
    texte.setAttribute("y", choix.y);
    texte.setAttribute("text-anchor", choix.ancre);
    return boite(choix);
  },
  croise(a, b) { return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1; },

  donnees() {
    const n = document.getElementById("donnees-resultat");
    return n ? JSON.parse(n.textContent) : null;
  },
};
