from __future__ import annotations

from .models import Issue, SystemSnapshot

DISK_WARNING_PERCENT = 80.0
DISK_CRITICAL_PERCENT = 95.0
RAM_FREE_WARNING_PERCENT = 10.0
CPU_WARNING_PERCENT = 90.0
CPU_TEMPERATURE_WARNING_C = 85.0
DISK_TEMPERATURE_WARNING_C = 60.0
DISK_ERROR_THRESHOLD = 100
REPEATED_EVENT_COUNT = 5
DISK_HEALTH_WARNING_STATUSES = {"unhealthy", "warning", "unknown"}


def analyze(snapshot: SystemSnapshot) -> list[Issue]:
    issues: list[Issue] = []
    _check_disks(snapshot, issues)
    _check_memory(snapshot, issues)
    _check_cpu(snapshot, issues)
    _check_temperatures(snapshot, issues)
    _check_events(snapshot, issues)
    _check_disk_health(snapshot, issues)
    return issues


def _check_disks(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    disks = snapshot.disks
    if isinstance(disks, dict):
        partitions = disks.get("partitions", [])
    elif isinstance(disks, list):
        partitions = disks
    else:
        partitions = []

    if not isinstance(partitions, list):
        return

    for disk in partitions:
        if not isinstance(disk, dict):
            continue
        used_percent = disk.get("used_percent")
        if used_percent is None:
            continue

        mountpoint = disk.get("mountpoint") or disk.get("device") or "unknown"
        free_gb = disk.get("free_gb")
        total_gb = disk.get("total_gb")

        free_text = f"{free_gb:.1f} GB" if isinstance(free_gb, (int, float)) else (str(free_gb) if free_gb is not None else "unknown")
        total_text = f" of {total_gb:.1f} GB" if isinstance(total_gb, (int, float)) else ""

        if used_percent > DISK_WARNING_PERCENT:
            issues.append(
                Issue(
                    title=f"Low free disk space ({mountpoint})",
                    severity="high" if used_percent >= DISK_CRITICAL_PERCENT else "medium",
                    confidence=0.99,
                    causes=[
                        f"Partition {mountpoint} is at {used_percent:.1f}% usage",
                        "Temporary files, caches, or large datasets may be filling the volume",
                    ],
                    explanation=(
                        f"{mountpoint} is {used_percent:.1f}% full; "
                        f"{free_text}{total_text} remains free."
                    ),
                )
            )


def _check_memory(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    memory = snapshot.memory if isinstance(snapshot.memory, dict) else {}
    total_mb = memory.get("total_mb")
    available_mb = memory.get("available_mb")
    if not total_mb or available_mb is None:
        return

    free_percent = (available_mb / total_mb) * 100
    swap_percent = memory.get("swap_percent") or 0.0

    top_processes: list[str] = []
    processes = memory.get("processes", [])
    if isinstance(processes, list) and processes:
        sorted_procs = sorted(
            (p for p in processes if isinstance(p, dict)),
            key=lambda p: p.get("memory_mb") or 0,
            reverse=True,
        )[:5]
        for proc in sorted_procs:
            name = proc.get("name") or "unknown"
            mem_mb = proc.get("memory_mb")
            if isinstance(mem_mb, (int, float)) and mem_mb > 0:
                top_processes.append(f"{name} ({mem_mb:.1f} MB)")

    if free_percent < RAM_FREE_WARNING_PERCENT and swap_percent > 0:
        causes = [
            f"Only {available_mb:.0f} MB of {total_mb:.0f} MB physical RAM is available",
            f"System is relying on page file / swap ({swap_percent:.1f}% used)",
        ]
        if top_processes:
            causes.append("Top RAM consumers: " + ", ".join(top_processes))

        issues.append(
            Issue(
                title="Insufficient available memory",
                severity="high",
                confidence=0.95,
                causes=causes,
                explanation=(
                    f"Only {free_percent:.1f}% ({available_mb:.0f} MB / {total_mb:.0f} MB) "
                    f"of physical memory is free; swap usage is {swap_percent:.1f}%."
                ),
            )
        )


def _check_cpu(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    cpu = snapshot.cpu if isinstance(snapshot.cpu, dict) else {}
    usage = cpu.get("usage_percent")
    if isinstance(usage, (int, float)) and usage > CPU_WARNING_PERCENT:
        issues.append(
            Issue(
                title="High CPU usage",
                severity="medium",
                confidence=0.85,
                causes=[
                    f"CPU utilization reached {usage:.1f}% (above {CPU_WARNING_PERCENT:.0f}% threshold)",
                    "Active applications or background system tasks may be saturating processor cores",
                ],
                explanation=f"Average CPU utilization during the sample was {usage:.1f}%.",
            )
        )


def _check_temperatures(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    sensors = snapshot.sensors if isinstance(snapshot.sensors, dict) else {}
    readings = sensors.get("readings", [])
    if not isinstance(readings, list):
        return

    for reading in readings:
        if not isinstance(reading, dict):
            continue
        temp = reading.get("current_c")
        if not isinstance(temp, (int, float)):
            continue

        label = reading.get("label") or "sensor"
        high_c = reading.get("high_c")
        critical_c = reading.get("critical_c")

        if isinstance(critical_c, (int, float)) and temp >= critical_c:
            issues.append(
                Issue(
                    title=f"Critical temperature: {label}",
                    severity="high",
                    confidence=0.9,
                    causes=[
                        f"Sensor {label} reached {temp:.1f} °C (critical threshold: {critical_c:.1f} °C)",
                        "Cooling system may be failing or obstructed under heavy load",
                    ],
                    explanation=(
                        f"Sensor {label} reports {temp:.1f} °C "
                        f"(critical threshold: {critical_c:.1f} °C)."
                    ),
                )
            )
        elif isinstance(high_c, (int, float)) and temp >= high_c:
            issues.append(
                Issue(
                    title=f"High temperature: {label}",
                    severity="medium",
                    confidence=0.82,
                    causes=[
                        f"Sensor {label} reached {temp:.1f} °C (high threshold: {high_c:.1f} °C)",
                        "Cooling or airflow may be insufficient under sustained workload",
                    ],
                    explanation=(
                        f"Sensor {label} reports {temp:.1f} °C "
                        f"(high threshold: {high_c:.1f} °C)."
                    ),
                )
            )
        elif temp >= CPU_TEMPERATURE_WARNING_C:
            issues.append(
                Issue(
                    title=f"High temperature: {label}",
                    severity="high",
                    confidence=0.8,
                    causes=[
                        f"Sensor {label} reached {temp:.1f} °C (default threshold: {CPU_TEMPERATURE_WARNING_C:.1f} °C)",
                        "Cooling may be inadequate or system is under sustained load",
                    ],
                    explanation=(
                        f"Sensor {label} reports {temp:.1f} °C "
                        f"(default threshold: {CPU_TEMPERATURE_WARNING_C:.1f} °C)."
                    ),
                )
            )


def _check_events(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    events = snapshot.events if isinstance(snapshot.events, dict) else {}
    groups = events.get("groups", [])
    if not isinstance(groups, list):
        return

    for event in groups:
        if not isinstance(event, dict):
            continue
        count = event.get("count") or 0
        if isinstance(count, (int, float)) and count >= REPEATED_EVENT_COUNT:
            provider = event.get("provider") or "Unknown"
            event_id = event.get("event_id")
            level = event.get("level") or "Error"
            issues.append(
                Issue(
                    title=f"Repeated Windows event: {provider} (ID {event_id})",
                    severity="medium",
                    confidence=0.8,
                    causes=[
                        f"Provider {provider} logged event ID {event_id} {count} times",
                        "A Windows service, driver, or component may be failing repeatedly",
                    ],
                    explanation=(
                        f"{level} event from {provider} (ID {event_id}) occurred {count} times. "
                        "Review Windows Event Viewer for full details."
                    ),
                )
            )


def _check_disk_health(snapshot: SystemSnapshot, issues: list[Issue]) -> None:
    system = snapshot.system if isinstance(snapshot.system, dict) else {}
    smart = system.get("smart", {}) if isinstance(system.get("smart"), dict) else {}
    if not smart.get("available"):
        return

    for disk in smart.get("health_issues", []):
        if not isinstance(disk, dict):
            continue
        name = disk.get("friendly_name") or "Unknown"
        device_id = disk.get("device_id") or "Unknown"
        health_status = disk.get("health_status")
        op_status = disk.get("operational_status")
        issues.append(
            Issue(
                title=f"Disk health warning: {name}",
                severity="high",
                confidence=0.9,
                causes=[
                    f"Disk {device_id} ({name}) reported health={health_status}, status={op_status}",
                    "Physical drive may be degrading or experiencing hardware faults",
                ],
                explanation=(
                    f"Disk {device_id} ({name}) reports health={health_status}, "
                    f"operational_status={op_status}."
                ),
                fix_id="run_disk_check",
            )
        )

    for counter in smart.get("reliability_counters", []):
        if not isinstance(counter, dict):
            continue
        device_id = counter.get("device_id") or "Unknown"
        read_errors = counter.get("read_errors_total") or 0
        write_errors = counter.get("write_errors_total") or 0
        temp = counter.get("temperature_c")

        if read_errors > DISK_ERROR_THRESHOLD or write_errors > DISK_ERROR_THRESHOLD:
            issues.append(
                Issue(
                    title=f"Disk I/O errors: {device_id}",
                    severity="high",
                    confidence=0.85,
                    causes=[
                        f"Reliability counters show {read_errors} read errors and {write_errors} write errors",
                        "Drive media, cable/controller connection, or firmware may have issues",
                    ],
                    explanation=(
                        f"Disk {device_id} reports {read_errors} read errors and "
                        f"{write_errors} write errors."
                    ),
                    fix_id="run_disk_check",
                )
            )

        if isinstance(temp, (int, float)) and temp >= DISK_TEMPERATURE_WARNING_C:
            issues.append(
                Issue(
                    title=f"Disk temperature high: {device_id}",
                    severity="medium",
                    confidence=0.75,
                    causes=[
                        f"Drive temperature reached {temp:.1f} °C (threshold: {DISK_TEMPERATURE_WARNING_C:.0f} °C)",
                        "Drive bay airflow or cooling may be insufficient",
                    ],
                    explanation=(
                        f"Disk {device_id} reports {temp:.1f} °C "
                        f"(threshold: {DISK_TEMPERATURE_WARNING_C:.0f} °C)."
                    ),
                )
            )