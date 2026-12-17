[CmdletBinding()]
param([switch]$Disable)
$ErrorActionPreference = 'Stop'
$ruleName = 'FanyaIleKitu254-WiFi-Preview'
$projectRoot = Split-Path -Parent $PSScriptRoot
$statePath = Join-Path $projectRoot '.qa-tools/lan-network.json'
$resultPath = Join-Path $projectRoot '.qa-tools/lan-network-result.json'
$port = 5173

try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Administrator access is required to configure the Windows forwarding and firewall rules.'
    }
    if ($Disable) {
        if (Test-Path -LiteralPath $statePath) {
            $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
            $parsedAddress = [Net.IPAddress]::Parse($state.wifiAddress)
            if ($parsedAddress.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or $state.port -ne $port) {
                throw 'Unexpected saved LAN configuration; no forwarding rule was removed.'
            }
            & netsh interface portproxy delete v4tov4 "listenaddress=$($state.wifiAddress)" "listenport=$port" | Out-Null
        }
        Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
        [IO.File]::WriteAllText($resultPath, '{"ok":true,"enabled":false}')
        exit 0
    }

    $wifi = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'Wi-Fi' |
        Where-Object { $_.IPAddress -notlike '169.254.*' -and -not $_.SkipAsSource } | Select-Object -First 1
    if (-not $wifi) { throw 'Connect this computer to Wi-Fi first.' }
    $wifiAddress = $wifi.IPAddress
    $wslAddress = ((& wsl.exe -d Ubuntu -- hostname -I).Trim() -split '\s+')[0]
    foreach ($address in @($wifiAddress, $wslAddress)) {
        $parsed = [Net.IPAddress]::Parse($address)
        if ($parsed.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
            throw 'This helper requires IPv4 networking.'
        }
    }
    Start-Service iphlpsvc
    & netsh interface portproxy add v4tov4 "listenaddress=$wifiAddress" "listenport=$port" "connectaddress=$wslAddress" "connectport=$port" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Windows could not create the app forwarding rule.' }
    Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -Name $ruleName -DisplayName 'Fanya ile kitu254 - same Wi-Fi preview' -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -LocalAddress $wifiAddress -RemoteAddress LocalSubnet -InterfaceAlias 'Wi-Fi' -Profile Any | Out-Null
    $state = @{ wifiAddress=$wifiAddress; wslAddress=$wslAddress; port=$port; origin="http://${wifiAddress}:$port" }
    [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json -Compress))
    [IO.File]::WriteAllText($resultPath, (@{ok=$true; enabled=$true; origin=$state.origin} | ConvertTo-Json -Compress))
    Write-Output ('Same-Wi-Fi preview configured: ' + $state.origin)
} catch {
    [IO.File]::WriteAllText($resultPath, (@{ok=$false; error=$_.Exception.Message} | ConvertTo-Json -Compress))
    Write-Error $_.Exception.Message
    exit 1
}
