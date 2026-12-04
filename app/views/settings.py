"""Informations de configuration, confidentialité et aide à la prise en main."""
import streamlit as st

from src.config import Settings


def render_settings_view(settings: Settings) -> None:
    provider = settings.llm_provider.strip().lower()
    st.subheader("Votre assistant de travail")
    with st.container(border=True):
        if provider == "gemini":
            st.metric("Fournisseur", "Google Gemini")
            st.text(f"Modèle : {settings.gemini_model}")
            configured = bool(settings.gemini_api_key and settings.gemini_api_key != "your_gemini_api_key_here")
            st.info("Clé renseignée (non testée)." if configured else "Clé API manquante.")
            st.warning("Les extraits de cours et les questions nécessaires à la génération sont transmis à Google.")
        elif provider == "ollama":
            st.metric("Fournisseur", "Ollama")
            st.text(f"Modèle : {settings.ollama_model}")
            st.info("Les requêtes sont envoyées au serveur Ollama configuré. Utilisez un serveur local de confiance.")
        elif provider == "mock":
            st.metric("Fournisseur", "Démonstration")
            st.info("Aucun appel à un modèle externe. Les réponses sont des exemples de démonstration.")
        else:
            st.warning("Fournisseur inconnu. Choisissez mock, gemini ou ollama dans .env.")

    st.subheader("Confidentialité")
    with st.container(border=True):
        st.write("Les documents, quiz, scores et échéances sont enregistrés dans SQLite.")
        st.write("Cette version est conçue pour une utilisation personnelle, pas pour des comptes étudiants isolés.")
        st.caption("Ne publiez jamais votre fichier .env, vos clés API ou vos cours privés sur GitHub.")

    st.subheader("Les réglages du carnet")
    st.write("Modifiez le fichier .env à la racine du projet, puis redémarrez Streamlit.")
    st.code("LLM_PROVIDER=mock\nMAX_FILE_SIZE_MB=20", language="bash")
    left, right = st.columns(2)
    left.metric("Taille des imports", f"{settings.max_file_size_mb} Mo")
    right.metric("Contexte IA maximal", f"{settings.max_context_chars:,} car.")
    with st.expander("Comment démarrer ?"):
        st.write("1. Importez un cours ou chargez le cours d'exemple.")
        st.write("2. Générez un quiz et répondez aux questions.")
        st.write("3. Révisez les flashcards et suivez les échéances dans Planning.")
        st.write("4. Consultez les statistiques pour repérer vos difficultés.")
