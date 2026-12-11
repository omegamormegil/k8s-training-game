<#
One-command setup for k8s-quest on Windows: gets WSL2 and an Ubuntu distro,
then runs the Linux installer inside Ubuntu, which copies the game into
~/k8s-quest there. The game runs in Ubuntu. Safe to re-run.

    powershell -ExecutionPolicy Bypass -File .\setup.ps1              set everything up (asks before each install)
    powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Yes         same, without asking
    powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Uninstall   undo what setup did

The work inside Ubuntu is in scripts/setup_wsl.sh.
#>
param(
    [switch]$Yes,
    [switch]$Uninstall
)

$Distro = 'Ubuntu'
# scripts/setup_wsl.sh exits with this when Ubuntu needs a restart to start systemd.
$RestartNeeded = 75
# Present when setup installed the distro, so uninstall never offers to delete
# one the learner had before.
$CreatedDistroMarker = Join-Path $env:LOCALAPPDATA 'k8s-quest\created-distro'
# Without this, wsl.exe --list prints UTF-16, which PowerShell reads as text
# with a NUL between every letter.
$env:WSL_UTF8 = '1'
# How to run this script again: Windows refuses a plain .\setup.ps1 under its
# default execution policy.
$RetryCommand = 'powershell -ExecutionPolicy Bypass -File .\setup.ps1'

function Step($Message) {
    Write-Host ''
    Write-Host "==> $Message"
}

function Ask($Question) {
    if ($Yes) {
        Write-Host "$Question [y/N] y"
        return $true
    }
    $answer = Read-Host "$Question [y/N]"
    return $answer -match '^[Yy]'
}

function Stop-Setup($Message) {
    Write-Host ''
    Write-Host "Setup stopped. $Message"
    Write-Host "Then run $RetryCommand again; it skips whatever is already done."
    exit 1
}

function Test-Wsl {
    wsl.exe --status *> $null
    return $LASTEXITCODE -eq 0
}

function Test-Distro {
    $names = wsl.exe --list --quiet 2> $null
    if ($LASTEXITCODE -ne 0) { return $false }
    return @($names | ForEach-Object { ($_ -replace "`0", '').Trim() }) -contains $Distro
}

# Runs scripts/setup_wsl.sh inside Ubuntu, from this folder (seen there as
# /mnt/c/...). Its exit code is in $LASTEXITCODE. Call it as a statement, not
# in an assignment, or its output (and its questions) would be captured.
function Invoke-WslSetup {
    $forward = @()
    if ($Yes) { $forward += '--yes' }
    if ($Uninstall) { $forward += '--uninstall' }
    wsl.exe -d $Distro --cd $PSScriptRoot -- bash ./scripts/setup_wsl.sh @forward
}

if ($Uninstall) {
    if (-not ((Get-Command wsl.exe -ErrorAction SilentlyContinue) -and (Test-Distro))) {
        Write-Host "There's no $Distro in WSL, so nothing to undo."
        exit 0
    }
    Invoke-WslSetup
    # setup_wsl.sh has already said what failed and how to retry.
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if (Test-Path $CreatedDistroMarker) {
        # Asked even with -Yes: it deletes every file in the distro.
        Write-Host ''
        $answer = Read-Host "Setup installed the $Distro distro. Delete it and everything in it? This can't be undone. [y/N]"
        if ($answer -match '^[Yy]') {
            wsl.exe --unregister $Distro
            if ($LASTEXITCODE -ne 0) { Stop-Setup "Deleting $Distro failed. Try:  wsl --unregister $Distro" }
            Remove-Item $CreatedDistroMarker
        }
    }
    Write-Host ''
    Write-Host 'Done. WSL itself stays installed.'
    exit 0
}

Step 'Checking for WSL2'
if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    Stop-Setup 'WSL needs Windows 10 version 2004 or newer, or Windows 11. Update Windows first.'
}
if (Test-Wsl) {
    Write-Host '    WSL: installed'
} else {
    if (-not (Ask 'Install WSL2, the Windows Subsystem for Linux (Windows asks for administrator permission)?')) {
        Stop-Setup 'Install it yourself from an administrator PowerShell with:  wsl --install --no-distribution'
    }
    wsl.exe --install --no-distribution
    if ($LASTEXITCODE -ne 0) {
        Stop-Setup 'Installing WSL failed. Try it from an administrator PowerShell:  wsl --install --no-distribution'
    }
    # WSL can answer before the Windows features it needs are on, so restart
    # either way.
    Write-Host ''
    Write-Host '============================================================'
    Write-Host ' WSL is installed. Restart Windows to finish, then run this'
    Write-Host ' again from this folder to carry on:'
    Write-Host ''
    Write-Host "     $RetryCommand"
    Write-Host '============================================================'
    exit 0
}
wsl.exe --set-default-version 2 *> $null

Step "Checking for the $Distro distro"
if (Test-Distro) {
    Write-Host "    ${Distro}: installed"
} else {
    if (-not (Ask "Install $Distro in WSL?")) {
        Stop-Setup "Install it yourself with:  wsl --install -d $Distro"
    }
    Write-Host ''
    Write-Host "    $Distro asks you to pick a Linux user name and password. They don't need"
    Write-Host '    to match your Windows ones; setup asks for the password when it uses sudo.'
    Write-Host '    If you then see a Linux prompt, type exit to come back here.'
    Write-Host ''
    wsl.exe --install -d $Distro
    if ($LASTEXITCODE -ne 0 -or -not (Test-Distro)) {
        Stop-Setup "Installing $Distro failed. Try:  wsl --install -d $Distro"
    }
    New-Item -ItemType Directory -Force (Split-Path $CreatedDistroMarker) | Out-Null
    New-Item -ItemType File -Force $CreatedDistroMarker | Out-Null
}

Invoke-WslSetup
$status = $LASTEXITCODE
if ($status -eq $RestartNeeded) {
    Step "Restarting $Distro to start systemd"
    wsl.exe --terminate $Distro | Out-Null
    Invoke-WslSetup
    $status = $LASTEXITCODE
    if ($status -eq $RestartNeeded) {
        Stop-Setup "$Distro didn't start systemd after a restart. Restart WSL with:  wsl --shutdown"
    }
}
# setup_wsl.sh has already said what failed and how to retry.
if ($status -ne 0) { exit $status }

Write-Host ''
Write-Host '============================================================'
Write-Host " To play, open $Distro in Windows Terminal (it shows the"
Write-Host ' game''s colours and pixel art best) and run:'
Write-Host ''
Write-Host '     cd ~/k8s-quest'
Write-Host '     source .venv/bin/activate'
Write-Host '     python k8s-quest.py'
Write-Host ''
Write-Host " k0s starts by itself each time $Distro starts."
Write-Host '============================================================'
