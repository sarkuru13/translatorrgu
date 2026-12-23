"""Run with streamlit run app.py."""

import streamlit as st

from src.view import main

st.set_page_config(page_title="English translator", page_icon="📖", layout="centered")
main()
