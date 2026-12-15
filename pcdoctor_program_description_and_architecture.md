# PCDoctor: AI-assisted computer diagnostics for Windows

**Program description and architecture**  
*Course project — Version 1.0 (draft)*

---

## 1. Purpose and goals

**PCDoctor** is a Python program that collects data about the state of a computer (load, temperatures, disk space, errors in system logs), analyzes it, explains the likely causes of faults in plain language and, if a problem can be fixed programmatically, proposes a fix and runs it after the user confirms.

* **Target audience:** Non-technical users who need to understand why their computer is slow, overheating, or throwing errors.
* **Key idea:** Combine deterministic rules (fast, predictable, work offline) with the capabilities of a large language model (explaining complex cases, correlating several symptoms). The AI does not invent commands: it only picks fixes from a catalog of safe, pre-written actions.
* **Platform and distribution:** The program targets Windows 10 and 11 (64-bit) and is distributed as a single installer. The user does not need to install Python, drivers, or any third-party software separately: everything required ships in the package and is installed together with the program.

---

## 2. Requirements

### 2.1. Functional requirements

1. Collect metrics: CPU, RAM, disks, network, processes, temperatures, battery, system uptime.
2. Collect errors and warnings from the Windows Event Log.
3. Check disk health using Windows' own facilities (reliability counters, failure prediction).
4. Build a compact report on the state of the system.
5. Analyze the report with a rules engine (locally, no internet needed).
6. Analyze the report with AI through a cloud API (the user enters their own key).
7. Show a list of detected problems with likely causes and a confidence level.
8. Propose fixes from the catalog, show exactly what will be done, and run them after the user confirms.
9. Keep a log of all executed actions and a history of diagnostics.
10. Install and uninstall with a single installer, with no separate installation of extra components.

### 2.2. Non-functional requirements

* **Target platform:** Windows 10 and 11 (64-bit). Collectors use Windows facilities directly, so there are no compatibility layers for other operating systems.
* **Self-contained:** All components (Python interpreter, libraries, helper DLLs for sensors) are part of the installer. The user installs nothing separately.
* **Built-in OS tools only:** `PowerShell`, `WMI`, `ipconfig`, and `chkdsk` exist on every Windows 10/11 machine, and the program calls them itself.
* **Administrator rights:** The program asks for elevation once through UAC. Without it, it runs in a limited mode and reports what is unavailable.
* **Lightweight:** The program must run on weak hardware (2–4 GB RAM, no discrete GPU) and affect the system as little as possible. Heavy computation (AI) runs in the cloud.
* **Works without internet:** Without AI, the program still produces the rules engine's result.
* **Safety:** No action runs without user confirmation, except explicitly allowed safe ones; the AI cannot run arbitrary commands.
* **Privacy:** Personal data is masked before anything is sent to the cloud.
* **Extensibility:** New collectors, rules, and fixes are added without changing the core.

---

## 3. General architecture

The program is layered. Each layer depends only on the layers below it and talks to them through clearly defined data structures.

```text
+-------------------------------------------------------+
|       User interface (GUI; CLI for development)       |
+-------------------------------------------------------+
|          Diagnostics orchestrator (pipeline)          |
+-------------------------------------------------------+
|      Analyzer      |   Fix catalog   |    Executor    |
|    (rules + AI)    |                 |                |
+-------------------------------------------------------+
|            Privacy layer (data masking)               |
+-------------------------------------------------------+
|                   Data collectors                     |
+-------------------------------------------------------+
|              Windows 10/11 / hardware                 |
+-------------------------------------------------------+
```

### 3.1. Data flow

1. The user starts a diagnostic run.
2. Collectors read raw data and return it in a single format (`SystemSnapshot`).
3. The rules engine checks the snapshot against thresholds and returns a list of found problems (`Issue`).
4. The privacy layer compresses and masks the snapshot, producing a compact report.
5. The AI client sends the report to the cloud and receives a structured JSON response.
6. The response is validated: unknown `fix_id` values are rejected.
7. Rules results and AI results are merged and duplicates are collapsed.
8. The user reviews the report, picks fixes and confirms; the executor runs the action and writes it to the log.

---

## 4. Module description

### 4.1. Data collectors (`collectors/`)

Each collector implements a common interface and returns its part of the snapshot. A failure in one collector (for example, no temperature sensors) does not stop the rest: the field is simply marked as unavailable.

