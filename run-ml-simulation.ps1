param(
  [double]$Price = 129,
  [double]$Discount = 14,
  [int]$Days = 10,
  [int]$Agents = 180,
  [string]$Product = "Nebula Core"
)

Set-Location "$PSScriptRoot\market_backend"

function Get-PythonCommand {
  if (Test-Path ".venv\Scripts\python.exe") {
    return (Resolve-Path ".venv\Scripts\python.exe").Path
  }

  $candidates = @(
    "python",
    "py -3.14",
    "C:\Users\kvprv\AppData\Local\Programs\Python\Python314\python.exe"
  )

  foreach ($candidate in $candidates) {
    try {
      if ($candidate -like "*.exe") {
        if (Test-Path $candidate) {
          return $candidate
        }
      } else {
        Invoke-Expression "$candidate --version" | Out-Null
        return $candidate
      }
    } catch {
    }
  }

  throw "Python interpreter not found."
}

$pythonCommand = Get-PythonCommand

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  Invoke-Expression "$pythonCommand -m venv .venv"
}

& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".\.venv\Scripts\python.exe" main.py --price $Price --discount $Discount --days $Days --agents $Agents --product $Product
