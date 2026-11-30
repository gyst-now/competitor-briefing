import os

if os.getenv("VERCEL"):
    os.environ["HOME"] = "/tmp"

import streamlit as st

app = st.App("briefing.py")

if __name__ == "__main__":
    app.run()
