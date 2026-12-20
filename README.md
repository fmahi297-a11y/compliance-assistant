# FINMA AML Compliance Assistant

Assistant local de type RAG (*retrieval-augmented generation*) qui aide les analystes Compliance à interroger l'**Ordonnance de la FINMA sur le blanchiment d'argent (OBA-FINMA, RS 955.033.0)**.

L'assistant recherche les articles pertinents de l'ordonnance, puis un modèle de langage local rédige une réponse courte qui **cite ses sources** (`(Art. 44)`). Chaque question est enregistrée dans un journal d'audit.

**Tout tourne sur le poste** : les embeddings sont calculés avec `sentence-transformers`, la génération passe par **Ollama**, et aucune donnée ne sort de la machine.

> ⚠️ Prototype de démonstration : les réponses doivent être validées par un analyste.

---

## 1. Fonctionnement général

```
                 ┌─────────────────────── hors ligne (une fois) ───────────────────────┐
 oba_finma.pdf ─►│ build_index.py : extraction → nettoyage → découpage → embeddings     │─► chunks.json + embeddings.npy
                 └──────────────────────────────────────────────────────────────────────┘

                 ┌─────────────────────────── à chaque question ───────────────────────┐
 question ──────►│ rag.ask() : retrieve (top 5) → generate (Ollama) → log (journal.csv) │─► réponse + sources
                 └──────────────────────────────────────────────────────────────────────┘
                        ▲                                      ▲
                     ask.py (terminal)                     app.py (web, Streamlit)
```

## 2. Description des composants

| Fichier | Rôle |
|---|---|
| `oba_finma.pdf` | Texte officiel de l'OBA-FINMA (français), source unique de l'assistant. |
| `build_index.py` | Construit l'index de recherche à partir du PDF (voir ci-dessous). |
| `chunks.json` | *Généré.* Liste des passages indexés : `{article, title, text}`. |
| `embeddings.npy` | *Généré.* Un vecteur normalisé par passage, dans le même ordre que `chunks.json`. |
| `rag.py` | Cœur de l'assistant : recherche, génération, journal d'audit. |
| `ask.py` | Interface en ligne de commande au-dessus de `rag.ask()`. |
| `app.py` | Interface web (Streamlit) au-dessus de `rag.ask()`. |
| `search.py` | Outil de diagnostic : recherche seule, affiche les 3 passages les plus proches, sans LLM. |
| `test.py` | Vérification rapide : lecture du PDF et similarité entre embeddings. |
| `.streamlit/config.toml` | Désactive la télémétrie Streamlit et limite l'interface à `localhost`. |
| `journal.csv` | *Généré à l'usage, non versionné.* Journal d'audit des questions. |
| `requirements.txt` | Dépendances Python. |

### `build_index.py` : indexation (hors ligne)

1. **Extraction** du texte de toutes les pages du PDF (`pypdf`).
2. **Nettoyage** : suppression des en-têtes courants, des numéros de page (`3 / 42`), du numéro RS, des notes de bas de page et des titres de chapitre ou de section. Les mots coupés en fin de ligne (`blanchi-` / `ment`) sont recollés.
3. **Découpage par article** sur les marqueurs `Art. N`. Les numéros d'article ont 1 ou 2 chiffres : dans `Art. 3541`, les chiffres collés après le numéro sont un appel de note (article 35, note 41) et sont ignorés. Les groupes d'articles abrogés (`Art. 30 à 34`) sont écartés.
4. **Découpage en passages** de 100 mots avec un chevauchement de 20 mots, car le modèle d'embedding ne lit qu'environ 128 tokens.
5. **Embeddings** du texte `"Art. N Titre. texte"` avec le modèle `paraphrase-multilingual-MiniLM-L12-v2`. Les vecteurs sont normalisés.
6. **Écriture** de `chunks.json` et `embeddings.npy`.

### `rag.py` : cœur de l'assistant

- Au chargement, il force le mode hors ligne de Hugging Face (`HF_HUB_OFFLINE=1`), puis charge le modèle d'embedding et l'index.
- `retrieve(question)` encode la question et calcule le produit scalaire avec tous les passages. Comme les vecteurs sont normalisés, ce produit est la similarité cosinus. La fonction renvoie les 5 meilleurs passages (`TOP_K`).
- `generate(question, passages)` envoie les passages et la question au modèle Ollama `qwen3.5:4b`, avec `temperature=0` et sans mode « réflexion ». Le prompt système impose de :
  - répondre uniquement à partir des extraits ;
  - citer les articles ;
  - signaler les renvois à d'autres lois (par ex. la LBA) ;
  - répondre exactement `Je ne trouve pas la réponse dans l'OBA-FINMA.` si aucun extrait ne traite du sujet.
- `log(...)` ajoute une ligne à `journal.csv` : date, utilisateur Windows, question, réponse, articles sources, modèle. Le séparateur est `;` et l'encodage UTF-8 avec BOM, pour une ouverture directe dans Excel.
- **Langue** : `language(question)` devine la langue de la question (français ou anglais) en comptant des mots courants ; par défaut, français. La réponse est toujours rédigée d'abord en français, avec le prompt validé. Pour une question en anglais, un second appel au LLM la traduit (`TRANSLATE`), et le message de repli est remplacé par la phrase fixe `I cannot find the answer in the AMLO-FINMA.` sans appel au modèle. Une question en anglais prend donc environ deux fois plus de temps.
- `ask(question)` enchaîne `retrieve`, `generate` et `log`.

