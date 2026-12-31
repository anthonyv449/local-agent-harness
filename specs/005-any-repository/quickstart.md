# Quickstart — Coding tasks on any repository

## 1. .NET check

The [Windows cache-only check](research.md#8-net-on-windows) passed after a full build populated the cache. To finish T009, confirm with the PC disconnected. Run in PowerShell with .NET 8 or later, using a fresh scratch folder outside any repository.

```powershell
$repo = '<personal-website-api checkout>'
$work = Join-Path $env:TEMP 'lah-dotnet-check'
git clone $repo "$work\base"
dotnet build "$work\base\personal-website-api.Tests"
git clone $repo "$work\copy"
```

Turn off Wi-Fi or unplug the network, then:

```powershell
cd "$work\copy"
dotnet test personal-website-api.Tests --no-restore --logger "trx;LogFileName=$work\a.trx"
dotnet test personal-website-api.Tests --logger "trx;LogFileName=$work\b.trx"
Test-Path "$work\a.trx", "$work\b.trx"
```

| Result | What it means |
|---|---|
| The first command passes | Confirm that the fresh copy truly did not contain `obj/` |
| Only the second passes (expected) | Drop `--no-restore`. Packages come from the local cache. |
| Both fail offline | Reconnect and run the second again. If it passes, runs need the network, which decision 1 already allows for this task. |
| No `.trx` where expected | `{report}` needs a folder option as well |

Keep one `.trx` file as a sample for the report tests, after checking that it holds nothing private. Then delete the scratch folder.

## 2. After phase 3: a Jest repository

```powershell
$env:PYTHONPATH = 'src'
python -m agent_harness.coding prepare --repo <checkout> --task tasks\books-store-test.toml
python -m agent_harness.coding run --repo <checkout> --task tasks\books-store-test.toml --preset isolated --patch-out books.patch
```

Expect one outcome, a diff, and an unchanged checkout. `git apply --check books.patch` should pass at the pinned commit.

## 3. After phase 4: the API repository

Run the same two commands with `tasks\api-search-books-test.toml`. The report should show `network: unguarded`. Without an acceptance check, the best outcome is `unverified`.
