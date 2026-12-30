# SOC Triage
## Install with Docker (Windows)
Install and start Docker Desktop, then in this folder:

    powershell -ExecutionPolicy Bypass -File setup.ps1

Open http://127.0.0.1:8000. The user is `analyst`; the password is in `.env`. SQLite data is kept in a Docker volume.
## Run without Docker
    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python main.py load
    $env:SOC_PASSWORD="choose-a-password"
    .venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
## Tests and accuracy
`python -m pytest -q` uses a simulated model. `python evaluate.py` measures the real one.
## Your own data
JSON Lines with source, ts, host, user, ip, action, detail: `python main.py load file.jsonl`.
## Troubleshoot
A case marked untriaged means the model call failed: see Agent runs on the case. `/health` shows the event count.
## Uninstall
`docker compose down -v` removes the containers, data and downloaded model.
## Hosted demo (Vercel)
Import the repository, set Root Directory to `backend`, add the environment variable `DEMO=1`, deploy.
Visitors open AI key set-up and enter their own key. The demo has no login and holds only synthetic data.
Its database is temporary: cases and history can reset at any time. Use the Docker install for real work.
## Use
Open an alert from the queue, press Run agent, check the highlighted evidence, set a verdict, then close the case.
The daily report lists the cases for a chosen date.
