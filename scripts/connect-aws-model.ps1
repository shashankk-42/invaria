param(
    [string]$Profile = "invaria-edi",
    [string]$Region = "ap-southeast-2"
)

$ErrorActionPreference = "Stop"
$keyPath = Join-Path $env:USERPROFILE ".ssh/invaria-edi-demo"
if (-not (Test-Path -LiteralPath $keyPath)) {
    throw "Model tunnel key is missing at $keyPath"
}

$models = Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 5
$names = @($models.models | ForEach-Object { $_.name })
if ($names -notcontains "gemma4:e4b" -or $names -notcontains "embeddinggemma:latest") {
    throw "Start Ollama and install gemma4:e4b and embeddinggemma before connecting."
}

$address = aws cloudformation describe-stacks --profile $Profile --region $Region --stack-name InvariaPilot --query 'Stacks[0].Outputs[?OutputKey==`TunnelPublicIp`].OutputValue | [0]' --output text
if ($LASTEXITCODE -ne 0 -or -not $address -or $address -eq "None") {
    throw "The Invaria tunnel instance is not deployed."
}

Write-Host "Connecting local Ollama to Invaria at $address. Keep this process running during demos."
while ($true) {
    & ssh.exe -i $keyPath -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ExitOnForwardFailure=yes -o ServerAliveInterval=20 -o ServerAliveCountMax=3 -N -T -R 127.0.0.1:11435:127.0.0.1:11434 "ec2-user@$address"
    Write-Warning "Model tunnel disconnected. Retrying in five seconds."
    Start-Sleep -Seconds 5
}