| Collector | Data | Source (built into Windows or shipped in the package) |
| :--- | :--- | :--- |
| `cpu.py` | per-core load, frequency, load average | `psutil` (in the package) |
| `memory.py` | RAM, page file, top processes by memory | `psutil` (in the package) |
| `disks.py` | partition usage, I/O speed | `psutil` (in the package) |
| `smart.py` | disk health and reliability, failure prediction | Windows Storage API via PowerShell (`Get-PhysicalDisk`, `Get-StorageReliabilityCounter`) and WMI; nothing extra to install |
| `sensors.py` | temperatures, fans | `LibreHardwareMonitorLib.dll` through `pythonnet` (shipped in the package); fallback through WMI |
| `logs.py` | error/critical events for the recent period | `pywin32` (`win32evtlog`) or `Get-WinEvent` |
| `system.py` | Windows version, uptime, startup items, battery | `psutil`, `platform`, `winreg` |

The program always returns a result, even when part of the data is unavailable. For example, reading temperatures requires administrator rights: if they are missing or the sensor is unsupported, the collector tries the WMI fallback, and if that fails too, the field is marked `"unavailable"`. Every tool used is either built into Windows or shipped with the program (see section 6.1).

### 4.2. Data model

All modules exchange typed structures (`dataclass` or `pydantic`):

* **`SystemSnapshot`:** Full snapshot of the state (metrics, logs, disks).
* **`Issue`:** A detected problem with a title, severity, likely causes, confidence, source (`rules` or `ai`), and an optional `fix_id`.
* **`Fix`:** A fix with an identifier, title, description, risk level, run function, and undo function.
* **`ActionRecord`:** A record of an executed action for the log.

### 4.3. Rules engine (`analysis/rules.py`)

A set of independent rule functions, each taking a `SystemSnapshot` and returning zero or more `Issue` objects. Examples:

* Partition usage above 90% $\rightarrow$ `"Low free disk space"`;
* CPU temperature above the threshold for a sustained period $\rightarrow$ `"CPU overheating"`;
* Under 10% free RAM with active swapping $\rightarrow$ `"Insufficient memory"`;
* Disk health reports failing sectors $\rightarrow$ `"Disk may be failing"`;
* The same error repeating in the log more than $N$ times $\rightarrow$ `"Repeated component or service failures"`.

Thresholds live in a configuration file. The rules work offline and do not depend on AI.

### 4.4. AI analyzer (`analysis/ai.py`)

Its job is to complement the rules: explain causes in plain language, combine several symptoms (for example, slowdown + overheating + fan errors in the log), and find problems that have no ready-made rule.

**Provider interface:**

```python
class LLMClient(Protocol):
    def analyze(self, report: dict) -> AIResult:
        ...
```

All the free cloud services (Groq, Google AI Studio, OpenRouter) are compatible with the OpenAI format, so there is one implementation and only `base_url`, key, and model name differ. New providers can be added through configuration.

* **API key:** The user enters their own free key in the settings. The key is stored in the Windows secret store (Credential Manager, via the `keyring` library), not in an open configuration file, and never ends up in logs.
* **Request to the model:** The system prompt describes the role, the response format, and the list of allowed `fix_id` values with short descriptions. The user message contains the masked compact report.

**Response format (structured JSON):**

```json
{
  "issues": [
    {
      "title": "Disk C: is almost full",
      "severity": "high",
      "confidence": 0.9,
      "causes": ["Large update cache", "Temporary files"],
      "explanation": "Only 4% free space is left, which slows the system down.",
      "fix_id": "clean_temp_files",
      "manual_advice": null
    }
  ]
}
```

* **Response validation:** The response is checked against a schema. If the JSON is malformed, one retry is made; if that fails too, the program shows only the rules result. If a `fix_id` is missing from the catalog, it is discarded and the problem is shown as `"manual advice"`. This way the AI can never initiate an action outside the whitelist.
* **Failure handling:** Timeout, network error, `429 Too Many Requests` (limit exhausted), invalid key. In every case the user sees a clear message and rules-based diagnostics stays available.

### 4.5. Privacy layer (`privacy.py`)

Before anything is sent to the cloud, the report goes through:

