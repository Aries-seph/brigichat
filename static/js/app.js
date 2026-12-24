/* Brigi+ Chat — JS natif, écrit pour le projet (section 3.1), aucune librairie de framework. */

/** Lit un cookie par son nom (utilisé pour le jeton CSRF, SEC-08). */
function lireCookie(nom) {
  const valeur = `; ${document.cookie}`;
  const parties = valeur.split(`; ${nom}=`);
  if (parties.length === 2) return parties.pop().split(";").shift();
  return null;
}

const JETON_CSRF = lireCookie("csrftoken");

/** Requête AJAX d'écriture avec jeton CSRF obligatoire (SEC-08). */
async function requeteEcriture(url, donnees) {
  const corps = new FormData();
  Object.entries(donnees || {}).forEach(([cle, val]) => corps.append(cle, val));
  const reponse = await fetch(url, {
    method: "POST",
    headers: { "X-CSRFToken": JETON_CSRF },
    body: corps,
  });
  if (!reponse.ok && reponse.status !== 400) throw new Error("Échec de la requête");
  return reponse.json();
}

/* ---------- Confirmation avant soumission (remplace les onsubmit inline,
   bloqués par la Content-Security-Policy : script-src 'self') ---------- */
document.addEventListener("submit", (e) => {
  const message = e.target.dataset ? e.target.dataset.confirm : null;
  if (message && !window.confirm(message)) {
    e.preventDefault();
  }
});

/* ---------- Marquer une notification comme lue au clic (remplace onclick inline) ---------- */
document.addEventListener("click", (e) => {
  const lien = e.target.closest("[data-action='marquer-lu']");
  if (!lien) return;
  e.preventDefault();
  const formulaire = document.getElementById(lien.dataset.formId);
  if (formulaire) formulaire.submit();
});

/* ---------- Messagerie : envoi AJAX (remplace le <script> inline, bloqué par la CSP) ---------- */
document.addEventListener("submit", async (e) => {
  const form = e.target.closest("[data-form='message']");
  if (!form) return;
  e.preventDefault();
  const champ = form.querySelector("#champ-message");
  const texte = champ.value.trim();
  if (!texte) return;

  const data = await requeteEcriture(form.action, { text: texte });
  if (data.erreurs) {
    alert(data.erreurs.join("\n"));
    return;
  }

  const fil = document.getElementById("fil-messages");
  const bulle = document.createElement("div");
  bulle.className = "bulle-message bulle-message--moi";
  bulle.innerHTML = `${data.texte}<div style="font-size:10px;opacity:.7;margin-top:2px;">${data.heure}</div>`;
  fil.appendChild(bulle);
  fil.scrollTop = fil.scrollHeight;
  champ.value = "";
});

document.addEventListener("DOMContentLoaded", () => {
  const fil = document.getElementById("fil-messages");
  if (fil) fil.scrollTop = fil.scrollHeight;
});

/* ---------- Thème clair / sombre (CLI-THE) ---------- */
function appliquerTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  document.cookie = `theme=${theme};path=/;max-age=31536000;SameSite=Lax`;
}
document.addEventListener("click", (e) => {
  const bouton = e.target.closest("[data-action='basculer-theme']");
  if (!bouton) return;
  const actuel = document.documentElement.getAttribute("data-theme") || "clair";
  appliquerTheme(actuel === "clair" ? "sombre" : "clair");
});

/* ---------- Like (CLI-LIK-03 : mise à jour immédiate) ---------- */
document.addEventListener("click", async (e) => {
  const bouton = e.target.closest("[data-action='like']");
  if (!bouton) return;
  const url = bouton.dataset.url;
  try {
    const data = await requeteEcriture(url);
    bouton.classList.toggle("actif", data.aime);
    bouton.querySelector("svg").setAttribute("fill", data.aime ? "currentColor" : "none");
    bouton.querySelector(".nb-likes").textContent = data.nb_likes;
    const badge = bouton.closest(".publication__actions").querySelector(".badge-coeur");
    if (badge) badge.style.display = data.coeur_actif ? "inline-flex" : "none";
  } catch (err) {
    bouton.closest("form")?.submit(); // secours formulaire classique si AJAX échoue (CLI-LIK-03)
  }
});

