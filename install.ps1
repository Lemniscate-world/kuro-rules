param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir,
    [switch]$UseSymlinks,
    [switch]$ForceRules,
    [switch]$ForceScaffold
)

$ErrorActionPreference = "Stop"
$RULES_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$PROJECT_NAME = Split-Path $TargetDir -Leaf

if (-not (Test-Path $TargetDir)) {
    throw "Directory '$TargetDir' does not exist."
}

$RULE_FILES = @(
    @{ Source = "AGENTS.md"; Target = "AGENTS.md" },
    @{ Source = "AI_GUIDELINES.md"; Target = "AI_GUIDELINES.md" },
    @{ Source = ".cursorrules"; Target = ".cursorrules" },
    @{ Source = ".windsurfrules"; Target = ".windsurfrules" },
    @{ Source = "CLAUDE.md"; Target = "CLAUDE.md" },
    @{ Source = "GEMINI.md"; Target = "GEMINI.md" },
    @{ Source = "copilot-instructions.md"; Target = ".github/copilot-instructions.md" }
)

# Generated scoped-rule directories (vendored, never .agents/local/)
$RULE_DIRS = @(
    @{ Source = ".cursor/rules"; Target = ".cursor/rules" },
    @{ Source = ".agents/rules"; Target = ".agents/rules" },
    @{ Source = ".cursor-plugin"; Target = ".cursor-plugin" }
)

