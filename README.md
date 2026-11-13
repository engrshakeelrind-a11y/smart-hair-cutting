# Smart Hair Cutting — Streamlit

A Streamlit conversion of the original Gradio + Firebase Firestore appointment app.

## Run locally
1. Install dependencies: `pip install -r requirements.txt`
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
3. Fill in the Firebase Admin SDK service-account fields and choose a new admin PIN.
4. Run: `streamlit run streamlit_app.py`

## Deploy
Push `streamlit_app.py`, `requirements.txt`, `README.md`, and `.gitignore` to GitHub. Do NOT upload `.streamlit/secrets.toml` or any service-account JSON. Add the secrets in Streamlit Community Cloud app settings.

The app connects to the existing Firebase project `smart-hair-cutting` and uses the existing `appointments` and `shop_days` collections. It does not create a replacement database.
