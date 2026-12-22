$ErrorActionPreference = "Stop"

# Run this from the project root after unzipping the source package.
# Creates a private repository and pushes the existing main branch.
gh auth status | Out-Null
gh repo create knightickkkk/invoice-intelligence --private --source . --remote origin --push
