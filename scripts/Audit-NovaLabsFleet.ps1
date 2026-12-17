#Requires -Version 7.0

<#
.SYNOPSIS
    Perform a read-only native package inventory across NovaLabs hosts.

.DESCRIPTION
    Connects through configured SSH aliases and inspects the native
    package database and existing APT metadata.

    Does not install packages, refresh repositories, modify remote
    configuration, or request elevated privileges.

.PARAMETER Targets
    SSH aliases to audit.

.PARAMETER Packages
    Native package identifiers to inspect.

.PARAMETER Compliance
    Compare the complete native and Mise inventories against local
    repository policy. Requires Python 3.11 or newer.

.PARAMETER JsonPath
    Optional destination for a machine-readable inventory report.
#>

[CmdletBinding()]
param(
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9._-]*$')]
    [string[]]$Targets = @(
        'zgx', 'ops-lab', 'worker1', 'lovelace',
        'proxmox', 'docker', 'pihole'
    ),

    [ValidatePattern('^[a-z0-9][a-z0-9+.-]*$')]
    [string[]]$Packages,

    [switch]$Compliance,

    [string]$JsonPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

if ($Compliance -and $PSBoundParameters.ContainsKey('Packages')) {
    throw 'Compliance mode requires the complete native catalog.'
}

$executables = @()
$evaluator = Join-Path $PSScriptRoot 'fleet-compliance.py'

if ($Compliance) {
    $executables = @(& python $evaluator --executables)

    if ($LASTEXITCODE -ne 0 -or $executables.Count -eq 0) {
        throw 'Unable to load compliance executable inventory.'
    }

    if (@($executables | Where-Object {
        $_ -cnotmatch '^[a-z0-9][a-z0-9+.-]*$'
    }).Count -gt 0) {
        throw 'Invalid executable inventory.'
    }
}

# Default to the authoritative native package inventory.
if (-not $PSBoundParameters.ContainsKey('Packages')) {
    $catalogPath = Join-Path $PSScriptRoot 'native-packages.tsv'

    $catalog = @(
        Import-Csv -LiteralPath $catalogPath -Delimiter "`t"
    )

    if ($catalog.Count -eq 0) {
        throw 'Native package catalog is empty.'
    }

    if (@($catalog | Where-Object {
        $_.scope -cnotin @('common', 'any', 'named', 'deferred')
    }).Count -gt 0) {
        throw 'Invalid native package catalog scope.'
    }

    if (@($catalog | Group-Object package |
        Where-Object Count -gt 1).Count -gt 0) {
        throw 'Duplicate native package catalog entries.'
    }

    $Packages = @($catalog.package)
}

if (@($Packages).Count -eq 0 -or @($Packages | Where-Object {
    $_ -cnotmatch '^[a-z0-9][a-z0-9+.-]*$'
}).Count -gt 0) {
    throw 'Invalid or empty package inventory.'
}

$Packages = @($Packages | Sort-Object -Unique)
$Targets = @($Targets | Select-Object -Unique)

$probe = @'
set -eu

. /etc/os-release

printf 'HOST\t%s\t%s\t%s\n' \
    "$(hostname)" "$(uname -m)" "$PRETTY_NAME"

for package in __PACKAGES__; do
    installed="$(dpkg-query -W -f='${Status}' \
        "$package" 2>/dev/null || true)"

    if [ "$installed" = "install ok installed" ]; then
        installed="$(dpkg-query -W -f='${Version}' "$package")"
    else
        installed="-"
    fi

    candidate="$(apt-cache policy "$package" 2>/dev/null |
        awk '/Candidate:/ {print $2; exit}')"

    case "$candidate" in
        ""|"(none)") candidate="-" ;;
    esac

    printf 'PACKAGE\t%s\t%s\t%s\n' \
        "$package" "$installed" "$candidate"
