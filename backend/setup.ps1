$ErrorActionPreference = "Stop"
if (-not (Test-Path .env)) { "SOC_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content .env -Encoding ascii }
docker compose up -d --build
if ($LASTEXITCODE) { throw "Docker failed. Is Docker Desktop running?" }
docker compose exec ollama ollama pull qwen2.5:7b
docker compose exec app python main.py load
Write-Host "Open http://127.0.0.1:8000  user: analyst  password: in the .env file"
