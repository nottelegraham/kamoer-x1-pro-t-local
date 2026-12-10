# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Windows Mobile Hotspot control. Prints one line of JSON.
# Settings arrive in environment variables so nothing is quoted into a command line.
param([ValidateSet('status', 'start', 'stop', 'restore')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Networking.Connectivity.NetworkInformation, Windows.Networking.Connectivity, ContentType = WindowsRuntime]
    $null = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager, Windows.Networking.NetworkOperators, ContentType = WindowsRuntime]

    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
    $asTaskOp = $asTask | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
    $asTaskAction = $asTask | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1

    $profile = [Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile()
    if (-not $profile) { '{"ok":false,"error":"no_internet"}'; exit 0 }
    $capability = [string][Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::GetTetheringCapabilityFromConnectionProfile($profile)
    if ($capability -ne 'Enabled') { (@{ ok = $false; error = 'not_capable'; detail = $capability } | ConvertTo-Json -Compress); exit 0 }
    $manager = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($profile)

    function Wait-Op($op) {
        $task = $asTaskOp.MakeGenericMethod([Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]).Invoke($null, @($op))
        if (-not $task.Wait(30000)) { throw 'Windows did not answer in time' }
        $task.Result
    }
    function Wait-Action($action) {
        $task = $asTaskAction.Invoke($null, @($action))
        if (-not $task.Wait(30000)) { throw 'Windows did not answer in time' }
    }
    function Set-AccessPoint($ssid, $key, $band) {
        $config = $manager.GetCurrentAccessPointConfiguration()
        $config.Ssid = $ssid
        $config.Passphrase = $key
        if ($band) { try { $config.Band = $band } catch {} }
        Wait-Action ($manager.ConfigureAccessPointAsync($config))
    }
    function Stop-Hotspot {
        if ([string]$manager.TetheringOperationalState -ne 'Off') { $null = Wait-Op ($manager.StopTetheringAsync()); Start-Sleep -Seconds 2 }
    }

    if ($Action -eq 'start') {
        Stop-Hotspot
        # 2.4 GHz only: the pump cannot see 5 GHz.
        Set-AccessPoint $env:X1_SSID $env:X1_KEY 'TwoPointFourGigahertz'
        $result = Wait-Op ($manager.StartTetheringAsync())
        if ([string]$result.Status -ne 'Success') {
            (@{ ok = $false; error = 'start_failed'; detail = "$($result.Status) $($result.AdditionalErrorMessage)" } | ConvertTo-Json -Compress); exit 0
        }
    }
    elseif ($Action -eq 'stop') { Stop-Hotspot }
    elseif ($Action -eq 'restore') {
        Stop-Hotspot
        Set-AccessPoint $env:X1_SSID $env:X1_KEY $env:X1_BAND
        if ($env:X1_WAS_ON -eq '1') { $null = Wait-Op ($manager.StartTetheringAsync()) }
    }

    $config = $manager.GetCurrentAccessPointConfiguration()
    $band = ''
    try { $band = [string]$config.Band } catch {}
    $clients = @()
    foreach ($client in $manager.GetTetheringClients()) {
        $ip = @($client.HostNames | ForEach-Object { $_.CanonicalName } | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' })[0]
        $clients += @{ mac = $client.MacAddress; ip = [string]$ip }
    }
    $out = @{
        ok = $true
        on = ([string]$manager.TetheringOperationalState -eq 'On')
        ssid = $config.Ssid
        band = $band
        clients = $clients
    }
    # The hotspot password is only needed to put the old settings back afterwards.
    if ($env:X1_NEED_KEY -eq '1') { $out.key = $config.Passphrase }
    $out | ConvertTo-Json -Compress -Depth 4
}
catch {
    @{ ok = $false; error = 'exception'; detail = $_.Exception.Message } | ConvertTo-Json -Compress
}