/* ---------- Abonnement ---------- */
document.addEventListener("click", async (e) => {
  const bouton = e.target.closest("[data-action='abonnement']");
  if (!bouton) return;
  const data = await requeteEcriture(bouton.dataset.url);
  bouton.textContent = data.abonne ? "Abonné" : "S'abonner";
  bouton.classList.toggle("btn--contour", data.abonne);
  bouton.classList.toggle("btn--primaire", !data.abonne);
  document.querySelectorAll("[data-compteur='abonnes']").forEach((el) => (el.textContent = data.nb_abonnes));
});

/* ---------- Commentaires : publication + réponses + "Voir plus" (CLI-COM) ---------- */
document.addEventListener("submit", async (e) => {
  const form = e.target.closest("[data-form='commentaire']");
  if (!form) return;
  e.preventDefault();
  const champ = form.querySelector("textarea");
  const texte = champ.value.trim();
  if (!texte) return;

  const data = await requeteEcriture(form.action, {
    text: texte,
    parent_id: form.dataset.parentId || "",
  });
  if (data.erreurs) {
    alert(data.erreurs.join("\n"));
    return;
  }
  champ.value = "";

  const html = `
    <li class="commentaire" data-id="${data.id}">
      <img class="avatar avatar--s" src="/static/img/avatar-defaut.svg" alt="">
      <div class="commentaire__corps">
        <div class="commentaire__bulle">
          <span class="commentaire__auteur">${data.auteur}</span>
          <span class="commentaire__texte">${data.texte}</span>
        </div>
        <div class="commentaire__meta">
          <span>${data.date}</span>
          <button type="button" data-action="repondre" data-id="${data.id}">Répondre</button>
        </div>
        <ul class="reponses-conteneur" style="display:none"></ul>
      </div>
    </li>`;

  if (data.parent_id) {
    const parentLi = document.querySelector(`[data-id="${data.parent_id}"]`);
    const conteneur = parentLi.querySelector(":scope > .commentaire__corps > .reponses-conteneur");
    conteneur.insertAdjacentHTML("beforeend", html);
    conteneur.style.display = "block";
  } else {
    document.querySelector("[data-liste='commentaires']").insertAdjacentHTML("beforeend", html);
  }
  form.closest("[data-zone-reponse]")?.remove();
});

document.addEventListener("click", async (e) => {
  const boutonVoirPlus = e.target.closest("[data-action='voir-plus-reponses']");
  if (boutonVoirPlus) {
    const id = boutonVoirPlus.dataset.id;
    const conteneur = document.querySelector(`[data-id="${id}"] > .commentaire__corps > .reponses-conteneur`);
    if (conteneur.dataset.charge !== "oui") {
      const data = await (await fetch(`/fil/commentaire/${id}/reponses/`)).json();
      conteneur.innerHTML = data.reponses
        .map(
          (r) => `
        <li class="commentaire" data-id="${r.id}">
          <img class="avatar avatar--s" src="/static/img/avatar-defaut.svg" alt="">
          <div class="commentaire__corps">
            <div class="commentaire__bulle">
              <span class="commentaire__auteur">${r.auteur}</span>
              <span class="commentaire__texte">${r.texte}</span>
            </div>
            <div class="commentaire__meta">
              <span>${r.date}</span>
              <button type="button" data-action="repondre" data-id="${r.id}">Répondre</button>
              ${r.nb_reponses ? `<button type="button" data-action="voir-plus-reponses" data-id="${r.id}">Voir plus (${r.nb_reponses} réponses)</button>` : ""}
            </div>
            <ul class="reponses-conteneur" style="display:none"></ul>
          </div>
        </li>`
        )
        .join("");
      conteneur.dataset.charge = "oui";
    }
    const ouvert = conteneur.style.display === "block";
    conteneur.style.display = ouvert ? "none" : "block";
    boutonVoirPlus.textContent = ouvert
      ? boutonVoirPlus.textContent.replace("Masquer", "Voir plus")
      : "Masquer";
    return;
  }

  const boutonRepondre = e.target.closest("[data-action='repondre']");
  if (boutonRepondre) {
    document.querySelectorAll("[data-zone-reponse]").forEach((z) => z.remove());
    const id = boutonRepondre.dataset.id;
    const corps = document.querySelector(`[data-id="${id}"] > .commentaire__corps`);
    const urlCommentaire = document.querySelector("[data-liste='commentaires']").dataset.urlCommentaire;
    corps.insertAdjacentHTML(
      "beforeend",
      `<div data-zone-reponse style="margin-top:8px;">
        <form data-form="commentaire" action="${urlCommentaire}" data-parent-id="${id}">
          <textarea placeholder="Votre réponse..." rows="2" required autofocus></textarea>
          <button class="btn btn--primaire btn--petit" type="submit" style="margin-top:6px;">Répondre</button>
        </form>
      </div>`
    );
    corps.querySelector("[data-zone-reponse] textarea").focus();
  }
});

