# push_to_github.ps1
Write-Host "🚀 Pushing AI Loss Management System to GitHub..." -ForegroundColor Cyan

# Create .gitignore
@"
# Python
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
.env
.venv
venv/
ENV/
env/

# Flask
instance/
.webassets-cache
lost_found.db
app/static/uploads/*

# IDE / OS
.vscode/
.idea/
*.swp
*.swo
.DS_Store
Thumbs.db

# Logs
*.log
"@ | Out-File -FilePath .gitignore -Encoding utf8 -Force

# Init git if not already
if (-not (Test-Path ".git")) {
    git init
}

# Add and commit
git add .
git commit -m "Initial commit: AI Loss Management System"

# Get GitHub credentials
$username = Read-Host "Enter your GitHub username"
$repoName = Read-Host "Enter the repository name (e.g., ai-loss-management)"

# Set remote and push
git remote add origin "https://github.com/$username/$repoName.git"
git branch -M main
git push -u origin main

Write-Host "✅ Done! Your code is now on GitHub: https://github.com/$username/$repoName" -ForegroundColor Green
