# Baja la ultima version de Metromaderas desde GitHub y la copia sobre esta carpeta.
# No toca working-files (clientes, presupuestos, trabajos), ni proyectos, ni .venv.
# Si no hay internet, o GitHub no responde, sigue con la version que ya esta.
# Recibe la ruta del arrancador que lo llamo: si la actualizacion lo cambio, sale con 3 para que se vuelva a abrir.
param([string]$arrancador = '')
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$repo = 'FrancoTantera/Metromaderas'
$rama = 'metromaderas'
$marca = Join-Path $dir '.version-metromaderas'
$huella = { param($f) if ($f -and (Test-Path -LiteralPath $f)) { (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash } else { '' } }
try {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  # Invoke-RestMethod lee el JSON igual en Windows PowerShell 5.1 y en PowerShell 7
  $h = @{ 'Accept' = 'application/vnd.github+json'; 'User-Agent' = 'metromaderas-actualizador' }
  $sha = [string](Invoke-RestMethod -UseBasicParsing -TimeoutSec 15 -Headers $h "https://api.github.com/repos/$repo/branches/$rama").commit.sha
  if (-not $sha) { throw 'sin version' }
  $ya = ''
  if (Test-Path $marca) { $ya = (Get-Content $marca -Raw).Trim() }
  if ($ya -eq $sha) { Write-Host 'Metromaderas ya esta en la ultima version.'; exit 0 }
  Write-Host 'Hay una version nueva de Metromaderas. Bajandola...'
  $tmp = Join-Path $env:TEMP ('metromaderas-' + [guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory $tmp | Out-Null
  $zip = Join-Path $tmp 'm.zip'
  Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -Headers @{ 'User-Agent' = 'metromaderas-actualizador' } "https://github.com/$repo/archive/$sha.zip" -OutFile $zip
  Expand-Archive $zip -DestinationPath (Join-Path $tmp 'x') -Force
  $src = (Get-ChildItem (Join-Path $tmp 'x') -Directory | Select-Object -First 1).FullName
  $antes = & $huella $arrancador
  robocopy $src $dir /E /NFL /NDL /NJH /NJS /NP /R:2 /W:2 /XD working-files proyectos .venv .git /XF '.version-metromaderas' | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy $LASTEXITCODE" }
  Set-Content -Path $marca -Value $sha -Encoding ASCII
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
  Write-Host 'Metromaderas actualizado.'
  if ($arrancador -and (& $huella $arrancador) -ne $antes) { Write-Host 'El arrancador tambien cambio: se vuelve a abrir.'; exit 3 }
  exit 0
} catch {
  Write-Host "No se pudo buscar la version nueva ($($_.Exception.Message)). Sigue con la que ya esta."
  exit 0
}
