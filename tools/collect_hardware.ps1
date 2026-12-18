# Prints this machine's facts for docs/HARDWARE_INVENTORY.md (T-001). Windows PowerShell 5.1 or later.
$c = Get-CimInstance Win32_Processor | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$o = Get-CimInstance Win32_OperatingSystem
"Machine: $($cs.Manufacturer) $($cs.Model)"
"CPU: $($c.Name), $($c.NumberOfCores) cores, $($c.NumberOfLogicalProcessors) threads"
"RAM (reported by OS): $([math]::Round($cs.TotalPhysicalMemory/1GB,1)) GB"
Get-CimInstance Win32_VideoController | ForEach-Object { "GPU: $($_.Name), driver $($_.DriverVersion)" }
try { nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader } catch { "nvidia-smi: not available" }
"OS: $($o.Caption), build $($o.BuildNumber)"
Get-PhysicalDisk | ForEach-Object { "Disk: $($_.FriendlyName), $($_.MediaType), $([math]::Round($_.Size/1GB)) GB" }
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null } | ForEach-Object { "Drive $($_.Name): $([math]::Round($_.Free/1GB,1)) GB free" }
foreach ($t in @('docker version', 'wsl --status', 'ollama --version', 'ollama list', 'python --version', 'node --version')) {
    "--- $t"
    try { Invoke-Expression $t } catch { "not available" }
}
