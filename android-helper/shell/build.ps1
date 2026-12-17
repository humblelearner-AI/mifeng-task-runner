param(
    [string]$AndroidSdk = "C:\Android\Sdk",
    [string]$Output = ""
)

# Rebuild the on-device clipboard bridge and refresh the copy bundled in the
# Python package.  Requires JDK 17+ and Android SDK build-tools 34.
$ErrorActionPreference = "Continue"
$here = $PSScriptRoot
$androidJar = Join-Path $AndroidSdk "platforms\android-34\android.jar"
$d8 = Join-Path $AndroidSdk "build-tools\34.0.0\d8.bat"
if (-not (Test-Path $androidJar)) { throw "Missing $androidJar" }
if (-not (Test-Path $d8)) { throw "Missing $d8" }

$work = Join-Path $here "build"
if (Test-Path $work) { Remove-Item -Recurse -Force $work }
New-Item -ItemType Directory -Force -Path (Join-Path $work "classes") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $work "dex") | Out-Null

& javac -source 8 -target 8 -encoding UTF-8 -classpath $androidJar `
    -d (Join-Path $work "classes") (Join-Path $here "ClipboardSetter.java")
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

& jar cf (Join-Path $work "classes.jar") -C (Join-Path $work "classes") .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }

& $d8 --lib $androidJar --output (Join-Path $work "dex") (Join-Path $work "classes.jar")
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

$dex = Join-Path $work "dex\classes.dex"
if (-not $Output) {
    $Output = Join-Path $here "..\..\src\mifeng_runner\assets\ClipboardSetter.dex"
}
Copy-Item $dex $Output -Force
Get-Item $Output | Select-Object FullName, Length, LastWriteTime | Format-List
