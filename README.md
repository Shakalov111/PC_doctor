# PCDoctor Application

## Overview

PCDoctor is a Windows diagnostics assistant that performs comprehensive system analysis, detects issues, and provides safe remediation actions. It collects system information, runs diagnostic rules, optionally uses AI analysis, and generates detailed reports.

The application is designed to work without internet access for diagnostics, with AI features requiring API key configuration via Windows Credential Manager.

## Launch Instructions

### CLI (Command Line Interface)

```bash
python -m pcdoctor.main --json --no-logs
```

### GUI Application

```bash
python -m pcdoctor.ui.gui
```

## Modules

### 1. Collectors (`pcdoctor/collectors/`)

All system data is collected through a plugin-based collector system. Each collector implements the `Collector` abstract base class and runs independently - one failure does not stop the entire diagnostics process.

| Collector | Name | Description |
|-----------|------|-------------|
| `CPUCollector` | `cpu` | Collects CPU information: logical/physical cores, usage percentage, per-core utilization, and current frequency |
| `MemoryCollector` | `memory` | Collects memory information: total/available RAM, usage percentage, swap stats, and top 10 processes by memory consumption |
| `DiskCollector` | `disks` | Collects disk partition information: mountpoints, filesystems, used/free space, and IO counters |
| `NetworkCollector` | `network` | Collects network statistics: bytes sent/received, packets, errors, and drops |
| `SensorsCollector` | `sensors` | Collects temperature sensor readings from hardware monitoring |
| `SystemCollector` | `system` | Collects overall system information: OS version, release, machine type, Python version, boot time, uptime, and battery status |
| `PythonCollector` | `platform` | Collects Python runtime details (implementation, version, executable path, OS platform) |
| `SMARTCollector` | `smart` | Collects disk health information via Windows PowerShell (SMART attributes, reliability counters) |

Each collector returns a `dict` of data that is integrated into the system `Snapshot`. Errors are individually caught and recorded in `collector_errors`, then displayed in reports.

### 2. Analysis (`pcdoctor/analysis/`)

The analysis engine examines the collected snapshot and detects issues using rule-based logic.

| Component | Description |
|-----------|-------------|
| `analyze()` | Main analysis function that runs all diagnostic checks and returns a list of `Issue` objects |
| `_check_disks()` | Checks disk space usage; flags partitions above 80% (warning) or 95% (critical) |
| `_check_memory()` | Checks available memory; flags low RAM conditions (below 10% free) with swap usage details |
| `_check_cpu()` | Checks CPU usage; flags sustained high usage above 90% threshold |
| `_check_temperatures()` | Checks temperature sensors; flags high/critical temperatures with configurable thresholds |
| `_check_events()` | Checks Windows Event Log for repeated errors/critical events (5+ occurrences) |
| `_check_disk_health()` | Checks SMART disk health; warns on degraded/unknown health status and high I/O error counts |

Each check produces `Issue` objects with severity levels (high/medium/low), confidence scores, causes, and explanations.

### 3. AI Analysis (`pcdoctor/analysis/ai.py`)

Optional AI-powered analysis that complements the rules engine.

- Uses OpenAI-compatible APIs (Groq, Google AI Studio, OpenRouter, etc.)
- Analyzes masked, compressed reports to avoid sending PII to cloud services
- Returns issues with `fix_id` values from the whitelist or `manual_advice` strings
- All AI responses are validated against a schema; only approved fix IDs can be suggested
- Requires API key stored in Windows Credential Manager

### 4. Fixes (`pcdoctor/fixes/`)

A whitelist of safe, pre-written remediation actions. The catalog is intentionally small and auditable.

| Fix ID | Title | Risk Level | Description |
|--------|-------|------------|-------------|
| `clean_temp_files` | Clear temporary files | low | Deletes old files in `%TEMP%` and `C:\Windows\Temp` to free disk space |
| `flush_dns` | Reset DNS cache | low | Flushes the DNS resolver cache using `ipconfig /flushdns` |
| `restart_service` | Restart a Windows service | medium | Restarts a service from the allowed list using `sc` or `win32serviceutil` |
| `disable_startup_item` | Disable a startup item | medium | Disables a startup item via Run registry keys (original value saved for undo) |
| `clear_update_cache` | Clear Windows Update cache | medium | Stops `wuauserv`, clears `SoftwareDistribution\Download`, restarts the service |
| `run_disk_check` | Schedule a disk check | medium | Runs `chkdsk` to check and repair file system errors |
| `kill_process` | Terminate a hung process | medium | Terminates a process by PID using `psutil` |