### Paramètres modifiables

| Paramètre | Fichier | Valeur | Effet |
|---|---|---|---|
| `LLM` | `rag.py` | `qwen3.5:4b` | Modèle Ollama utilisé pour répondre. |
| `TOP_K` | `rag.py` | `5` | Nombre de passages transmis au LLM. |
| `MAX_WORDS` / `OVERLAP` | `build_index.py` | `100` / `20` | Taille et chevauchement des passages. **Reconstruire l'index après modification.** |
| Modèle d'embedding | les quatre scripts | `paraphrase-multilingual-MiniLM-L12-v2` | Doit être identique à l'indexation et à la recherche. **Reconstruire l'index après modification.** |

---

## 3. Mode opératoire

### 3.1 Prérequis

- Windows, **Python 3.13**
- **Ollama** installé et démarré : <https://ollama.com>

### 3.2 Installation (une seule fois)

```powershell
git clone <url-du-depot>
cd compliance-assistant

# Environnement Python
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# Modèle de langage local
ollama pull qwen3.5:4b
```

Le modèle d'embedding est téléchargé depuis Hugging Face **une seule fois**, au premier lancement de `test.py` ou de `build_index.py` sans le mode hors ligne. Il est ensuite lu depuis le cache local :

```powershell
.\venv\Scripts\python.exe test.py
```

Le test doit afficher un score « Sanctions / embargo » nettement plus élevé que le score « Sanctions / cantine ».

### 3.3 Construire l'index

L'index (`chunks.json` + `embeddings.npy`) est fourni dans le dépôt. Il n'est à reconstruire que si le PDF, le découpage ou le modèle d'embedding changent :

```powershell
$env:HF_HUB_OFFLINE = "1"
.\venv\Scripts\python.exe build_index.py
```

### 3.4 Utiliser l'assistant

Vérifier d'abord qu'Ollama tourne : la commande `ollama list` doit afficher `qwen3.5:4b`.

**Interface web** (recommandée) :

```powershell
.\venv\Scripts\streamlit.exe run app.py
```

Ouvrir ensuite <http://localhost:8501>, saisir la question et cliquer sur **Search** (l'interface web est en anglais). La réponse s'affiche avec les passages consultés et leur score.

**Terminal** :

```powershell
.\venv\Scripts\python.exe ask.py
```

Saisir une question, puis appuyer sur Entrée. Une ligne vide quitte le programme.

**Recherche seule, sans LLM** (pour diagnostiquer la pertinence des passages trouvés) :

```powershell
$env:HF_HUB_OFFLINE = "1"
.\venv\Scripts\python.exe search.py
```

### 3.5 Questions de contrôle

Après une installation ou une modification, vérifier ces trois questions :

| Question | Résultat attendu |
|---|---|
| Quand faut-il vérifier l'identité d'un client ? | Réponse citant notamment l'Art. 35 et/ou l'Art. 44. |
| Qu'est-ce qu'une personne politiquement exposée ? | La réponse dit que l'OBA-FINMA ne définit pas les PEP et cite l'Art. 13, sans se terminer par le message de repli. Le renvoi à l'art. 2a LBA est souhaitable mais pas garanti. |
| Quel est le taux d'intérêt de la BNS ? | Exactement : `Je ne trouve pas la réponse dans l'OBA-FINMA.` |
| What is a politically exposed person? | Réponse en anglais : l'AMLO-FINMA ne définit pas les PEP, renvoi à l'art. 2a AMLA. |
| What is the SNB interest rate? | Exactement : `I cannot find the answer in the AMLO-FINMA.` |

### 3.6 Journal d'audit

Chaque question posée via `ask.py` ou `app.py` est ajoutée à `journal.csv`, qu'on peut ouvrir directement dans Excel. Ce fichier contient des noms d'utilisateurs et des questions internes. Il est exclu du dépôt par `.gitignore` et **ne doit pas être commité**.

### 3.7 Dépannage

| Symptôme | Cause probable / solution |
|---|---|
| `ConnectionError` / `ollama` injoignable | Ollama n'est pas démarré : lancer l'application Ollama ou `ollama serve`. |
| `model 'qwen3.5:4b' not found` | Exécuter `ollama pull qwen3.5:4b`. |
| Erreur Hugging Face « offline » / modèle introuvable | Le modèle d'embedding n'est pas encore en cache : lancer une fois `test.py` avec un accès Internet. |
| `FileNotFoundError: embeddings.npy` | Lancer les scripts depuis la racine du dépôt, ou reconstruire l'index. |
| Réponses incohérentes après modification du découpage ou du modèle | `chunks.json` et `embeddings.npy` ne sont plus alignés : relancer `build_index.py`. |

---

## 4. Limites connues

- L'annexe du PDF (indices de blanchiment, points `3.2.x`) n'est pas séparée : elle est rattachée aux passages de l'Art. 79.
- Les articles abrogés isolés (Art. 4, 54, 76) n'ont pas de titre et ne sont pas indexés, ce qui est voulu.
- La qualité des réponses dépend d'un petit modèle local (4B) : il s'agit d'un outil d'aide à la recherche, pas d'un avis juridique.

## 5. Confidentialité

- Aucune donnée n'est envoyée hors de la machine : Hugging Face fonctionne en mode hors ligne, le LLM est local via Ollama, la télémétrie Streamlit est désactivée et l'interface n'écoute que sur `localhost`.
- Le journal d'audit reste local et n'est pas versionné.
