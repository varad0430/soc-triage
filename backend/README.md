# SOC Triage (backend)
    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest -q
    .venv\Scripts\python main.py load
    .venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
Open http://127.0.0.1:8000. For triage, install Ollama and run `ollama pull qwen2.5:7b`.
Other OpenAI-compatible endpoints: set MODEL_URL, MODEL_NAME and MODEL_KEY.
Load your own JSON Lines file (source, ts, host, user, ip, action, detail): `main.py load file.jsonl`.
