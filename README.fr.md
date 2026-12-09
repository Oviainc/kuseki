# Kuseki — Sièges Dormants

![Kuseki](docs/banner.svg)

Un sentinelle du gaspillage de sièges SaaS pour les
employeurs de taille moyenne (IDÉE n° 31 du programme d'idées de
revenus OVIA). Les entreprises paient par siège, chaque mois, pour
des logiciels dont les sièges ont été attribués une fois et jamais
revus ensuite. Kuseki lit la liste de sièges d'une
entreprise, signale le gaspillage siège par siège par rapport à
l'usage réel, et produit les deux artefacts dont une entreprise a
besoin lors d'une revue logicielle trimestrielle : un **registre
d'économies daté** et un **brouillon de pack de récupération** prêt
pour une approbation en un toucher.

Bibliothèque standard Python uniquement. Local seulement — CSV en
entrée, fichiers en sortie, rien n'est envoyé nulle part.

## Ce qui est signalé

| Signalement | Règle |
|---|---|
| Inactif 30 / 60 / 90 | Aucune connexion depuis 30+, 60+, 90+ jours (un signalement par siège, bande la plus élevée) |
| Mauvais niveau | Siège de niveau payant dont les fonctions utilisées sont entièrement couvertes par le niveau gratuit du produit |
| Départ | Titulaire du siège marqué `left`, le siège reste sur la facture |
| Doublon | Même titulaire, deux produits différents ou plus dans la même catégorie |

L'ensemble des fonctions du niveau gratuit est dérivé de l'entrée
elle-même — le `tier_features` des lignes de niveau gratuit de
l'entreprise pour ce produit. Si un produit n'a aucune ligne de
niveau gratuit dans l'entrée, le mauvais niveau n'est jamais
deviné pour lui. La détection des doublons exige la colonne
optionnelle `category` ; sans elle, les doublons ne sont jamais
devinés non plus.

Règle des montants : le montant récupérable d'un signalement est
le coût mensuel propre du siège, tiré de l'entrée. Un siège portant
plusieurs signalements est compté **une seule fois** dans le total
de l'entreprise — les signalements se chevauchent, les montants ne
se comptent pas en double.

## Format d'entrée

CSV avec une ligne d'en-tête. Colonnes requises :

```
firm, vendor, product, tier, seat_holder, last_sign_in_days_ago,
features_used, tier_features, monthly_cost_per_seat,
contract_renewal_date, status
```

Optionnel : `category` (le travail que fait l'outil — `chat`,
`design`, `crm`, …) active la détection des doublons.

- `features_used` / `tier_features` : listes séparées par des
  points-virgules dans la cellule, p. ex. `messaging; huddles`.
- `last_sign_in_days_ago` : nombre entier de jours depuis la
  dernière connexion du siège. Vide = inconnu, et le siège ne
  reçoit aucun signalement d'inactivité.
- `monthly_cost_per_seat` : le coût par siège propre à
  l'entreprise. Vide = le siège est quand même signalé, mais
  exclu de tout total en argent.
- `contract_renewal_date` : `AAAA-MM-JJ`. Vide = aucune entrée
  de renouvellement.
- `status` : `active` ou `left` ; tout autre valeur est traitée
  comme inconnue.

**Règle de non-invention :** un champ que le CSV laisse vide
reste inconnu dans chaque sortie. Rien n'est estimé, supposé ou
rempli.

Voir `samples/seats-sample.csv` — deux entreprises fictives, 42
sièges, chaque type de signalement représenté, quelques champs
délibérément vides.

## Exécution

```bash
python -m seat_sentinel samples/seats-sample.csv --out out
python -m seat_sentinel seats.csv --out out --today 2026-11-24
```

`--today` fixe la date de référence pour le compte à rebours des
renouvellements (par défaut : la date réelle du jour).

Par entreprise, trois fichiers arrivent dans le répertoire de
sortie :

- `register-<firm>-<date>.md` — le registre d'économies daté :
  sièges surveillés, signalements par type, montants
  récupérables, compte à rebours des renouvellements avec le
  total récupérable rattaché à chaque contrat.
- `register-<firm>-<date>.json` — le même registre, structuré.
- `reclaim-pack-<firm>-<date>.md` — une ligne d'approbation par
  siège signalé (RECLAIM / DOWNGRADE TO FREE TIER / REMOVE
  DUPLICATE) dans un format neutre à l'égard des fournisseurs,
  EN avec une section FR. Brouillon interne ; les montants sont
  les coûts d'entrée propres à l'entreprise.

## Tests

```bash
python -m pytest tests/ -q
```

Couvre chaque type de signalement, les seuils de bandes, le
calcul des montants dédupliqués, le compte à rebours des
renouvellements et la règle de non-invention.

## Limites honnêtes

- **Prototype.** Entrée CSV seulement — pas encore d'API
  d'administration des fournisseurs en direct. La spécification
  de construction en production (IDEAS.md n° 31) prévoit d'abord
  des connecteurs Go contre deux sources d'administration de
  fournisseurs ; ce prototype prouve la logique de signalement,
  le registre et le pack sur des données exportées.
- Les données de connexion et de fonctions ne valent que ce que
  vaut l'export qui a produit le CSV ; la sentinelle lit, elle
  ne vérifie pas.
- Un signalement d'inactivité de 30 jours est une invitation à
  revoir, pas la preuve qu'un siège est inutilisé pour toujours
  (personnel saisonnier, congé parental) — c'est pourquoi le
  pack sépare REVIEW THEN RECLAIM de RECLAIM, et pourquoi chaque
  action attend une coche humaine.
- Les décisions d'achat, de fournisseur et de personnel restent
  à l'entreprise, jamais à la machine.
