<#
.SYNOPSIS
    Deploys Azure OpenAI resource with GPT-4o, Whisper, and TTS models for the Customer Reality Simulator.
.DESCRIPTION
    Run once per team member. Creates the resource + model deployments and writes the .env file.
    Uses Entra ID (DefaultAzureCredential) for auth — no API keys needed.
    Requires: Azure CLI (az) logged in with an active subscription.
.EXAMPLE
    .\setup-azure.ps1
    .\setup-azure.ps1 -ResourceGroup "my-rg" -Location "swedencentral"
#>

param(
  [string]$ResourceGroup = "maplehack-rg",
  [string]$ResourceName = "maplehack-aoai",
  [string]$Location = "swedencentral",
  [string]$SkuName = "S0"
)

$ErrorActionPreference = "Stop"

Write-Host "`n=== Customer Reality Simulator - Azure Setup ===" -ForegroundColor Cyan

# --- Pre-flight checks ---
Write-Host "`n[1/7] Checking Azure CLI..." -ForegroundColor Yellow
try {
  $account = az account show --output json 2>$null | ConvertFrom-Json
  Write-Host "  Logged in as: $($account.user.name)" -ForegroundColor Green
  Write-Host "  Subscription: $($account.name) ($($account.id))" -ForegroundColor Green
}
catch {
  Write-Host "  ERROR: Not logged in. Run 'az login' first." -ForegroundColor Red
  exit 1
}

# --- Create Resource Group ---
Write-Host "`n[2/7] Creating resource group '$ResourceGroup' in '$Location'..." -ForegroundColor Yellow
$rgExists = az group exists --name $ResourceGroup 2>$null
if ($rgExists -eq "true") {
  Write-Host "  Resource group already exists, skipping." -ForegroundColor Green
}
else {
  az group create --name $ResourceGroup --location $Location --output none
  if ($LASTEXITCODE -ne 0) { Write-Host "  FAILED to create resource group." -ForegroundColor Red; exit 1 }
  Write-Host "  Created." -ForegroundColor Green
}

# --- Create Azure OpenAI Resource ---
Write-Host "`n[3/7] Creating Azure OpenAI resource '$ResourceName'..." -ForegroundColor Yellow
$existing = az cognitiveservices account show --name $ResourceName --resource-group $ResourceGroup --output json 2>$null | ConvertFrom-Json
if ($existing) {
  Write-Host "  Resource already exists, skipping." -ForegroundColor Green
}
else {
  az cognitiveservices account create `
    --name $ResourceName `
    --resource-group $ResourceGroup `
    --location $Location `
    --kind OpenAI `
    --sku $SkuName `
    --custom-domain $ResourceName `
    --output none
  if ($LASTEXITCODE -ne 0) { Write-Host "  FAILED to create resource." -ForegroundColor Red; exit 1 }
  Write-Host "  Created." -ForegroundColor Green
}

# --- Deploy Models ---
function Deploy-Model {
  param(
    [string]$DeploymentName,
    [string]$ModelName,
    [string]$ModelVersion,
    [string]$SkuName = "GlobalStandard",
    [string]$SkuCapacity = "30"
  )

  $existingDeploy = az cognitiveservices account deployment show `
    --name $ResourceName `
    --resource-group $ResourceGroup `
    --deployment-name $DeploymentName `
    --output json 2>$null | ConvertFrom-Json

  if ($existingDeploy) {
    Write-Host "  '$DeploymentName' already deployed, skipping." -ForegroundColor Green
    return
  }

  az cognitiveservices account deployment create `
    --name $ResourceName `
    --resource-group $ResourceGroup `
    --deployment-name $DeploymentName `
    --model-name $ModelName `
    --model-version $ModelVersion `
    --model-format OpenAI `
    --sku-name $SkuName `
    --sku-capacity $SkuCapacity `
    --output none

  if ($LASTEXITCODE -ne 0) {
    Write-Host "  FAILED to deploy '$DeploymentName'. Model may not be available in '$Location'." -ForegroundColor Red
    Write-Host "  Try a different region: swedencentral, eastus2, or northcentralus" -ForegroundColor Yellow
    exit 1
  }

  Write-Host "  Deployed '$DeploymentName' ($ModelName)." -ForegroundColor Green
}

Write-Host "`n[4/7] Deploying GPT-4o..." -ForegroundColor Yellow
Deploy-Model -DeploymentName "gpt-4o" -ModelName "gpt-4o" -ModelVersion "2024-11-20" -SkuName "GlobalStandard" -SkuCapacity "30"

Write-Host "`n[5/7] Deploying Whisper (speech-to-text)..." -ForegroundColor Yellow
Deploy-Model -DeploymentName "whisper-1" -ModelName "whisper" -ModelVersion "001" -SkuName "Standard" -SkuCapacity "1"

Write-Host "`n[6/7] Deploying TTS (text-to-speech)..." -ForegroundColor Yellow
Deploy-Model -DeploymentName "tts-1" -ModelName "tts" -ModelVersion "001" -SkuName "Standard" -SkuCapacity "1"

# --- Assign RBAC role so the current user can call the API with Entra ID ---
Write-Host "`n[7/7] Assigning 'Cognitive Services OpenAI User' role..." -ForegroundColor Yellow
$userObjectId = az ad signed-in-user show --query id --output tsv 2>$null
$resourceId = az cognitiveservices account show --name $ResourceName --resource-group $ResourceGroup --query id --output tsv

$roleCheck = az role assignment list `
  --assignee $userObjectId `
  --role "Cognitive Services OpenAI User" `
  --scope $resourceId `
  --output json 2>$null | ConvertFrom-Json

if ($roleCheck -and $roleCheck.Count -gt 0) {
  Write-Host "  Role already assigned, skipping." -ForegroundColor Green
}
else {
  az role assignment create `
    --assignee-object-id $userObjectId `
    --assignee-principal-type User `
    --role "Cognitive Services OpenAI User" `
    --scope $resourceId `
    --output none
  if ($LASTEXITCODE -ne 0) {
    Write-Host "  WARNING: Could not assign role. You may need to do this manually in the portal." -ForegroundColor Yellow
  }
  else {
    Write-Host "  Assigned. (May take 1-2 min to propagate.)" -ForegroundColor Green
  }
}

# --- Get Endpoint (custom subdomain required for Entra ID auth) ---
$endpoint = "https://$ResourceName.openai.azure.com/"

# --- Write .env File ---
$envPath = Join-Path $PSScriptRoot ".env"
$envContent = @"
AZURE_OPENAI_ENDPOINT=$endpoint
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-12-01-preview
# Auth via Entra ID (DefaultAzureCredential) — no API key needed
# Make sure you are logged in: az login
"@

$envContent | Set-Content -Path $envPath -Encoding UTF8
Write-Host "`n.env file written to: $envPath" -ForegroundColor Green

# --- Summary ---
Write-Host "`n=== Setup Complete ===" -ForegroundColor Cyan
Write-Host "  Resource:    $ResourceName" -ForegroundColor White
Write-Host "  Endpoint:    $endpoint" -ForegroundColor White
Write-Host "  Models:      gpt-4o, whisper-1, tts-1" -ForegroundColor White
Write-Host "  Auth:        Entra ID (az login)" -ForegroundColor White
Write-Host "  .env:        $envPath" -ForegroundColor White
Write-Host "`n  Run the app:  streamlit run app.py" -ForegroundColor Yellow
Write-Host ""
