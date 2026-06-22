param(
    [ValidateSet("playwright", "jmeter", "all")]
    [string]$Target = "all"
)

$ErrorActionPreference = "Stop"

function Deploy-One {
    param($Name, $FrontendDir, $ContainerName)
    Write-Host "=== Building $Name frontend ===" -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm build failed" }
    Pop-Location

    Write-Host "=== Deploying to $ContainerName ===" -ForegroundColor Cyan
    docker exec $ContainerName sh -c "rm -rf /usr/share/nginx/html/assets/*"
    docker cp "$FrontendDir\dist\." "${ContainerName}:/usr/share/nginx/html/"
    docker exec $ContainerName nginx -s reload
    Write-Host "=== $Name deployed ===" -ForegroundColor Green
}

$root = Split-Path $PSScriptRoot -Parent

if ($Target -in @("playwright", "all")) {
    Deploy-One -Name "Playwright" -FrontendDir "$root\ai-playwright-platform\frontend" -ContainerName "ai_playwright_frontend"
}

if ($Target -in @("jmeter", "all")) {
    Deploy-One -Name "JMeter" -FrontendDir "$root\ai-jmeter-platform\frontend" -ContainerName "ai_jmeter_frontend"
}

Write-Host "=== Done ===" -ForegroundColor Green
