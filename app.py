"""Streamlit web user interface over rag.ask()."""
import streamlit as st                          # web UI framework

# browser tab title and icon (must be the first Streamlit call)
st.set_page_config(page_title="FINMA AML Compliance Assistant", page_icon="⚖️")


@st.cache_resource                              # run once per server process, not on every rerun
def load():
    import rag                                  # loads the embedding model and the index
    return rag


rag = load()                                    # cached rag module

st.title("⚖️ FINMA AML Compliance Assistant")   # page title
st.caption("Questions sur l'OBA-FINMA (RS 955.033.0) · LLM local via Ollama · "
           "reponses sourcees et journalisees")   # subtitle

# question input box with an example placeholder
question = st.text_input("Votre question", placeholder="Quand faut-il verifier l'identite d'un client ?")

if st.button("Rechercher", type="primary") and question.strip():   # button clicked with a non-empty question
    with st.spinner("Recherche des articles et redaction de la reponse..."):   # loading indicator
        answer, passages = rag.ask(question)    # retrieve -> generate -> log
    st.subheader("Reponse")                     # answer section
    st.write(answer)                            # the LLM answer
    st.subheader("Sources consultees")          # sources section
    for c, score in passages:                   # one collapsible block per retrieved chunk
        with st.expander(f"{c['article']} – {c['title']}  (score {score:.2f})"):
            st.write(c["text"])                 # full chunk text
    st.info("Prototype de demonstration : les reponses doivent etre validees par un analyste.")   # disclaimer
