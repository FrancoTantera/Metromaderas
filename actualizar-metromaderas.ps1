# Baja la ultima version de Metromaderas desde GitHub y la copia sobre esta carpeta.
# No toca working-files (clientes, presupuestos, trabajos), ni .venv, ni los arrancadores .bat.
# Si no hay internet, o GitHub no responde, sigue con la version que ya esta.
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$repo = 'FrancoTantera/Metromaderas'
$rama = 'metromaderas'
$marca = Join-Path $dir '.version-metromaderas'
try {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $h = @{ 'Accept' = 'application/vnd.github.sha'; 'User-Agent' = 'metromaderas-actualizador' }
  $sha = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 15 -Headers $h "https://api.github.com/repos/$repo/commits/$rama").Content.Trim()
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
  robocopy $src $dir /E /NFL /NDL /NJH /NJS /NP /R:2 /W:2 /XD working-files .venv .git /XF 'Iniciar*.bat' '.version-metromaderas' | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy $LASTEXITCODE" }
  Set-Content -Path $marca -Value $sha -Encoding ASCII
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
  Write-Host 'Metromaderas actualizado.'
  exit 0
} catch {
  Write-Host "No se pudo buscar la version nueva ($($_.Exception.Message)). Sigue con la que ya esta."
  exit 0
}
