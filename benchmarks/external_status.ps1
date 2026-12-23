# Shows external-agent runs (benchmarks/external_agent.py run) and Ollama's latest requests.
# Usage: .\benchmarks\external_status.ps1 [-Pattern ext-] [-Wait 120]
param([string] $Pattern = "ext-", [int] $Wait = 0)
if ($Wait) { Start-Sleep $Wait }
Get-Date
Get-ChildItem "$env:TEMP\$Pattern*.out" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | ForEach-Object {
    "== $($_.BaseName) ($($_.LastWriteTime.ToString('HH:mm')))"
    Get-Content $_.FullName | ForEach-Object {
        $o = $null; try { $o = $_ | ConvertFrom-Json } catch { }
        if ($o.event -eq 'agent_run') { "  RUN $($o.outcome) $([math]::Round($o.elapsed_s)) s turns=$($o.turns) denials=$($o.permission_denials) tool_runs=$($o.tool_runs)" }
        elseif ($o.event -eq 'grade') { "  GRADE real=$($o.passes_on_real_store) mutants=$($o.mutants_caught.Count)/6 only_allowed=$($o.only_allowed_files) base=$($o.base_unchanged) owner=$($o.owner_checkout_unchanged) passed=$($o.passed) changed=$($o.changed_files -join ',')" }
    }
}
$log = "$env:TEMP\ollama-serve-64k.log"
if (Test-Path $log) {
    $requests = Get-Content $log -Tail 2000 | Select-String "new prompt" | Select-Object -Last 1
    "Ollama: $(($requests.Line -split 'task.n_tokens = ')[-1]) tokens in the latest request"
}
