# Exercise the actual summary function without starting a runtime or game.
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$path=Join-Path (Split-Path -Parent $PSScriptRoot) 'tools/xrsim-shot.ps1'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'Capture helper parse failed'}
$fn=$ast.Find({param($node)$node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Get-XrSimProjectionViewCount'},$true)
if(!$fn){throw 'Production count function missing'}
. ([scriptblock]::Create($fn.Extent.Text))
$quad=[pscustomobject]@{type='quad'}
$cylinder=[pscustomobject]@{type='cylinder'}
$projection=[pscustomobject]@{type='projection';viewCount=2}
if((Get-XrSimProjectionViewCount @()) -ne 0){throw 'Empty count'}
if((Get-XrSimProjectionViewCount @($quad,$cylinder)) -ne 0){throw 'Non-projection count'}
if((Get-XrSimProjectionViewCount @($quad,$projection)) -ne 2){throw 'Projection after quad'}
if((Get-XrSimProjectionViewCount @($projection,$projection)) -ne 4){throw 'Multiple projection count'}
$refused=$false
try{Get-XrSimProjectionViewCount @([pscustomobject]@{type='projection'})|Out-Null}catch{$refused=$true}
if(!$refused){throw 'Malformed projection accepted'}
# Run the unchanged production script against temporary command/state stubs.
# The capture finishes inside the acknowledged shot command, before the wait.
# Stub PNGs are plain fixture bytes: this tests helper protocol, not rendering.
$temp=Join-Path ([IO.Path]::GetTempPath()) ('xrsim-shot-offline-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path (Join-Path $temp 'capture') -Force | Out-Null
try{
    Copy-Item -LiteralPath $path -Destination (Join-Path $temp 'xrsim-shot.ps1')
    [IO.File]::WriteAllText((Join-Path $temp 'state.json'),'{"graphics":"D3D11","sessionRunning":true,"sessionState":"FOCUSED","paceMode":"free","frame":10,"captureSeq":7}')
    [IO.File]::WriteAllText((Join-Path $temp 'xrsim-state.ps1'),@'
param($Dir,$For='',$TimeoutSec,[switch]$Quiet)
$state=Get-Content -LiteralPath (Join-Path $Dir 'state.json') -Raw | ConvertFrom-Json
if($For -eq 'captureSeq+1'){throw 'Relative wait would request a second capture'}
if($For -match '^captureSeq=(\d+)$' -and $state.captureSeq -ne [long]$Matches[1]){throw 'Wrong absolute capture target'}
$state
'@)
    [IO.File]::WriteAllText((Join-Path $temp 'xrsim-cmd.ps1'),@'
param($Dir,[switch]$Quiet,[Parameter(ValueFromRemainingArguments=$true)][string[]]$Lines)
$tag=($Lines[-1] -split ' ')[1]
$statePath=Join-Path $Dir 'state.json';$s=Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
$s.captureSeq=8;$s | ConvertTo-Json | Set-Content -LiteralPath $statePath
$j=@{frameIndex=11;sessionState='FOCUSED';width=2;height=2;layerCount=1;layers=@(@{type='quad'});stats=@{meanLumaL=1;meanLumaR=1;nonBlackPctL=100;nonBlackPctR=100};derived=@{eyeSeparationM=.063;claimRatioH=1;aimRayDots=0;aimRayMaxDevDeg=0}}
$j | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $Dir "capture/$tag.json")
foreach($eye in @('left','right','sbs')){[IO.File]::WriteAllText((Join-Path $Dir "capture/${tag}_${eye}.png"),'protocol fixture only')}
'@)
    $shot=& (Join-Path $temp 'xrsim-shot.ps1') -Dir $temp -Out (Join-Path $temp 'result') -Quiet
    if($shot.ProjViews -ne 0 -or $shot.QuadLayers -ne 1 -or $shot.Frame -ne 11){throw 'Already-completed quad capture failed'}
}finally{
    $resolved=(Get-Item -LiteralPath $temp).FullName
    if(!$resolved.StartsWith([IO.Path]::GetFullPath([IO.Path]::GetTempPath()),[StringComparison]::OrdinalIgnoreCase) -or
       (Split-Path -Leaf $resolved) -notlike 'xrsim-shot-offline-*'){throw 'Unexpected fixture cleanup path'}
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
'Capture summary strict-mode controls passed; no runtime or game used.'
