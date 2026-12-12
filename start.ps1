# Lance l'API (Spark) et l'interface Next.js. Prérequis : pipeline exécuté (./run_pipeline.sh) et `npm install` dans web/.
$root = $PSScriptRoot
$env:PYTHONUTF8 = "1"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root'; python -m uvicorn api.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\web'; npm run build; npm run start"
Write-Host "API : http://127.0.0.1:8000/docs   |   Interface : http://localhost:3000"
