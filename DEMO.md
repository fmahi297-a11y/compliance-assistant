# Fiche de démo (2 minutes)

Public : analystes Compliance et équipe IT. Slides : deck « Démo – FINMA AML Compliance Assistant » (le texte à dire est dans les notes de chaque slide).

## Avant la démo (15 min avant)

1. Démarrer Ollama et vérifier que `ollama list` affiche `qwen3.5:4b`.
2. Lancer l'interface : `.\venv\Scripts\streamlit.exe run app.py`, puis ouvrir <http://localhost:8501> dans un onglet.
3. **Chauffer le modèle** : poser une première question dans l'interface. Le premier appel charge le modèle en mémoire et peut prendre plus d'une minute. Le modèle reste ensuite chargé 30 minutes.
4. Ouvrir `journal.csv` dans Excel (le fermer avant la démo : Excel peut verrouiller le fichier).
5. Préparer les deux questions dans un bloc-notes pour les coller sans faute de frappe.
6. Couper les notifications et passer l'écran en mode présentation.

## Déroulé

| Temps | Slide / écran | Action |
|---|---|---|
| 0:00 – 0:10 | Slide 1 | Le problème : chercher dans le PDF de l'ordonnance prend du temps. |
| 0:10 – 0:35 | Slide 2 | L'architecture : RAG local, aucun appel réseau, journal d'audit. |
| 0:35 – 0:40 | Slide 3 → navigateur | Coller la question 1 et lancer **tout de suite**. |
| 0:40 – 1:20 | Navigateur | Pendant le calcul (~40 s), commenter ; puis montrer les articles cités et déplier une source. |
| 1:20 – 1:45 | Navigateur | Question 2 (~25 s) : l'assistant refuse au lieu d'inventer. |
| 1:45 – 1:50 | Excel | Rouvrir `journal.csv` : les deux questions sont tracées. |
| 1:50 – 2:00 | Slide 4 | Garde-fous, limites, prochaines étapes. |

**Question 1 :** `Quand faut-il vérifier l'identité d'un client ?`
Attendu : réponse citant l'Art. 35 (ouverture de la relation d'affaires), et en général les Art. 44, 69 et 55.

**Question 2 :** `Quel est le taux d'intérêt de la BNS ?`
Attendu, mot pour mot : `Je ne trouve pas la réponse dans l'OBA-FINMA.`

**Question de réserve** (si on vous la pose) : `Qu'est-ce qu'une personne politiquement exposée ?`
Attendu : l'OBA-FINMA ne définit pas les PEP ; la réponse cite l'Art. 13. La mention du renvoi à l'art. 2a LBA n'est pas garantie.

## Plan B

| Problème | Réaction |
|---|---|
| La réponse tarde (> 60 s) | Continuer à parler de l'architecture ; c'est le prix du « tout en local » sur un portable. |
| Ollama ne répond pas | Montrer la recherche seule : `$env:HF_HUB_OFFLINE="1"; .\venv\Scripts\python.exe search.py` affiche les 3 articles les plus proches, sans LLM. |
| L'interface ne s'ouvre pas | Utiliser le terminal : `.\venv\Scripts\python.exe ask.py`. |
| Réponse inattendue | Le dire franchement : c'est précisément pourquoi chaque réponse cite ses sources et doit être validée par un analyste. |

## Questions probables

- **« Les données partent-elles chez un fournisseur ? »** Non : le modèle tourne sur le poste via Ollama, les embeddings aussi, la télémétrie Streamlit est coupée et l'interface n'écoute que sur localhost.
- **« Peut-on ajouter la LBA ou des directives internes ? »** Oui, en ajoutant les documents à l'indexation (`build_index.py`) ; il faudra adapter le découpage par article.
- **« Quelle fiabilité ? »** Le modèle ne répond qu'à partir des extraits et doit citer ses articles ; il reste un petit modèle (4B) : outil d'aide à la recherche, pas d'avis juridique.
- **« Pourquoi c'est lent ? »** Le modèle tourne sur le processeur ou la carte graphique du portable. Un serveur avec un GPU dédié serait nettement plus rapide (à mesurer).
