param([string]$Destination = "$env:LOCALAPPDATA\AgenticPlatform\Backups")
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
& icacls $Destination /inheritance:r /grant:r "${account}:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not secure backup folder' }
$remote = & ssh -o BatchMode=yes -o ConnectTimeout=10 ubuntu@130.210.56.72 'bash /home/ubuntu/agentic-platform-backup.sh'
if ($LASTEXITCODE -ne 0) { throw 'Remote backup failed' }
$path = ($remote | Select-Object -Last 1) -replace '^Validated local backup: ', ''
if ($path -notmatch '^/home/ubuntu/agentic-platform-backups/platform-[0-9]{8}T[0-9]{6}Z\.dump$') { throw 'Unexpected backup path' }
$plain = Join-Path $Destination ([IO.Path]::GetFileName($path))
try {
    & scp -o BatchMode=yes "ubuntu@130.210.56.72:$path" $plain
    if ($LASTEXITCODE -ne 0) { throw 'Backup transfer failed' }
    $bytes = [IO.File]::ReadAllBytes($plain)
    $encrypted = [Security.Cryptography.ProtectedData]::Protect($bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
    [IO.File]::WriteAllBytes("$plain.dpapi", $encrypted)
    $roundtrip = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes("$plain.dpapi"), $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
    $sha = [Security.Cryptography.SHA256]::Create()
    $expected = [BitConverter]::ToString($sha.ComputeHash($bytes))
    if ([BitConverter]::ToString($sha.ComputeHash($roundtrip)) -ne $expected) { throw 'Backup encryption round trip failed' }
    @{checked_at=[DateTime]::UtcNow.ToString('o');encrypted_file="$plain.dpapi";sha256=$expected.Replace('-','').ToLower();bytes=$bytes.Length;protection='Windows DPAPI current user';remote_archive=$path} | ConvertTo-Json | Set-Content "$plain.manifest.json"
    Write-Output "Encrypted off-host backup verified: $plain.dpapi"
} finally {
    if (Test-Path -LiteralPath $plain) { Remove-Item -LiteralPath $plain }
}
