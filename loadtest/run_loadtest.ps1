# Usage (from D:\rag-insurance, venv active):
#   pip install locust pandas matplotlib
#   .\loadtest\run_loadtest.ps1 -Mode sim -Replicas 1,2,4 -Duration 60
#   .\loadtest\run_loadtest.ps1 -Mode real -Replicas 1 -Users 1,10 -Duration 60
param(
  [ValidateSet("sim", "real")] [string]$Mode = "sim",
  [int[]]$Replicas = @(1, 2, 4),
  [int[]]$Users = @(1, 10, 25, 50, 100),
  [int]$Duration = 60
)
$env:SIMULATE_LLM = if ($Mode -eq "sim") { "true" } else { "false" }
New-Item -ItemType Directory -Force loadtest\results | Out-Null

foreach ($r in $Replicas) {
  Write-Host "=== $Mode mode, $r replica(s) ==="
  docker compose up -d --wait --scale embedding=$r --scale retrieval=$r --scale generation=$r --scale gateway=$r
  Start-Sleep -Seconds 30
  1..6 | ForEach-Object { try { Invoke-RestMethod http://localhost:8000/query -Method Post -ContentType 'application/json' -Body '{"question":"What does motor insurance cover?","top_k":10}' -TimeoutSec 120 | Out-Null } catch {} }
  foreach ($u in $Users) {
    $name = "${Mode}_r${r}_u${u}"
    $statsFile = "$PWD\loadtest\results\$name.docker_stats.csv"
    Remove-Item $statsFile -ErrorAction SilentlyContinue
    $job = Start-Job -ArgumentList $statsFile, $Duration -ScriptBlock {
      param($f, $d)
      $end = (Get-Date).AddSeconds($d)
      while ((Get-Date) -lt $end) {
        docker stats --no-stream --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}}" | Add-Content $f
        Start-Sleep -Seconds 5
      }
    }
    python -m locust -f loadtest\locustfile.py --headless -u $u -r ([Math]::Min($u, 10)) -t "${Duration}s" `
      --host http://localhost:8000 --csv "loadtest\results\$name" --only-summary
    Wait-Job $job -Timeout 15 | Out-Null
    Stop-Job $job -ErrorAction SilentlyContinue
    Remove-Job $job -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 15
  }
}
docker compose up -d --wait --scale embedding=1 --scale retrieval=1 --scale generation=1 --scale gateway=1

