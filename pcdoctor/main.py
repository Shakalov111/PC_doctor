from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import psutil
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from pcdoctor.analysis.models import SystemSnapshot
from pcdoctor.analysis.rules import analyze
from pcdoctor.collectors.cpu import CPUCollector
from pcdoctor.collectors.disks import DiskCollector
from pcdoctor.collectors.logs import WindowsEventLogCollector
from pcdoctor.collectors.memory import MemoryCollector
from pcdoctor.collectors.network import NetworkCollector
from pcdoctor.collectors.python import PythonCollector
from pcdoctor.collectors.sensors import SensorsCollector
from pcdoctor.collectors.smart import SMARTCollector
from pcdoctor.collectors.system import SystemCollector

console = Console()


def collect_snapshot(include_logs: bool = True, top_processes: int = 10) -> SystemSnapshot:
    """Run each collector independently; one failure must not stop diagnostics."""
    snapshot = SystemSnapshot(collected_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    collectors = [
        CPUCollector(), MemoryCollector(), DiskCollector(), NetworkCollector(),
        SensorsCollector(), SystemCollector(), PythonCollector(), SMARTCollector(),
    ]
    if include_logs:
        collectors.append(WindowsEventLogCollector())

    for collector in collectors:
        try:
            data = collector.collect()
            if collector.name == "cpu":
                snapshot.cpu = data
            elif collector.name == "memory":
                data["top_processes"] = data.get("top_processes", [])[:top_processes]
                snapshot.memory = data
            elif collector.name == "disks":
                snapshot.disks = data.get("partitions", [])
                snapshot.system["disk_io"] = data.get("io_counters")
            elif collector.name == "network":
                snapshot.network = data
            elif collector.name == "sensors":
                snapshot.sensors = data
            elif collector.name == "system":
                snapshot.system.update(data)
            elif collector.name == "platform":
                snapshot.platform = data
            elif collector.name == "smart":
                snapshot.system["smart"] = data
            elif collector.name == "events":
                snapshot.events = data
        except Exception as exc:  # Keep the rest of the snapshot usable.
            snapshot.collector_errors[collector.name] = f"{type(exc).__name__}: {exc}"

    return snapshot


def render_report(snapshot: SystemSnapshot, issues) -> None:
    console.print()
    console.print(Panel.fit(
        "[bold cyan]PCDoctor[/bold cyan] [white]— system diagnostics[/white]\n"
        f"[dim]Collected: {snapshot.collected_at}[/dim]",
        border_style="cyan",
    ))

    system = snapshot.system
    console.print(f"[bold]Operating system:[/bold] {system.get('os', 'Unavailable')} "
                  f"{system.get('os_release', '')} ({system.get('machine', 'unknown')})")
    console.print(f"[bold]Uptime:[/bold] {system.get('uptime_hours', 'Unavailable')} hours")

    cpu = snapshot.cpu
    table = Table(title="CPU", box=box.SIMPLE)
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Average load", _fmt(cpu.get("usage_percent"), "%"))
    table.add_row("Logical cores", str(cpu.get("logical_cores", "Unavailable")))
    table.add_row("Physical cores", str(cpu.get("physical_cores", "Unavailable")))
    table.add_row("Frequency", _fmt(cpu.get("frequency_mhz"), " MHz"))
    console.print(table)

    memory = snapshot.memory
    table = Table(title="Memory", box=box.SIMPLE)
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("RAM used", _fmt(memory.get("used_percent"), "%"))
    table.add_row("Available", _fmt(memory.get("available_mb"), " MB"))
    table.add_row("Total", _fmt(memory.get("total_mb"), " MB"))
    table.add_row("Swap used", _fmt(memory.get("swap_percent"), "%"))
    console.print(table)

    disk_table = Table(title="Disks", box=box.SIMPLE)
    for heading in ("Drive", "Filesystem", "Used", "Free"):
        disk_table.add_column(heading)
    if snapshot.disks:
        for disk in snapshot.disks:
            disk_table.add_row(
                str(disk.get("mountpoint", "?")),
                str(disk.get("filesystem", "?")),
                _fmt(disk.get("used_percent"), "%"),
                _fmt(disk.get("free_gb"), " GB"),
            )
    else:
        disk_table.add_row("Unavailable", "-", "-", "-")
    console.print(disk_table)

    if snapshot.memory.get("top_processes"):
        process_table = Table(title="Top processes by RAM", box=box.SIMPLE)
        process_table.add_column("PID", justify="right")
        process_table.add_column("Process")
        process_table.add_column("RAM (MB)", justify="right")
        for proc in snapshot.memory["top_processes"]:
            process_table.add_row(str(proc["pid"]), proc["name"], str(proc["memory_mb"]))
        console.print(process_table)

    if snapshot.sensors.get("available"):
        sensor_table = Table(title="Temperature sensors", box=box.SIMPLE)
        sensor_table.add_column("Sensor")
        sensor_table.add_column("Temperature", justify="right")
        for sensor in snapshot.sensors["readings"]:
            sensor_table.add_row(sensor["label"], _fmt(sensor["current_c"], " °C"))
        console.print(sensor_table)
    else:
        console.print("[dim]Temperature sensors: unavailable or unsupported[/dim]")

    if snapshot.network.get("available"):
        console.print(
            "[bold]Network:[/bold] "
            f"sent {snapshot.network.get('bytes_sent_mb')} MB, "
            f"received {snapshot.network.get('bytes_received_mb')} MB"
        )

    console.print()
    if issues:
        issue_table = Table(title=f"Detected problems ({len(issues)})", box=box.ROUNDED)
        issue_table.add_column("Severity")
        issue_table.add_column("Problem")
        issue_table.add_column("Confidence", justify="right")
        issue_table.add_column("Explanation")
        for issue in issues:
            color = {"high": "red", "medium": "yellow", "low": "green"}.get(issue.severity, "white")
            issue_table.add_row(
                f"[{color}]{issue.severity.upper()}[/{color}]",
                issue.title,
                f"{issue.confidence:.0%}",
                issue.explanation,
            )
        console.print(issue_table)
    else:
        console.print(Panel("[green]No issues detected by the current rules.[/green]",
                            title="Diagnostics result", border_style="green"))

    if snapshot.events.get("available"):
        total = sum(group.get("count", 0) for group in snapshot.events.get("groups", []))
        console.print(f"[bold]Windows Event Log:[/bold] {total} Error/Critical events grouped in the last 24 hours")
    elif snapshot.events.get("reason"):
        console.print(f"[dim]Windows Event Log: {snapshot.events['reason']}[/dim]")

    if snapshot.collector_errors:
        error_table = Table(title="Collectors with errors", box=box.SIMPLE)
        error_table.add_column("Collector")
        error_table.add_column("Error")
        for name, error in snapshot.collector_errors.items():
            error_table.add_row(name, error)
        console.print(error_table)

    console.print("\n[dim]PCDoctor MVP performs read-only diagnostics. No system changes are made.[/dim]")


def _fmt(value, suffix: str) -> str:
    return "Unavailable" if value is None else f"{value}{suffix}"


def main() -> None:
    parser = argparse.ArgumentParser(description="PCDoctor - local computer diagnostics")
    parser.add_argument("--json", action="store_true", help="Print snapshot and issues as JSON")
    parser.add_argument("--no-logs", action="store_true", help="Skip Windows Event Log collection")
    parser.add_argument("--top-processes", type=int, default=10, help="Number of RAM-heavy processes to show (0-10)")
    parser.add_argument("--export", choices=["markdown", "html", "text"], help="Export report to format")
    parser.add_argument("--export-path", type=str, help="Path to write the exported report")
    parser.add_argument("--ai", action="store_true", help="Enable AI analysis (requires API key)")
    parser.add_argument("--fix", type=str, help="Execute a fix by fix_id (requires confirmation)")
    parser.add_argument("--fix-param", type=str, action="append", nargs=2, metavar=("KEY", "VALUE"),
                        help="Parameter for the fix (key value)")
    args = parser.parse_args()

    if not 0 <= args.top_processes <= 10:
        parser.error("--top-processes must be between 0 and 10")

    console.print("[cyan]Collecting system information...[/cyan]")
    snapshot = collect_snapshot(include_logs=not args.no_logs, top_processes=args.top_processes)
    issues = analyze(snapshot)

    # Save diagnostic to storage
    try:
        from pcdoctor.storage import save_diagnostic
        save_diagnostic(snapshot, issues)
    except Exception:
        pass  # Storage errors should not block diagnostics

    if args.json:
        print(json.dumps({
            "snapshot": snapshot.to_dict(),
            "issues": [issue.to_dict() for issue in issues],
        }, indent=2, ensure_ascii=False))
    else:
        render_report(snapshot, issues)

    # AI analysis
    ai_issues: list = []
    if args.ai:
        try:
            from pcdoctor.config import load_config
            from pcdoctor.analysis.ai import analyze_with_ai
            from pcdoctor.privacy import prepare_for_cloud

            config = load_config()
            config.ai_enabled = True
            report = prepare_for_cloud(snapshot.to_dict())
            ai_result = analyze_with_ai(config, report)
            if ai_result.available:
                ai_issues = ai_result.issues
                if ai_result.error:
                    console.print(f"[yellow]AI warning: {ai_result.error}[/yellow]")
            else:
                console.print(f"[yellow]AI unavailable: {ai_result.error}[/yellow]")
        except ImportError:
            console.print("[yellow]AI module not available[/yellow]")

    # Merge AI issues with rules issues (avoid duplicates by title)
    all_issues = list(issues)
    for ai_issue in ai_issues:
        if not any(i.title == ai_issue.title for i in all_issues):
            all_issues.append(ai_issue)

    if ai_issues:
        console.print()
        ai_table = Table(title=f"AI-detected problems ({len(ai_issues)})", box=box.ROUNDED)
        ai_table.add_column("Severity")
        ai_table.add_column("Problem")
        ai_table.add_column("Confidence", justify="right")
        ai_table.add_column("Explanation")
        for issue in ai_issues:
            color = {"high": "red", "medium": "yellow", "low": "green"}.get(issue.severity, "white")
            ai_table.add_row(
                f"[{color}]{issue.severity.upper()}[/{color}]",
                issue.title,
                f"{issue.confidence:.0%}",
                issue.explanation,
            )
        console.print(ai_table)

    # Export report
    if args.export:
        try:
            from pcdoctor.report import export_report
            report_text = export_report(snapshot, all_issues, format=args.export)
            if args.export_path:
                from pathlib import Path
                Path(args.export_path).write_text(report_text, encoding="utf-8")
                console.print(f"[green]Report exported to {args.export_path}[/green]")
            else:
                console.print()
                console.print(report_text)
        except Exception as exc:
            console.print(f"[red]Export failed: {exc}[/red]")

    # Execute fix
    if args.fix:
        try:
            from pcdoctor.config import load_config
            from pcdoctor.fixes.executor import FixExecutor

            config = load_config()
            executor = FixExecutor(config, auto_confirm=False)
            params = dict(args.fix_param) if args.fix_param else {}
            record = executor.execute(args.fix, **params)
            if record.success:
                console.print(f"[green]Fix '{args.fix}' completed: {record.result}[/green]")
            else:
                console.print(f"[red]Fix '{args.fix}' failed: {record.error or record.result}[/red]")
        except Exception as exc:
            console.print(f"[red]Fix execution failed: {exc}[/red]")


if __name__ == "__main__":
    main()
