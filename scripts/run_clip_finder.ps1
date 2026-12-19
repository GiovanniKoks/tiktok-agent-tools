param(
  [Parameter(ValueFromRemainingArguments=$true)]
  [string[]]$ArgsList
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = "$root\src"

$flagMap = @{
  "-Transcript" = "--transcript"
  "-AudioSignals" = "--audio-signals"
  "-Output" = "--output"
  "-Config" = "--config"
  "-MinSeconds" = "--min-seconds"
  "-MaxSeconds" = "--max-seconds"
  "-TopK" = "--top-k"
  "-Language" = "--language"
}

$cliArgs = @()
foreach ($arg in $ArgsList) {
  if ($flagMap.ContainsKey($arg)) {
    $cliArgs += $flagMap[$arg]
  } else {
    $cliArgs += $arg
  }
}

python "$root\scripts\find_clips.py" @cliArgs
