# Usage (from D:\rag-insurance, venv active, system running):  .\tests\failure_tests.ps1
New-Item -ItemType Directory -Force evidence | Out-Null
$body = '{"question":"Does motor insurance cover theft?"}'
function Ask { try { (Invoke-RestMethod http://localhost:8000/query -Method Post -ContentType "application/json" -Body $body -TimeoutSec 120).answer } catch { "REQUEST FAILED: $($_.Exception.Message)" } }

"=== 1. Embedding replica fails ===" | Tee-Object evidence\failure_embedding.txt
docker compose up -d --wait --scale embedding=2
$victim = docker compose ps -q embedding | Select-Object -First 1
docker stop $victim | Out-Null
Start-Sleep -Seconds 5
1..5 | ForEach-Object { "request $_ : " + (Ask) } | Tee-Object -Append evidence\failure_embedding.txt
docker compose up -d --wait --scale embedding=1

"=== 2. LLM API unavailable (invalid key) ===" | Tee-Object evidence\failure_llm.txt
$saved = $env:GEMINI_API_KEY
$env:GEMINI_API_KEY = "invalid-key-for-test"
docker compose up -d --wait generation
$t = Get-Date
"response: " + (Ask) | Tee-Object -Append evidence\failure_llm.txt
"seconds until graceful error: " + [int]((Get-Date) - $t).TotalSeconds | Tee-Object -Append evidence\failure_llm.txt
docker compose logs --since 2m generation | Select-String "llm_error" | Select-Object -First 3 | Tee-Object -Append evidence\failure_llm.txt
if ($saved) { $env:GEMINI_API_KEY = $saved } else { Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue }
docker compose up -d --wait generation

"=== 3. Invalid document uploaded ===" | Tee-Object evidence\failure_invalid_doc.txt
New-Item -ItemType Directory -Force data\bad | Out-Null
Set-Content data\bad\bad.pdf "this is not a real pdf"
python ingest.py data\bad\bad.pdf 2>$null | Tee-Object -Append evidence\failure_invalid_doc.txt
"query after invalid upload: " + (Ask) | Tee-Object -Append evidence\failure_invalid_doc.txt

"=== 4. Duplicate document uploaded ===" | Tee-Object evidence\failure_duplicate.txt
python ingest.py data\ocr\motor.pdf 2>$null | Tee-Object -Append evidence\failure_duplicate.txt

"=== 5. Online availability while ingesting a new index ===" | Tee-Object evidence\ingest_while_online.txt
$job = Start-Job -ScriptBlock {
  $ok = 0; $fail = 0
  1..25 | ForEach-Object {
    try { Invoke-RestMethod http://localhost:8000/query -Method Post -ContentType "application/json" -Body '{"question":"What is the medical expense limit in the motor policy?"}' -TimeoutSec 120 | Out-Null; $ok++ } catch { $fail++ }
    Start-Sleep -Seconds 3
  }
  "queries ok=$ok failed=$fail"
}
$env:CHUNK_SIZE = "1024"; $env:COLLECTION = "insurance_1024_10_title"
python ingest.py 2>$null | Tee-Object -Append evidence\ingest_while_online.txt
Remove-Item Env:CHUNK_SIZE, Env:COLLECTION
Receive-Job $job -Wait | Tee-Object -Append evidence\ingest_while_online.txt
Remove-Job $job

"=== 6. Relevant context unavailable (abstain) ===" | Tee-Object evidence\failure_abstain.txt
$body = '{"question":"What is the price of Bitcoin today?"}'
Ask | Tee-Object -Append evidence\failure_abstain.txt
"Done. Qdrant node failure (evidence\qdrant_failure.txt) and high load (loadtest) are covered separately."
