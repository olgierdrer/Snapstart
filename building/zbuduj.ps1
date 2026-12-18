# Buduje package\SnapStart-Setup.exe. Wymaga: pip install pyinstaller pywebview pystray pillow oraz Inno Setup 6.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $py)) { $py = (Get-Command python).Source }
$iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Brak Inno Setup 6.' }

Push-Location $root
try {
    # PyInstaller pisze postęp na stderr, więc o błędzie decyduje kod wyjścia.
    $ErrorActionPreference = 'Continue'
    & $py -m PyInstaller app.pyw --name SnapStart --onedir --noconsole --noconfirm --clean --log-level WARN `
        --icon "$root\ui\icon.ico" --add-data "$root\ui;ui" --hidden-import pystray._win32 --exclude-module tkinter `
        --distpath build\dist --workpath build\work --specpath build
    if ($LASTEXITCODE) { throw "PyInstaller: kod $LASTEXITCODE" }
    & $iscc /Qp building\instalator.iss
    if ($LASTEXITCODE) { throw "Inno Setup: kod $LASTEXITCODE" }
    $plik = Get-Item package\SnapStart-Setup.exe
    "Gotowe: $($plik.FullName) ({0:N1} MB)" -f ($plik.Length / 1MB)
} finally { Pop-Location }
