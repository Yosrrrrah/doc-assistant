import streamlit as st
from docassistant.agent import ask
from docassistant.config import VERSIONS

st.title("Assistant documentation Python")
version = st.sidebar.selectbox("Version", VERSIONS, index=len(VERSIONS) - 1)
if question := st.chat_input("Posez votre question"):
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        with st.spinner("Recherche..."):
            r = ask(question, version)
        st.markdown(r["answer"])
        st.caption(f'Outil MCP : {r["tool"]} | version détectée : {r["version"]}')
        for i, p in enumerate(r["passages"], 1):
            st.markdown(f'[{i}] [{p["module"]} : {p["title"]} ({p["version"]})]({p["url"]})')
