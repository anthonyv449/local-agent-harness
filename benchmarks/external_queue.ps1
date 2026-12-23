# Runs external-agent rounds one after another (one model on one GPU).
# Usage: .\benchmarks\external_queue.ps1 [-Rounds 1,2,3] [-Agents claude-code,codex] [-Tasks resume-store-test,books-store-test] [-Skip claude-code:resume-store-test:1]
param(
    [int[]] $Rounds = @(1, 2, 3),
    [string[]] $Agents = @("claude-code", "codex"),
    [string[]] $Tasks = @("resume-store-test", "books-store-test"),
    [string[]] $Skip = @(),
    [string] $Website = "C:\Users\antho\Code\personal-website",
    [int] $WaitForPid = 0
)
if ($WaitForPid) { Wait-Process -Id $WaitForPid -ErrorAction SilentlyContinue }
Set-Location (Split-Path $PSScriptRoot)
$env:PYTHONPATH = "src;benchmarks"
$env:PYTHONIOENCODING = "utf-8"
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
foreach ($round in $Rounds) {
    foreach ($agent in $Agents) {
        foreach ($task in $Tasks) {
            if ($Skip -contains "${agent}:${task}:$round") { continue }
            $short = if ($agent -eq "claude-code") { "claude" } else { "codex" }
            $name = "ext-$short-$($task.Split('-')[0])-r$round"
            python benchmarks/external_agent.py run --website $Website --task $task --agent $agent `
                --trace-out "docs\experiments\coding-$task-$agent-r$round.jsonl" > "$env:TEMP\$name.out" 2> "$env:TEMP\$name.err"
        }
    }
}