done
if [ "__COMPLIANCE__" = yes ]; then
    cd "$HOME"

    profile="$(cat "$HOME/.config/novalab/host" 2>/dev/null || true)"
    printf 'PROFILE\t%s\n' "${profile:--}"

    printf 'PLATFORM\t%s\t%s\t%s\n' \
        "$(uname -s)" "$ID" "${CARGO_HOME:-$HOME/.cargo}"

    mise="$HOME/.local/bin/mise"
    with_docker=false

    if [ "$profile" = ubuntulab ]; then
        with_docker=unknown

        if [ -x "$mise" ] &&
            chezmoi="$("$mise" which chezmoi 2>/dev/null)" &&
            [ -x "$chezmoi" ]
        then
            with_docker="$(
                "$chezmoi" execute-template \
                    '{{ if hasKey . "withDocker" }}{{ .withDocker }}{{ else }}unknown{{ end }}' \
                    2>/dev/null || printf unknown
            )"
        fi
    fi

    printf 'DOCKER\t%s\n' "$with_docker"

    if [ ! -x "$mise" ]; then
        printf 'MISE\tmissing\t-\n'
    elif inventory="$("$mise" ls --current --json 2>/dev/null)"; then
        printf 'MISE\tok\t'
        printf '%s' "$inventory" | base64 -w0
        printf '\n'
    else
        printf 'MISE\terror\t-\n'
    fi

    for executable in __EXECUTABLES__; do
        resolved="-"

        if [ -x "$mise" ]; then
            candidate="$(
                "$mise" which "$executable" 2>/dev/null || true
            )"

            case "$candidate" in
                /*)
                    if [ -x "$candidate" ]; then
                        resolved="$candidate"
                    fi
                    ;;
            esac
        fi

        printf 'RESOLVE\t%s\t%s\n' "$executable" "$resolved"
    done
fi

'@

$probe = $probe.Replace('__PACKAGES__', ($Packages -join ' '))
$probe = $probe.Replace(
    '__COMPLIANCE__',
    $(if ($Compliance) { 'yes' } else { 'no' })
)

$probe = $probe.Replace(
    '__EXECUTABLES__',
    ($executables -join ' ')
)

$probe = $probe.Replace("`r", '')

$reports = [System.Collections.Generic.List[object]]::new()

Write-Host "`nNovaLabs Fleet Audit" -ForegroundColor Cyan
Write-Host ('=' * 64)

foreach ($target in $Targets) {
    Write-Host "`n=== $target ===" -ForegroundColor Cyan

    try {
        $output = @(
            & ssh -T -o BatchMode=yes -o ConnectTimeout=5 $target $probe 2>&1
        )

        $result = $LASTEXITCODE
        $lines = @($output | ForEach-Object { $_.ToString() })

        if ($result -ne 0) {
            throw "SSH or remote probe failed ($result): $($lines -join ' ')"
        }

        $identity = @(
            $lines | Where-Object { $_.StartsWith("HOST`t") }
        )

        if ($identity.Count -ne 1) {
            throw 'Invalid or missing remote host identity.'
        }

        $fields = $identity[0] -split "`t", 4

        if ($fields.Count -ne 4) {
            throw 'Malformed remote identity record.'
        }

        $rows = @(
            foreach ($line in $lines) {
                if (-not $line.StartsWith("PACKAGE`t")) {
                    continue
                }

                $parts = $line -split "`t", 4

                if ($parts.Count -ne 4) {
                    throw 'Malformed package record.'
                }

                [pscustomobject]@{
                    Package = $parts[1]
                    Installed = $parts[2]
                    Candidate = $parts[3]
                    Present = $parts[2] -ne '-'
                    Available = $parts[3] -ne '-'
                    DifferentCandidate = (
                        $parts[2] -ne '-' -and
                        $parts[3] -ne '-' -and
                        $parts[2] -ne $parts[3]
                    )
                }
            }
        )

        $actual = @($rows.Package | Sort-Object -Unique)

        if (
            $rows.Count -ne $Packages.Count -or
            $actual.Count -ne $Packages.Count -or
            ($actual -join ',') -ne ($Packages -join ',')
        ) {
            throw 'Incomplete or unexpected package inventory.'
        }

        $assessment = $null
        $verdict = 'NotRequested'
        $profile = '-'

        if ($Compliance) {
            $payload = ConvertTo-Json -InputObject $lines -Compress

            $evaluation = @(
                $payload | & python $evaluator --target $target 2>&1
            )

            $evaluationStatus = $LASTEXITCODE

            if ($evaluationStatus -ne 0) {
                throw "Compliance evaluation failed: $($evaluation -join ' ')"
            }

            $assessment = ($evaluation -join "`n") | ConvertFrom-Json
            $verdict = $assessment.Verdict
            $profile = $assessment.Profile
        }

        $reports.Add([pscustomobject]@{
            Alias = $target
            Hostname = $fields[1]
            Architecture = $fields[2]
            Distribution = $fields[3]
            Status = 'Success'
            Profile = $profile
            Compliance = $verdict
            Assessment = $assessment
            Installed = @($rows | Where-Object Present).Count
            Missing = @($rows | Where-Object { -not $_.Present }).Count
            Unavailable = @($rows | Where-Object { -not $_.Available }).Count
            DifferentCandidate = @($rows | Where-Object DifferentCandidate).Count
            Packages = $rows
            Error = $null
        })

        Write-Host "$($fields[1]) | $($fields[2]) | $($fields[3])"

        if ($Compliance) {
            Write-Host "Profile: $profile"
            Write-Host "Compliance: $verdict"

            Write-Host (
                "Native requirements: {0}/{1}" -f
                ($assessment.NativeRequired - @($assessment.NativeMissing).Count),
                $assessment.NativeRequired
            )

            Write-Host (
                "Mise requirements: {0}/{1}" -f
                $assessment.MiseCompliant,
                $assessment.MiseRequired
            )

            foreach ($issue in $assessment.IdentityIssues) {
                Write-Warning $issue
            }

            foreach ($package in $assessment.NativeMissing) {
                Write-Warning "Missing native package: $package"
            }

            if (@($assessment.MiseIssues).Count -gt 0) {
                $assessment.MiseIssues |
                    Format-Table Application, Expected, Actual, Status -AutoSize |
                    Out-Host
            }
        }
        else {
        $rows |
            Format-Table Package, Installed, Candidate, DifferentCandidate -AutoSize |
            Out-Host
        }
    }
    catch {
        Write-Warning "${target}: $($_.Exception.Message)"

        $reports.Add([pscustomobject]@{
            Alias = $target
            Status = 'Failed'
            Profile = '-'
            Compliance = 'Unavailable'
            Assessment = $null
            Installed = $null
            Missing = $null
            Unavailable = $null
            DifferentCandidate = $null
            Packages = @()
            Error = $_.Exception.Message
        })
    }
}

Write-Host "`n=== Fleet summary ===" -ForegroundColor Cyan

if ($Compliance) {
    $reports |
        Format-Table Alias, Profile, Status, Compliance -AutoSize |
        Out-Host
}
else {
    $reports |
        Format-Table Alias, Status, Installed, Missing, Unavailable, DifferentCandidate -AutoSize |
        Out-Host
}

if ($JsonPath) {
    [pscustomobject]@{
        SchemaVersion = $(if ($Compliance) { 2 } else { 1 })
        TimestampUtc = [DateTime]::UtcNow.ToString('o')
        AuditType = $(if ($Compliance) {
            'fleet-compliance'
        } else {
            'native-package-inventory'
        })
        RequestedPackages = $Packages
        Hosts = $reports.ToArray()
    } |
        ConvertTo-Json -Depth 12 |
        Out-File -LiteralPath $JsonPath -Encoding utf8 -NoClobber

    Write-Host "Report saved: $JsonPath" -ForegroundColor Green
}

if (@($reports | Where-Object Status -eq 'Failed').Count -gt 0) {
    exit 1
}

if ($Compliance -and @(
    $reports | Where-Object Compliance -eq 'Noncompliant'
).Count -gt 0) {
    exit 2
}

exit 0