All fixes require administrator rights for medium-risk operations. The AI can only return `fix_id` values that exist in the catalog.

### 5. Privacy (`pcdoctor/privacy.py`)

Compression and masking layer for cloud-bound reports.

- **Masking**: Replaces email addresses, IP addresses, MAC addresses, and hostnames with neutral placeholders (`<EMAIL>`, `<IP>`, `<MAC>`)
- **Compression**: Produces compact reports from full snapshots, keeping only useful diagnostic fields:
  - Top 10 processes by memory
  - Error/critical log events (grouped with repeat counts)
  - Disk partitions with usage above threshold
  - Sensor readings above warning temperature
  - Summary-level CPU/memory/network stats
- **`prepare_for_cloud()`**: Combines compression and masking for safe transmission to cloud AI services

### 6. Reports (`pcdoctor/report.py`)

Builds human-readable diagnostic reports in multiple formats:

- **Text format**: Plain-text report with structured sections
- **Markdown format**: Markdown report with tables and headers (default for export)
- **HTML format**: Full HTML report with styling for sharing

The `export_report()` function supports all three formats via the `--export` CLI argument or GUI export button.

### 7. Storage (`pcdoctor/storage.py`)

Local SQLite database for diagnostic history and action logs.

- Stored under `%APPDATA%\PCDoctor\pcdoctor.db`
- Enables before/after comparisons and trend tracking (rising temperatures, error counts, etc.)
- No internet access or external services required
- Tables: `diagnostics` (stored snapshots and issues) and `actions` (executed fixes with success/failure)

### 8. Configuration (`pcdoctor/config.py`)

Application settings management.

- **Settings file**: `config.toml` alongside the application
- **API key**: Stored in Windows Credential Manager via `keyring` library (never in open config files)
- **Configuration sections**:
  - AI settings: provider, base URL, model, enabled flag
  - Diagnostic rules: warning thresholds (disk, RAM, CPU, temperature)
  - Safety settings: confirmation requirements, auto-execute low-risk, dry-run mode
  - Data directory: customizable storage location

### 9. Main CLI (`pcdoctor/main.py`)

The command-line entry point that orchestrates the diagnostics pipeline.

- **Arguments**:
  - `--json`: Print snapshot and issues as JSON
  - `--no-logs`: Skip Windows Event Log collection
  - `--top-processes`: Number of RAM-heavy processes to show (0-10)
  - `--export`: Export report format (markdown, html, text)
  - `--export-path`: Path to write the exported report
  - `--ai`: Enable AI analysis (requires API key)
  - `--fix`: Execute a fix by fix_id (requires confirmation)

- **Flow**:
  1. Collect system snapshot (individual collectors run independently)
  2. Run rules-based analysis
  3. Optionally run AI analysis
  4. Save diagnostic to storage
  5. Render report (CLI output or JSON)
  6. Optionally export report
  7. Optionally execute fixes

### 10. GUI (`pcdoctor/ui/gui.py`)

Graphical user interface built with `customtkinter`.

- **Pages**: Dashboard, Diagnostics, Issues & Fixes, History, Settings
- **Features**:
  - Run diagnostics in background thread (window never freezes)
  - Enable/disable AI analysis
  - Save/load API key from Windows Credential Manager
  - Configure AI provider, base URL, and model
  - Export reports in markdown, HTML, or text formats
  - View diagnostic history and action log
  - Settings for confirmation requirements and auto-execute low-risk fixes
  - Appearance mode (System/Light/Dark)

## Privacy & Safety

- All diagnostics work without internet access
- AI features require explicit user consent and API key configuration
- Before any cloud transmission, reports are compressed and PII is masked
- The fix catalog is whitelisted; AI cannot suggest commands outside the approved list
- Administrator rights are required for medium-risk fixes and properly checked
- No arbitrary commands are executed without user confirmation

## Requirements

- Python 3.11+
- Dependencies: `psutil>=5.9.8`, `rich>=13.7.0`, `httpx>=0.27.0`, `keyring>=25.3.0`, `customtkinter>=6.0.0`, `tomli_w>=1.0.0` (optional), `pytest>=8.0` (dev)
