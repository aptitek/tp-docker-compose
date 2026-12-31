# Lab 1 — Stack Micro-Services Docker, Compose & Reverse Proxy Zero-Trust

> **Dépôt compagnon du cursus Aptispace (Jours 1 à 4 : Conteneurisation, Dockerfile, Compose V2, Caddy & Ségrégation Réseau).**
> Gouverné de bout en bout par **`mise`** (outillage reproductible) et **`garde-fou`** (audit statique, sécurité Dockerfile/Compose et hygiène Git).

## Membres du groupe (obligatoire)

- **NOM Prénom 1** (`@pseudo-github-1`)
- **NOM Prénom 2** (`@pseudo-github-2`)

## Démarrage rapide (zéro friction)

Prérequis sur votre machine hôte : `git`, `docker` (Compose V2) et `mise`.

```bash
# 1. Installer les versions épinglées de task, jq, hadolint, lefthook et garde-fou
mise install

# 2. Exécuter les portes qualité statiques et sécurité (0 violation attendue)
mise run check

# 3. Générer le secret local (ignoré par Git) et démarrer la stack durcie
mise run up

# 4. Vérifier santé, routage Caddy, isolation PostgreSQL et persistance down -> up
mise run verify
```

## Architecture Zero-Trust à 3 réseaux

- **`edge_public`** : relie uniquement `caddy` (`127.0.0.1:8080:80`) et `api`.
- **`data_internal` (`internal: true`)** : isole `api` et `postgres` sans route vers Internet ni vers `caddy`.
- **`admin_private`** : dédié à `adminer`, désactivé par défaut derrière `profiles: ["debug"]` (`docker compose --profile debug up -d`).

## Commandes `mise run` / `task`

| Commande | Action |
| :--- | :--- |
| `mise run check` | Audit complet `garde check --no-cache` |
| `mise run up` | Génère `secrets/db_password.txt`, construit et démarre la pile |
| `mise run verify` | Teste `/healthz`, `/readyz`, l'isolation SQL `:5432` et la persistance |
| `mise run logs` | Suit les journaux de tous les conteneurs actifs |
| `mise run down` | Arrête conteneurs et réseaux (**conserve** les volumes nommés) |
| `mise run reset` | Purge complète incluant les volumes de données (destructif) |

## Transparence IA & Post-Mortem

Documentez ici les outils IA éventuellement utilisés en tuteur, les difficultés rencontrées (cache BuildKit, permissions non-root, résolution DNS, `healthcheck`) et les solutions techniques validées.
