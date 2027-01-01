# codeforge — fabrique locale de données d'entraînement pour modèles de code

Génère des scénarios de programmation avec des modèles locaux (Ollama), les **exécute dans un bac à sable**
pour les vérifier, puis produit des jeux de données versionnés (train / validation / test).

## Démarrage

```sh
scripts/up.sh                  # VM Colima sans montage de vos dossiers + serveur Ollama
scripts/build-images.sh        # images d'exécution (une seule fois)
ollama pull qwen3-coder-next && ollama pull gpt-oss:20b && ollama pull nomic-embed-text
uv sync
uv run codeforge doctor
```

Pour les commandes `ollama` et `docker` dans votre terminal : `source scripts/env.sh`.

## Utilisation

```sh
uv run codeforge generate configs/pilot.yaml          # 22 scénarios
uv run codeforge generate configs/campaign-200.yaml   # 220 scénarios, reprenable après interruption
uv run codeforge stats
uv run codeforge dataset v1                           # data/datasets/v1/ + manifest.json
uv run codeforge bench-tasks round-a --out <dossier>  # tâches pour le banc de l'extension (dossier hors de git)
uv run codeforge bench qwen3-coder-next                # score sur le jeu de test retenu
uv run codeforge train-prepare v1 <modèle MLX>        # écrit la config LoRA et affiche la commande
uv run pytest                                         # -m "not docker" sans la VM
scripts/down.sh                                       # arrête tout
```

Journal de campagne : `data/logs/<campagne>.jsonl`. Toutes les tentatives, y compris rejetées, sont dans `data/registry.db`.

## Suivre ou reprendre une campagne

```sh
tail -f data/logs/campaign-01.out        # progression
uv run codeforge stats                   # bilan par technologie et statut
```

Après un arrêt (redémarrage, coupure) : `scripts/up.sh`, puis relancez la même commande `generate` ;
les scénarios terminés ne sont pas refaits. Pour arrêter : `kill $(cat data/logs/campaign-01.pid)`.

## Quand un échantillon est « validated »

| Contrôle | Signification |
|---|---|
| safety_screen, layout | pas de contenu destructeur, chemins autorisés, pas de `noqa`, `ts-ignore`, `skip`, etc. |
| syntax, lint, types, security | outils statiques propres à la technologie |
| solution_tests | au moins 3 tests, réussis deux fois |
| baseline | les tests échouent sur le code de départ (refactoring : ils y réussissent et la solution le modifie) |
| mutation | au moins 60 % des bugs injectés sont détectés |
| agent_replay | tâches agentiques : la trajectoire est réellement rejouée, les sorties enregistrées sont réelles |
| independent_tests | un **autre** modèle écrit des tests à partir de la spécification seule, et la solution les passe |

- `rejected` : un contrôle a échoué.
- `unverified` : un contrôle n'a pas pu être effectué, ou les tests du relecteur contredisent la solution.
- `duplicate` : trop proche d'un échantillon existant.

Seuls les `validated` sont exportés, sauf avec `--include-unverified`.

## Limites à connaître

- « validated » signifie que ces contrôles ont réussi, pas que la solution est prouvée correcte. Relisez un échantillon avant d'entraîner.
- Les tâches de conception (architecture, pipelines CI/CD décrits en YAML) ne sont pas exécutables : elles restent `unverified`.
- Le criblage de sécurité est limité : `bandit` (Python), `eslint-plugin-security` (JS/TS), liste d'appels interdits (PHP),
  `shellcheck` (shell). En SQL, la protection vient du rôle non privilégié et de l'isolation.
- Symfony : composants uniquement (pas de kernel complet ni de Doctrine). Angular : templates en ligne, sans `templateUrl`.
- Les tâches « optimize » vérifient que le comportement est préservé, pas que le code est plus rapide.
- Des mutants équivalents au code d'origine peuvent faire rejeter un bon échantillon.

## Fuites entre train et test

La famille d'un scénario est `compétence | domaine` (indépendante du langage) et reste dans un seul split.
Un scénario proche d'exemples situés dans deux splits différents est mis en `quarantine`. L'affectation est permanente
dans `data/registry.db` : **ne supprimez pas ce fichier** entre deux versions, sinon le jeu de test n'est plus stable.

## Modules

`generate` : `engine.py`, `providers.py`, `prompts.py`, `blueprints.py`, `families.py` · `validation` : `validate.py`,
`familychecks.py`, `sandbox.py`, `stacks.py`, `mutate.py`, `safety.py` · `données` : `registry.py`, `dedup.py`, `quality.py`, `export.py` ·
`évaluation` : `bench.py` · `entraînement` : `train.py` (ne lit que les fichiers exportés).

Ajouter un fournisseur : une classe avec `chat()` et `embed()`. Ajouter une technologie : une entrée `Stack` et une image.

## Désinstallation

```sh
scripts/uninstall.sh          # simulation : affiche ce qui serait supprimé
scripts/uninstall.sh --yes    # supprime réellement
```

Supprime les paquets Homebrew ajoutés pour ce projet (liste dans `.install/brew-formulae.added`), `~/.codeforge`
(VM, images, modèles), les caches Colima/Lima et `.venv`. Conserve le code, `data/` et votre `~/.ollama` préexistant.
Les caches `uv`, `npm` et `composer` partagés de votre machine ne sont pas touchés.