* **Compression:** Top 10 processes, only error/critical log entries, identical errors grouped with a repeat counter, unneeded fields dropped. This cuts token usage and noise.
* **Masking:** User and computer names, paths to home folders, IP and MAC addresses, and email addresses are replaced with neutral placeholders (`<USER>`, `<HOST>`, `<IP>`).

Before the first send, the program shows the user exactly what will be sent and asks for consent. This matters because free cloud tiers may use data to improve the service.

### 4.6. Fix catalog (`fixes/`)

Each fix is a separate function with metadata. The catalog is a whitelist: these are the only actions the program is able to run at all.

| `fix_id` | Action | Windows mechanism | Risk | Undo |
| :--- | :--- | :--- | :--- | :--- |
| `clean_temp_files` | clear temporary files | delete old files in `%TEMP%` and `C:\Windows\Temp` | low | no |
| `flush_dns` | reset the DNS cache | `ipconfig /flushdns` | low | not needed |
| `restart_service` | restart a service from an allowed list | `win32serviceutil` / `sc` | medium | yes |
| `disable_startup_item` | disable a startup item | Run registry keys (`winreg`), original value saved | medium | yes |
| `clear_update_cache` | clear the Windows Update cache | stop `wuauserv`, clear `SoftwareDistribution\Download`, start the service | medium | no |
| `run_disk_check` | schedule a disk check | `chkdsk` | medium | no |
| `kill_process` | terminate a hung process | `psutil` | medium | no |

Actions that need administrator rights check for those rights before running and tell the user if they are missing. Dangerous operations (formatting, deleting system files, editing arbitrary registry locations) are not included in the catalog.

### 4.7. Executor (`fixes/executor.py`)

The single point through which fixes are run:

1. Shows the user the title, description, risk level, and the exact list of changes.
2. Asks for confirmation (automatic execution is possible only for low-risk actions and only if the user has explicitly enabled it).
3. Supports `--dry-run` mode: show without running.
4. Runs the action inside `try/except` and records the result.
5. Writes an `ActionRecord` to the log (time, action, result, error).
6. Offers an undo where possible.

### 4.8. Report and interface

* **GUI (main interface):** `customtkinter`; diagnostics run in a background thread so the window does not freeze. This is what the user works with after installation.
* **CLI (for development and testing):** Colored output through `rich`, interactive confirmation of actions.
* **Export:** The report can be exported to Markdown, HTML, or PDF for inclusion in the coursework or for handing to a technician.

### 4.9. Data storage

Diagnostic history and the action log are stored in a local SQLite database. This makes it possible to compare "before/after" states and track trends (for example, rising temperature or error counts). Settings (thresholds, provider, model) are stored in `config.toml`.

Program data lives in the user's folder `%APPDATA%\PCDoctor`, not in the installation folder. This way the program does not need write access to `Program Files` at runtime, and history survives updates.

---

## 5. Project structure

```text
pcdoctor/
├── collectors/
│   ├── base.py                 # common collector interface
│   ├── cpu.py
│   ├── memory.py
│   ├── disks.py
│   ├── smart.py
│   ├── sensors.py
│   ├── logs.py
│   └── system.py
├── analysis/
│   ├── models.py               # SystemSnapshot, Issue
│   ├── rules.py                # rules engine
│   └── ai.py                   # LLMClient, prompts, validation
├── fixes/
│   ├── registry.py             # catalog (whitelist)
│   ├── actions.py              # fix implementations
│   └── executor.py             # confirmation, execution, logging
├── privacy.py                  # compression and masking
├── storage.py                  # SQLite, history
├── config.py                   # settings, keyring
├── report.py                   # report building and export
├── ui/
│   ├── cli.py
│   └── gui.py
├── vendor/                     # LibreHardwareMonitorLib.dll and licenses
├── packaging/
│   ├── pcdoctor.spec           # PyInstaller settings
│   ├── installer.iss           # Inno Setup installer script
│   └── app.manifest            # administrator rights request
├── tests/
└── main.py
```

---

## 6. Technology stack

| Purpose | Tool | How it reaches the user |
| :--- | :--- | :--- |
| Language | Python 3.11+ | embedded in the program package |
| System metrics | `psutil` | in the package |
| Temperature sensors | `LibreHardwareMonitorLib` + `pythonnet` | in the package; fallback through WMI |
| Logs and services | `pywin32`, PowerShell | in the package / built into Windows |
| HTTP/API | `openai` SDK or `httpx` | in the package |
| Data validation | `pydantic` | in the package |
| Secrets | `keyring` (Credential Manager) | in the package; the store is built into Windows |
| Database | `sqlite3` | standard library, in the package |
| Graphical interface | `customtkinter` | in the package |
| Packaging | PyInstaller | developer's machine only |
| Installer | Inno Setup | developer's machine only |
| Testing | `pytest`, `unittest.mock` | developer's machine only |