/* ---------- Republication (CLI-PUB-06) ---------- */
document.addEventListener("click", async (e) => {
  const bouton = e.target.closest("[data-action='republier']");
  if (!bouton) return;
  const data = await requeteEcriture(bouton.dataset.url);
  bouton.classList.toggle("actif", data.republie);
  bouton.querySelector(".nb-republications").textContent = data.nb_republications;
});

/* ---------- Notifications en temps réel (AJAX polling, CLI-NOT-03) ---------- */
async function rafraichirCompteurNotifications() {
  const cloche = document.querySelector("[data-compteur='notifications']");
  if (!cloche) return;
  try {
    const reponse = await fetch("/notifications/compteur/");
    if (!reponse.ok) return;
    const data = await reponse.json();
    cloche.textContent = data.non_lues;
    cloche.style.display = data.non_lues > 0 ? "flex" : "none";
  } catch (e) { /* silencieux : pas bloquant pour l'utilisateur */ }
}
setInterval(rafraichirCompteurNotifications, 30000);

/* ---------- Agrandissement des images au clic (CLI-IMG-01) ---------- */
(function () {
  const superposition = document.createElement("div");
  superposition.id = "lightbox-image";
  superposition.style.cssText =
    "display:none;position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:1000;" +
    "align-items:center;justify-content:center;cursor:zoom-out;padding:20px;";
  superposition.innerHTML = '<img style="max-width:94vw;max-height:94vh;border-radius:8px;object-fit:contain;">';
  document.body.appendChild(superposition);

  document.addEventListener("click", (e) => {
    const img = e.target.closest(".publication__images img");
    if (img) {
      superposition.querySelector("img").src = img.src;
      superposition.style.display = "flex";
      return;
    }
    if (e.target === superposition) superposition.style.display = "none";
  });
})();

/* ---------- Prévisualisation de recherche (comptes suivis, puis résultats en direct) ---------- */
(function () {
  const formulaire = document.querySelector("[data-recherche-previsualisation]");
  if (!formulaire) return;
  const champ = formulaire.querySelector("input[name='q']");
  const panneau = formulaire.querySelector(".recherche-previsualisation");
  const urlSuggestions = formulaire.dataset.urlSuggestions;
  let minuteur = null;

  function ligneHtml(u) {
    const avatar = u.avatar || "/static/img/avatar-defaut.svg";
    return `<a class="recherche-previsualisation__ligne" href="/profil/${u.username}/">
      <img class="avatar avatar--s" src="${avatar}" alt="">
      <span>${u.username}</span>
    </a>`;
  }

  async function chargerSuggestions() {
    const reponse = await fetch(`${urlSuggestions}?q=${encodeURIComponent(champ.value.trim())}`);
    const data = await reponse.json();
    panneau.innerHTML = data.resultats.length
      ? data.resultats.map(ligneHtml).join("")
      : `<div class="recherche-previsualisation__vide">${champ.value.trim() ? "Aucun compte trouvé." : "Vous ne suivez encore personne."}</div>`;
    panneau.style.display = "block";
  }

  champ.addEventListener("focus", chargerSuggestions);
  champ.addEventListener("input", () => {
    clearTimeout(minuteur);
    minuteur = setTimeout(chargerSuggestions, 200);
  });
  document.addEventListener("click", (e) => {
    if (!formulaire.contains(e.target)) panneau.style.display = "none";
  });
})();

/* ---------- Aperçu images avant publication ---------- */
document.addEventListener("change", (e) => {
  if (e.target.id !== "champ-images") return;
  const conteneur = document.getElementById("apercu-images");
  if (!conteneur) return;
  conteneur.innerHTML = "";
  Array.from(e.target.files)
    .slice(0, 4)
    .forEach((fichier) => {
      const img = document.createElement("img");
      img.src = URL.createObjectURL(fichier);
      img.style.cssText = "width:70px;height:70px;object-fit:cover;border-radius:8px;";
      conteneur.appendChild(img);
    });
});
