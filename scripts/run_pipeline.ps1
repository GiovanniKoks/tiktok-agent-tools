param(
  [Parameter(ValueFromRemainingArguments=$true)]
  [string[]]$ArgsList
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = "$root\src"
python "$root\scripts\transcribe_local.py" @ArgsList
