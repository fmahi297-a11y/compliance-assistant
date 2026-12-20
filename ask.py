"""Terminal user interface over rag.ask()."""
from rag import ask                             # loads the embedder and the index on import

while True:                                     # interactive loop
    try:
        question = input("\nVotre question (Entree pour quitter) : ").strip()   # read a question
    except EOFError:                            # end of input (e.g. questions piped from a file)
        break
    if not question:                            # empty line -> quit
        break
    answer, passages = ask(question)            # retrieve -> generate -> log
    print("\nReponse :\n" + answer)             # print the LLM answer
    print("\nSources consultees :")             # list the retrieved chunks
    for c, score in passages:
        print(f" - {c['article']} {c['title']} (score {score:.2f})")   # article, title, similarity
