# Prints the steps, finish and grade of each matching run's latest output in %TEMP%.
# Usage: .\benchmarks\matrix_status.ps1 -Pattern coder30b-guided [-Wait 120]
param([Parameter(Mandatory)] [string] $Pattern, [int] $Wait = 0)
if ($Wait) { Start-Sleep $Wait }
Get-Date
Get-ChildItem "$env:TEMP\coding-*$Pattern*.out" | Sort-Object Name | ForEach-Object {
    "== $($_.BaseName) ($($_.LastWriteTime.ToString('HH:mm')))"
    Get-Content $_.FullName | ForEach-Object {
        $o = $_ | ConvertFrom-Json
        if ($o.event -eq 'tool' -and $o.tool -eq 'check_tests') { "  $($o.step) check_tests $($o.check_status) caught=$($o.caught)/$($o.mutants)" }
        elseif ($o.event -eq 'tool' -and $null -ne $o.isolation_checked) { "  $($o.step) run_tests pass=$($o.numPassedTests)/$($o.numTotalTests) isolation: $($o.order_dependent) of $($o.isolation_checked) share state" }
        elseif ($o.event -eq 'tool') { "  $($o.step) $($o.tool) $($o.status) $($o.path) pass=$($o.numPassedTests)/$($o.numTotalTests)" }
        elseif ($o.event -eq 'finish') { "  FINISH $($o.outcome) $([math]::Round($o.elapsed_s)) s" }
        elseif ($o.event -eq 'grade') { "  GRADE real=$($o.passes_on_real_store) mutants=$($o.mutants_caught.Count)/6 [$($o.mutants_caught -join ',')] passed=$($o.passed)" }
    }
}