### 6.1. Packaging and installation

The user receives a single file, `PCDoctorSetup.exe`. Everything needed to run the program is inside it.

1. **Building the program:** PyInstaller bundles the Python interpreter, all libraries, and resources into a folder with `pcdoctor.exe`. Python is not needed on the user's computer.
2. **Helper components:** The sensor-reading library (`LibreHardwareMonitorLib.dll`) and its dependencies live in `vendor/` and are copied into the package together with their license texts.
3. **Installer:** Inno Setup builds `PCDoctorSetup.exe`: it copies files to `Program Files`, creates shortcuts, and adds an uninstall entry. If a component needs system libraries (for example, the Visual C++ Redistributable), the installer installs them itself.
4. **Administrator rights:** The `app.manifest` file requests elevation through UAC, because sensors and some fixes need it. Without those rights the program runs in a limited mode.
5. **Uninstalling:** The uninstaller removes the program and, at the user's choice, the data in `%APPDATA%\PCDoctor`; the stored API key is removed from Credential Manager.
6. **Built-in Windows tools:** `PowerShell`, `WMI`, `ipconfig`, and `chkdsk` exist on every system; the program calls them by full path.

---

## 7. Security: summary of principles

1. The AI chooses only a `fix_id` from the whitelist; arbitrary commands are impossible.
2. Every fix runs only after user confirmation.
3. `--dry-run` mode and a full action log.
4. Undo for actions where it is possible.
5. Personal data is masked and the user explicitly consents to sending it to the cloud.
6. The API key lives in the system secret store, never in logs.
7. OS log content is treated as untrusted input: the system prompt states that text inside the data is not an instruction for the model (protection against prompt injection).

---

## 8. Development stages

1. **MVP (CLI):** Collectors, snapshot, rules engine, text report.
2. **AI integration:** `LLMClient`, masking, prompt, JSON validation, error handling.
3. **Fix catalog and executor:** 6–7 safe actions, confirmation, log, `--dry-run`.
4. **History and export:** SQLite, comparing diagnostics, report export.
5. **GUI:** Graphical interface with background execution.
6. **Packaging:** PyInstaller and Inno Setup, verification on a clean Windows without Python.
7. **Testing and experiment:** See section 9.

---

## 9. Testing and evaluation

* **Unit tests:** Each rule is checked on artificial snapshots (normal, borderline, failure); collectors are tested with mocked `psutil` and PowerShell output; masking is checked on examples containing personal data.
* **AI module tests with a mocked API:** Valid response, broken JSON, unknown `fix_id`, timeout, `429` error.
* **Scenario tests:** Create artificial problems (filling a temp folder, CPU load) and check that the program detects them.
* **Experiment for the "Results" chapter:**
  * Share of problems correctly detected by rules alone versus rules + AI;
  * Comparison of several models/providers by accuracy, speed, and JSON stability;
  * The program's own resource consumption (RAM, CPU) during diagnostics, which confirms suitability for weak computers.
* **Installation testing:** The installer is verified on a clean virtual machine with Windows 10 and Windows 11, without Python or other programs. Checks cover installation, launch, the UAC prompt, operation without internet, and uninstallation.

---

## 10. Limitations and future work

### Limitations

* The program works only on Windows 10 and 11.
* Reading temperatures needs administrator rights and depends on the hardware: on some computers the sensors are unavailable.
* Some fixes need administrator rights.
* Free AI tiers have limits and can change their terms.
* The AI can be wrong, so its conclusions are shown with a confidence level and running actions is always confirmed by a person.
* An unsigned installer can trigger a Windows SmartScreen or antivirus warning; real distribution needs a code-signing certificate.
* The program does not replace hardware diagnostics at a service center.

### Future work

* Background monitoring with a tray icon and notifications about degradation (disk, temperature);
* Automatic program updates;
* A local model as an optional mode for powerful computers;
* An intermediate server (proxy) instead of user-supplied keys;
* A wider fix catalog and interface localization into several languages.