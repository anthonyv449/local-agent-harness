# Runs coding tasks for one model and preset, writing each trace to docs/experiments.
# Usage: .\benchmarks\run_matrix.ps1 -Model qwen3:8b -Preset patient -Label 8b-patient [-Extra --test-guidance]
param(
    [Parameter(Mandatory)] [string] $Model,
    [Parameter(Mandatory)] [string] $Preset,
    [Parameter(Mandatory)] [string] $Label,
    [string] $Website = "C:\Users\antho\Code\personal-website",
    [string[]] $Tasks = @("books-store-test", "resume-store-test"),
    [string[]] $Extra = @()
)
$root = Split-Path $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = "src;benchmarks"
$env:PYTHONIOENCODING = "utf-8"
foreach ($task in $Tasks) {
    $name = "coding-$task-$Label"
    python benchmarks/coding_task.py run --website $Website --task $task --preset $Preset --model $Model @Extra `
        --keep --trace-out "docs\experiments\$name.jsonl" > "$env:TEMP\$name.out" 2> "$env:TEMP\$name.err"
    "$name EXIT=$LASTEXITCODE"
}