$SCAFFOLD_FILES = @(
    @{ Source = "PROJECT_SCAFFOLD/decision-memo.md"; Target = "decision-memo.md"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/prompts/perplexity.md"; Target = "prompts/perplexity.md"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/prompts/grok.md"; Target = "prompts/grok.md"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/research/README.md"; Target = "research/README.md"; Template = $false },
    @{ Source = "PROJECT_SCAFFOLD/research/evidence-matrix.csv"; Target = "research/evidence-matrix.csv"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/research/scorecard.md"; Target = "research/scorecard.md"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/research/open-questions.md"; Target = "research/open-questions.md"; Template = $true },
    @{ Source = "PROJECT_SCAFFOLD/research/.gitignore"; Target = "research/.gitignore"; Template = $false }
)

$PRIVATE_IGNORE_BEGIN = "# --- kuro-rules private research ---"
$PRIVATE_IGNORE_END = "# --- end kuro-rules private research ---"
$PRIVATE_IGNORE_LINES = @(
    "credibility_results.md",
    "credibility_plan.md",
    "mom_test_results.md",
    "mom_test_script.md",
    "decision.md",
    "ideas.md",
    "architecture_notes.md",
    "concept/",
    "research/private/",
    "research/raw/",
    "research/interviews/",
    "research/contact-lists/",
    "notes-private.md",
    "contacts.csv",
    "leads.csv",
    "prospects.csv"
)

function Get-ProjectDefaults {
    param([string]$Name)

    $defaults = @{
        DATE = (Get-Date -Format "yyyy-MM-dd")
        PROJECT_NAME = $Name
        PRIMARY_GEO = "TBD"
        TARGET_USER = "TBD"
        BUYER = "TBD"
        PAIN_POINT = "TBD"
        PRODUCT_WEDGE = "TBD"
        ALTERNATIVES = "TBD"
        VALIDATION_STAGE = "L0"
        IN_SCOPE = "TBD"
        OUT_OF_SCOPE = "TBD"
        CLAIM = "TBD"
        WHAT_IT_PROVES = "TBD"
        OPEN_QUESTION = "TBD"
        QUESTION_1 = "What is the highest-confidence pain point for this project?"
        WHY_1 = "The wedge is undefined until the operational pain is precise."
        HOW_1 = "Run desk research and 3-5 expert calls."
        STAGE_1 = "L0 -> L1"
        QUESTION_2 = "Who owns the budget and approval path?"
        WHY_2 = "A problem without a buyer is not enough."
        HOW_2 = "Interview likely operators, buyers, and integrators."
        STAGE_2 = "L1 -> L2"
        QUESTION_3 = "Can the first pilot avoid heavy integration or compliance work?"
        WHY_3 = "Pilot friction determines speed to first contract."
        HOW_3 = "Map current workflow and minimum required controls."
        STAGE_3 = "L2 -> L3"
        SOURCE_URL = "TBD"
        SOURCE_DATE = (Get-Date -Format "yyyy-MM-dd")
    }

    switch ($Name) {
        "Iroko" {
            $defaults.PRIMARY_GEO = "Togo"
            $defaults.TARGET_USER = "tier-2 banks and MFIs"
            $defaults.BUYER = "head of operations, digital banking, or support"
            $defaults.PAIN_POINT = "customer-support and self-service workflows are expensive, fragile, and pressured by digital migration"
            $defaults.PRODUCT_WEDGE = "white-label banking workflow for support, self-care, human handoff, and audit trail"
            $defaults.ALTERNATIVES = "Semoa, internal teams, integrators, call center plus branch"
            $defaults.VALIDATION_STAGE = "L1"
            $defaults.IN_SCOPE = "support, self-care, human handoff, audit trail"
            $defaults.OUT_OF_SCOPE = "bot-initiated payments, full KYC, open general AI assistant"
            $defaults.CLAIM = "there may still be a narrow banking-workflow wedge beyond generic WhatsApp Banking"
            $defaults.WHAT_IT_PROVES = "digital pressure exists, but the anti-incumbent wedge is still unproven"
            $defaults.OPEN_QUESTION = "is there a sellable wedge beyond Semoa and internal workflows?"
            $defaults.QUESTION_1 = "Is there a sellable Iroko wedge beyond Semoa?"
            $defaults.WHY_1 = "Without a clear wedge, the project is category demand without startup space."
            $defaults.HOW_1 = "Interview banks, MFIs, BSPs, and integrators."
            $defaults.STAGE_1 = "L1 -> L2"
            $defaults.QUESTION_2 = "What deterministic WhatsApp workflow remains compliant and acceptable?"
            $defaults.WHY_2 = "Platform and compliance boundaries define the real product."
            $defaults.HOW_2 = "Confirm policy and operating constraints with BSPs and compliance owners."
            $defaults.STAGE_2 = "L1 -> L2"
            $defaults.QUESTION_3 = "Can a pilot start without deep payment-core integration?"
            $defaults.WHY_3 = "Heavy integration kills the first contract."
            $defaults.HOW_3 = "Map the narrowest workflow that still creates ROI."
            $defaults.STAGE_3 = "L2 -> L3"
        }
        "Kapok" {
            $defaults.PRIMARY_GEO = "Togo"
            $defaults.TARGET_USER = "insurers and claims operations teams"
            $defaults.BUYER = "head of claims, operations, CIO, or digital lead"
            $defaults.PAIN_POINT = "claims intake, document collection, and status follow-up are slow, manual, and hard to audit"
            $defaults.PRODUCT_WEDGE = "claims ops SaaS for first notice of loss, document capture, completeness checks, expert queue, status tracking, and fraud flags"
            $defaults.ALTERNATIVES = "email plus Excel, core-insurance modules, brokers, TPAs, internal teams"
            $defaults.VALIDATION_STAGE = "L1"
            $defaults.IN_SCOPE = "first notice of loss, document capture, completeness checklist, expert queue, status tracking, fraud flags"
            $defaults.OUT_OF_SCOPE = "underwriting, pricing, policy administration, generic AI chatbot"
            $defaults.CLAIM = "claims workflow pressure creates a cleaner first wedge than generic insurtech messaging"
            $defaults.WHAT_IT_PROVES = "claims-process pain is recent and operational, but buyer and integration proof still require calls"
            $defaults.OPEN_QUESTION = "can a narrow pilot start without replacing the insurer core?"
            $defaults.QUESTION_1 = "Who owns the budget for claims workflow improvement?"
            $defaults.WHY_1 = "Budget ownership determines whether the project is sellable."
            $defaults.HOW_1 = "Interview claims leads, operations leads, and CIOs."
            $defaults.STAGE_1 = "L1 -> L2"
            $defaults.QUESTION_2 = "Which claims line is the best first wedge?"
            $defaults.WHY_2 = "The first pilot must be narrow enough to show ROI quickly."
            $defaults.HOW_2 = "Compare document defects, delays, and volume by claims line."
            $defaults.STAGE_2 = "L2 -> L3"
            $defaults.QUESTION_3 = "What minimum controls are mandatory for a pilot?"
            $defaults.WHY_3 = "Compliance scope sets the real build cost."
            $defaults.HOW_3 = "Validate with insurer IT, compliance, and local integrators."
            $defaults.STAGE_3 = "L2 -> L3"
        }
    }

    return $defaults
}

function Expand-TemplateContent {
    param([string]$Content, [hashtable]$Context)
    $result = $Content
    foreach ($key in $Context.Keys) {
        $result = $result.Replace("{{${key}}}", [string]$Context[$key])
    }
    return $result
}

function Ensure-ParentDirectory {
    param([string]$Path)
    $parent = Split-Path -Parent $Path
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
}

function Install-RuleFile {
    param([string]$SourcePath, [string]$DestinationPath, [switch]$Overwrite)
    Ensure-ParentDirectory -Path $DestinationPath

    if ($UseSymlinks) {
        if ((Test-Path -LiteralPath $DestinationPath) -and -not $Overwrite) {
            Write-Host "SKIP  $DestinationPath"
            return
        }
        if (Test-Path -LiteralPath $DestinationPath) {
            Remove-Item -LiteralPath $DestinationPath -Force
        }
        New-Item -ItemType SymbolicLink -Path $DestinationPath -Target $SourcePath | Out-Null
        Write-Host "LINK  $DestinationPath"
        return
    }

    if ((Test-Path -LiteralPath $DestinationPath) -and -not $Overwrite) {
        try {
            $srcHash = (Get-FileHash -LiteralPath $SourcePath -Algorithm MD5).Hash
            $dstHash = (Get-FileHash -LiteralPath $DestinationPath -Algorithm MD5).Hash
            if ($srcHash -eq $dstHash) {
                Write-Host "SKIP  $DestinationPath"
                return
            }
        } catch {
            # Broken or unreadable existing file: fall through and replace it.
        }
    }

    if (Test-Path -LiteralPath $DestinationPath) {
        Remove-Item -LiteralPath $DestinationPath -Force -ErrorAction SilentlyContinue
    }
    Copy-Item -LiteralPath $SourcePath -Destination $DestinationPath -Force
    Write-Host "COPY  $DestinationPath"
}

function Install-ScaffoldFile {
    param([string]$SourcePath, [string]$DestinationPath, [bool]$IsTemplate, [hashtable]$Context, [switch]$Overwrite)
    Ensure-ParentDirectory -Path $DestinationPath
    if ((Test-Path -LiteralPath $DestinationPath) -and -not $Overwrite) {
        Write-Host "SKIP  $DestinationPath"
        return
    }

    if ($IsTemplate) {
        $content = Get-Content -LiteralPath $SourcePath -Raw
        $rendered = Expand-TemplateContent -Content $content -Context $Context
        Set-Content -LiteralPath $DestinationPath -Value $rendered -Encoding utf8
    } else {
        Copy-Item -LiteralPath $SourcePath -Destination $DestinationPath -Force
    }
    Write-Host "MAKE  $DestinationPath"
}

function Remove-LegacyRootCopilotCopy {
    $rootCopy = Join-Path $TargetDir "copilot-instructions.md"
    $githubCopy = Join-Path $TargetDir ".github/copilot-instructions.md"

    if ((Test-Path -LiteralPath $rootCopy) -and (Test-Path -LiteralPath $githubCopy)) {
        try {
            $rootHash = (Get-FileHash -LiteralPath $rootCopy -Algorithm MD5).Hash
            $githubHash = (Get-FileHash -LiteralPath $githubCopy -Algorithm MD5).Hash
            if ($rootHash -eq $githubHash) {
                Remove-Item -LiteralPath $rootCopy -Force
                Write-Host "CLEAN $rootCopy"
            } else {
                Write-Host "WARN  Legacy root copilot-instructions.md differs from canonical .github copy; manual review required" -ForegroundColor Yellow
            }
        } catch {
            Write-Host "WARN  Could not compare legacy root copilot-instructions.md; manual review required" -ForegroundColor Yellow
        }
    }
}
function Ensure-PrivateIgnoreBlock {
    $gitignorePath = Join-Path $TargetDir ".gitignore"
    $block = @($PRIVATE_IGNORE_BEGIN) + $PRIVATE_IGNORE_LINES + @($PRIVATE_IGNORE_END)

    if (-not (Test-Path -LiteralPath $gitignorePath)) {
        Set-Content -LiteralPath $gitignorePath -Value $block -Encoding utf8
        Write-Host "MAKE  $gitignorePath"
        return
    }

    $existing = Get-Content -LiteralPath $gitignorePath
    if ($existing -contains $PRIVATE_IGNORE_BEGIN) {
        Write-Host "SKIP  $gitignorePath"
        return
    }

    Add-Content -LiteralPath $gitignorePath -Value ""
    Add-Content -LiteralPath $gitignorePath -Value $block
    Write-Host "EDIT  $gitignorePath"
}

$context = Get-ProjectDefaults -Name $PROJECT_NAME

Write-Host "Installing kuro-rules into $TargetDir" -ForegroundColor Cyan

# Regenerate distribution targets first (best effort, never fatal).
$generator = Join-Path $RULES_DIR "scripts/generate_targets.py"
if (Test-Path $generator) {
    try {
        & python $generator --apply 2>&1 | ForEach-Object { Write-Host "GEN   $_" }
    } catch {
        Write-Host "WARN  generator failed, installing last generated targets" -ForegroundColor Yellow
    }
}

foreach ($file in $RULE_FILES) {
    $src = Join-Path $RULES_DIR $file.Source
    $dst = Join-Path $TargetDir $file.Target
    Install-RuleFile -SourcePath $src -DestinationPath $dst -Overwrite:$ForceRules
}

foreach ($dir in $RULE_DIRS) {
    $srcDir = Join-Path $RULES_DIR $dir.Source
    if (-not (Test-Path $srcDir)) { continue }
    $dstDir = Join-Path $TargetDir $dir.Target
    foreach ($sf in (Get-ChildItem $srcDir -File -Recurse)) {
        $rel = $sf.FullName.Substring($srcDir.Length).TrimStart('\', '/')
        Install-RuleFile -SourcePath $sf.FullName `
            -DestinationPath (Join-Path $dstDir $rel) -Overwrite:$ForceRules
    }
}

$preCommitSrc = Join-Path $RULES_DIR ".pre-commit-config.yaml"
$preCommitDst = Join-Path $TargetDir ".pre-commit-config.yaml"
if (-not (Test-Path $preCommitDst)) {
    Copy-Item -Path $preCommitSrc -Destination $preCommitDst -Force
    Write-Host "COPY  $preCommitDst"
}

foreach ($file in $SCAFFOLD_FILES) {
    $src = Join-Path $RULES_DIR $file.Source
    $dst = Join-Path $TargetDir $file.Target
    Install-ScaffoldFile -SourcePath $src -DestinationPath $dst -IsTemplate $file.Template -Context $context -Overwrite:$ForceScaffold
}

Ensure-PrivateIgnoreBlock
Remove-LegacyRootCopilotCopy

Write-Host ""
Write-Host "Done. Rules installed, prompts live in prompts/, and staged validation lives in research/." -ForegroundColor Green
