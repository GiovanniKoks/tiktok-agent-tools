param(
  [Parameter(ValueFromRemainingArguments=$true)]
  [string[]]$ArgsList
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = "$root\src"

$flagMap = @{
  "-Config" = "--config"
  "-Input" = "--input"
  "-OutputDir" = "--output-dir"
  "-WorkDir" = "--work-dir"
  "-Language" = "--language"
  "-Model" = "--model"
  "-ComputeType" = "--compute-type"
  "-MinSeconds" = "--min-seconds"
  "-MaxSeconds" = "--max-seconds"
  "-TopK" = "--top-k"
  "-NoCopy" = "--no-copy"
  "-SkipTranscription" = "--skip-transcription"
}

$cliArgs = @()
foreach ($arg in $ArgsList) {
  if ($flagMap.ContainsKey($arg)) {
    $cliArgs += $flagMap[$arg]
  } else {
    $cliArgs += $arg
  }
}

python "$root\scripts\transcribe_local.py" @cliArgs
