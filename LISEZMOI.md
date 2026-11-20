# Site JAUKS — jauks.fr

## Ce qui se met à jour tout seul (toutes les 3 h)
Le script `scripts/update_data.py` est lancé par GitHub Actions et réécrit `data.json`.
Netlify redéploie alors le site automatiquement.

| Élément | Source | Clé nécessaire ? |
|---|---|---|
| Sorties officielles (titre, pochette, date) | API publique Deezer | non |
| Liens Spotify des sorties | liste dans `scripts/config.json`, ou API Spotify | optionnel : `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` |
| Remixes & edits (séparés des sorties) | flux RSS SoundCloud (titres contenant remix / edit / bootleg…) | non |
| Followers SoundCloud, YouTube, Deezer | profils publics / API | optionnel : `YOUTUBE_API_KEY` (plus fiable) |
| Followers Instagram, TikTok, Facebook | **à la main** dans `scripts/config.json` (`manual_followers`) | — |
| **Followers + streams toutes plateformes** | **API Songstats** (remplace les chiffres ci-dessus) | `SONGSTATS_API_KEY` |
| Pays, supports | à la main dans `scripts/config.json` (`manual_stats`) | — |
| Dates à venir | `shows.json` (les dates passées disparaissent seules) | — |

Pourquoi certains chiffres restent manuels : Instagram, TikTok et le total de streams ne sont accessibles
par aucune API publique gratuite. Shotgun bloque la lecture automatique des pages artistes et ne propose
son widget qu'aux comptes organisateurs.

## Songstats (followers et streams en temps réel)
L'API Songstats est réservée aux comptes Enterprise : demande une clé à api@songstats.com.
Ajoute-la ensuite dans GitHub → Settings → Secrets and variables → Actions → `SONGSTATS_API_KEY`.
Sans clé, le site affiche les followers suivis automatiquement + `manual_stats` pour les streams.

## Shows passés et flyers
`past_shows.json` contient les 35 soirées récupérées sur ta page Shotgun (flyers dans `images/flyers/`).
Quand une date de `shows.json` est passée, elle bascule toute seule dans les shows passés avec son flyer.
Pense à ajouter `"flyer": "images/flyers/nom.jpg"` quand tu ajoutes une date.

## Shop
La section Shop vend les plugins **DarkLoop**, **DarkPsyRoll** et **DarkPhone Monitor** via Gumroad (paiement, TVA, téléchargement) : djjauks.gumroad.com/l/darkloop, djjauks.gumroad.com/l/darkpsyroll et djjauks.gumroad.com/l/darkphone.
- Lien d'achat et prix : `SITE.darkloop` / `SITE.darkpsyroll` / `SITE.darkphone` en haut du script de `index.html`.
- Textes FR / EN : clés `dl_*` (DarkLoop), `dp_*` (DarkPsyRoll) et `dm_*` (DarkPhone Monitor) dans l'objet `T`. Captures : `images/darkloop.jpg`, `images/darkpsyroll.jpg`, `images/darkphone.jpg`.

## Liens Instagram
Labels et artistes « supports » ouvrent leur Instagram (`SITE.labels` / `SITE.supports` dans `index.html`, 3e valeur).
Sans compte confirmé (Omaks, FLKN, Restricted, KX CHR, Todiefor), la carte n'est pas cliquable : ajoute leur pseudo quand tu l'as.

## Ajouter une date
Ajoute une ligne dans `shows.json` (directement sur github.com, bouton ✏️) :
```json
{"date": "2027-01-15", "time": "23:00", "name": "Nom de la soirée", "city": "Lyon", "country": "FR", "url": "https://shotgun.live/fr/events/..."}
```

## Langue FR / EN
- Visiteur en France → français. Ailleurs → anglais (fichier `_redirects`, géolocalisation Netlify).
- Les boutons FR / EN permettent de changer ; le choix est mémorisé.
- Les textes sont dans l'objet `T` de `index.html`.

## Mise en ligne (une seule fois)
1. Crée un compte GitHub et un dépôt (ex. `jauks-site`), puis envoie-y ce dossier entier.
2. Sur app.netlify.com : **Add new site → Import an existing project → GitHub** → choisis le dépôt.
   Laisse la commande de build vide, dossier de publication `.`.
3. Netlify → Domain management → **Add a domain** → `jauks.fr`, puis modifie les DNS chez ton registrar
   comme Netlify l'indique. Le HTTPS s'active tout seul.
4. Sur GitHub → onglet **Actions** → active les workflows, puis lance « Mise à jour auto » une fois à la main.
5. (Optionnel) GitHub → Settings → Secrets and variables → Actions : ajoute `YOUTUBE_API_KEY`,
   `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`.

## Demandes de rider / presskit (formulaire)
Le rider et le presskit ne sont plus en lien direct : les visiteurs remplissent un formulaire
(nom, email, structure, documents voulus). Pour recevoir les demandes par email :
1. Netlify → ton site → **Forms** → **Enable form detection**, puis redéploie une fois.
2. Forms → **Form notifications** → **Add notification → Email notification**
   → formulaire `rider-presskit` → email : djjauks@gmail.com.
3. À chaque demande, tu reçois un mail et tu réponds avec le rider / presskit.
(Gratuit jusqu'à 100 demandes par mois.)

## Artistes qui ont supporté tes tracks
Liste dans `index.html` > `SITE.supports` (nom + fichier photo dans `images/supports/`).
Pour en ajouter un : mets sa photo carrée dans `images/supports/nom.jpg` et ajoute `["Nom","nom"]`.

## Sorties affichées
Seules les sorties depuis le 1er janvier 2025 apparaissent (`releases_since` dans `scripts/config.json`).
La plus récente est mise en avant avec un lecteur Spotify.

## Vendre un plugin
Crée le produit sur Lemon Squeezy (ou Gumroad), puis dans `index.html` > `SITE.plugins` :
`status: "available"`, `price: "29 €"`, `buyUrl: "<lien de paiement>"`.

## Tester en local
```
python3 scripts/update_data.py
python3 -m http.server 8765
```
(En local, la détection du pays ne marche pas : c'est la langue du navigateur qui est utilisée.)
