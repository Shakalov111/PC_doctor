"""Report building and export (Markdown, HTML, plain text).

Builds a human-readable diagnostic report from a SystemSnapshot and a
list of Issues. Supports export to Markdown, HTML, or plain text for
sharing with a technician or including in coursework.
"""

from __future__ import annotations

from html import escape as html_escape
from typing import Any

from pcdoctor.analysis.models import Issue, SystemSnapshot


def build_report(snapshot: SystemSnapshot, issues: list[Issue]) -> str:
    """Build a plain-text diagnostic report."""
    lines: list[str] = []
    lines.append("=" * 60)
    lines.append("PCDoctor - System Diagnostic Report")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"Collected at: {snapshot.collected_at}")
    lines.append("")

    platform = snapshot.platform
    if platform:
        lines.append("--- Python Runtime ---")
        lines.append(f"  Implementation: {platform.get('python_implementation', 'Unknown')}")
        lines.append(f"  Version: {platform.get('python_version', 'Unknown')}")
        lines.append(f"  Executable: {platform.get('python_executable', 'Unknown')}")
        lines.append(f"  OS Platform: {platform.get('operating_system_platform', 'Unknown')}")
        lines.append("")

    system = snapshot.system
    if system:
        lines.append("--- Operating System ---")
        lines.append(f"  OS: {system.get('os', 'Unknown')} {system.get('os_release', '')}")
        lines.append(f"  Machine: {system.get('machine', 'Unknown')}")
        lines.append(f"  Uptime: {system.get('uptime_hours', 'Unknown')} hours")
        lines.append("")

    cpu = snapshot.cpu
    if cpu:
        lines.append("--- CPU ---")
        lines.append(f"  Logical cores: {cpu.get('logical_cores', 'Unknown')}")
        lines.append(f"  Physical cores: {cpu.get('physical_cores', 'Unknown')}")
        lines.append(f"  Usage: {cpu.get('usage_percent', 'Unknown')}%")
        lines.append(f"  Frequency: {cpu.get('frequency_mhz', 'Unknown')} MHz")
        lines.append("")

    memory = snapshot.memory
    if memory:
        lines.append("--- Memory ---")
        lines.append(f"  Total: {memory.get('total_mb', 'Unknown')} MB")
        lines.append(f"  Available: {memory.get('available_mb', 'Unknown')} MB")
        lines.append(f"  Used: {memory.get('used_percent', 'Unknown')}%")
        lines.append(f"  Swap: {memory.get('swap_percent', 'Unknown')}%")
        lines.append("")

    if snapshot.disks:
        lines.append("--- Disks ---")
        for disk in snapshot.disks:
            lines.append(
                f"  {disk.get('mountpoint', '?')}: "
                f"{disk.get('used_percent', '?')}% used, "
                f"{disk.get('free_gb', '?')} GB free "
                f"({disk.get('filesystem', '?')})"
            )
        lines.append("")

    sensors = snapshot.sensors
    if sensors and sensors.get("readings"):
        lines.append("--- Temperature Sensors ---")
        for reading in sensors["readings"]:
            lines.append(
                f"  {reading.get('label', 'Unknown')}: "
                f"{reading.get('current_c', 'Unknown')} °C"
            )
        lines.append("")

    network = snapshot.network
    if network and network.get("available"):
        lines.append("--- Network ---")
        lines.append(f"  Sent: {network.get('bytes_sent_mb', 'Unknown')} MB")
        lines.append(f"  Received: {network.get('bytes_received_mb', 'Unknown')} MB")
        lines.append("")

    events = snapshot.events
    if events and events.get("available"):
        lines.append("--- Windows Event Log ---")
        for group in events.get("groups", []):
            lines.append(
                f"  {group.get('provider', 'Unknown')} "
                f"(ID {group.get('event_id', 'Unknown')}): "
                f"{group.get('count', 0)} occurrences"
            )
        lines.append("")

    if snapshot.collector_errors:
        lines.append("--- Collector Errors ---")
        for name, error in snapshot.collector_errors.items():
            lines.append(f"  {name}: {error}")
        lines.append("")

    lines.append("--- Detected Issues ---")
    if issues:
        for issue in issues:
            lines.append(f"  [{issue.severity.upper()}] {issue.title}")
            lines.append(f"    Confidence: {issue.confidence:.0%}")
            lines.append(f"    Source: {issue.source}")
            if issue.causes:
                lines.append(f"    Causes: {'; '.join(issue.causes)}")
            lines.append(f"    Explanation: {issue.explanation}")
            if issue.fix_id:
                lines.append(f"    Suggested fix: {issue.fix_id}")
            lines.append("")
    else:
        lines.append("  No issues detected.")
        lines.append("")

    lines.append("=" * 60)
    lines.append("End of report")
    lines.append("=" * 60)
    return "\n".join(lines)


def build_markdown(snapshot: SystemSnapshot, issues: list[Issue]) -> str:
    """Build a Markdown diagnostic report."""
    lines: list[str] = []
    lines.append("# PCDoctor - System Diagnostic Report")
    lines.append("")
    lines.append(f"**Collected at:** {snapshot.collected_at}")
    lines.append("")

    platform = snapshot.platform
    if platform:
        lines.append("## Python Runtime")
        lines.append(f"- **Implementation:** {platform.get('python_implementation', 'Unknown')}")
        lines.append(f"- **Version:** {platform.get('python_version', 'Unknown')}")
        lines.append(f"- **Executable:** {platform.get('python_executable', 'Unknown')}")
        lines.append(f"- **OS Platform:** {platform.get('operating_system_platform', 'Unknown')}")
        lines.append("")

    system = snapshot.system
    if system:
        lines.append("## Operating System")
        lines.append(f"- **OS:** {system.get('os', 'Unknown')} {system.get('os_release', '')}")
        lines.append(f"- **Machine:** {system.get('machine', 'Unknown')}")
        lines.append(f"- **Uptime:** {system.get('uptime_hours', 'Unknown')} hours")
        lines.append("")

    cpu = snapshot.cpu
    if cpu:
        lines.append("## CPU")
        lines.append(f"- **Logical cores:** {cpu.get('logical_cores', 'Unknown')}")
        lines.append(f"- **Physical cores:** {cpu.get('physical_cores', 'Unknown')}")
        lines.append(f"- **Usage:** {cpu.get('usage_percent', 'Unknown')}%")
        lines.append(f"- **Frequency:** {cpu.get('frequency_mhz', 'Unknown')} MHz")
        lines.append("")

    memory = snapshot.memory
    if memory:
        lines.append("## Memory")
        lines.append(f"- **Total:** {memory.get('total_mb', 'Unknown')} MB")
        lines.append(f"- **Available:** {memory.get('available_mb', 'Unknown')} MB")
        lines.append(f"- **Used:** {memory.get('used_percent', 'Unknown')}%")
        lines.append(f"- **Swap:** {memory.get('swap_percent', 'Unknown')}%")
        lines.append("")

    if snapshot.disks:
        lines.append("## Disks")
        lines.append("| Mountpoint | Filesystem | Used % | Free GB |")
        lines.append("|------------|------------|--------|---------|")
        for disk in snapshot.disks:
            lines.append(
                f"| {disk.get('mountpoint', '?')} | "
                f"{disk.get('filesystem', '?')} | "
                f"{disk.get('used_percent', '?')} | "
                f"{disk.get('free_gb', '?')} |"
            )
        lines.append("")

    if sensors := snapshot.sensors:
        if readings := sensors.get("readings"):
            lines.append("## Temperature Sensors")
            lines.append("| Sensor | Temperature (°C) |")
            lines.append("|--------|------------------|")
            for reading in readings:
                lines.append(
                    f"| {reading.get('label', 'Unknown')} | "
                    f"{reading.get('current_c', 'Unknown')} |"
                )
            lines.append("")

    network = snapshot.network
    if network and network.get("available"):
        lines.append("## Network")
        lines.append(f"- **Sent:** {network.get('bytes_sent_mb', 'Unknown')} MB")
        lines.append(f"- **Received:** {network.get('bytes_received_mb', 'Unknown')} MB")
        lines.append("")

    events = snapshot.events
    if events and events.get("available"):
        lines.append("## Windows Event Log")
        for group in events.get("groups", []):
            lines.append(
                f"- **{group.get('provider', 'Unknown')}** "
                f"(ID {group.get('event_id', 'Unknown')}): "
                f"{group.get('count', 0)} occurrences"
            )
        lines.append("")

    if snapshot.collector_errors:
        lines.append("## Collector Errors")
        for name, error in snapshot.collector_errors.items():
            lines.append(f"- **{name}:** {error}")
        lines.append("")

    lines.append("## Detected Issues")
    if issues:
        lines.append("| Severity | Issue | Confidence | Source | Fix |")
        lines.append("|----------|-------|------------|--------|-----|")
        for issue in issues:
            fix = issue.fix_id or "-"
            lines.append(
                f"| {issue.severity} | {issue.title} | "
                f"{issue.confidence:.0%} | {issue.source} | {fix} |"
            )
        lines.append("")
        lines.append("### Issue Details")
        for issue in issues:
            lines.append(f"#### {issue.title}")
            lines.append(f"- **Confidence:** {issue.confidence:.0%}")
            lines.append(f"- **Source:** {issue.source}")
            if issue.causes:
                lines.append(f"- **Causes:** {'; '.join(issue.causes)}")
            lines.append(f"- **Explanation:** {issue.explanation}")
            if issue.fix_id:
                lines.append(f"- **Suggested fix:** {issue.fix_id}")
            lines.append("")
    else:
        lines.append("No issues detected.")
        lines.append("")

    return "\n".join(lines)


def build_html(snapshot: SystemSnapshot, issues: list[Issue]) -> str:
    """Build an HTML diagnostic report."""
    lines: list[str] = []
    lines.append("<!DOCTYPE html>")
    lines.append("<html lang='en'>")
    lines.append("<head><meta charset='utf-8'><title>PCDoctor Diagnostic Report</title>")
    lines.append("<style>")
    lines.append("body { font-family: Segoe UI, sans-serif; margin: 2em; }")
    lines.append("h1 { color: #0078d4; }")
    lines.append("h2 { color: #0078d4; border-bottom: 1px solid #ccc; }")
    lines.append("table { border-collapse: collapse; width: 100%; margin: 1em 0; }")
    lines.append("th, td { border: 1px solid #ddd; padding: 0.5em; text-align: left; }")
    lines.append("th { background: #f4f4f4; }")
    lines.append(".high { color: #d13212; font-weight: bold; }")
    lines.append(".medium { color: #ff8c00; font-weight: bold; }")
    lines.append(".low { color: #107c10; font-weight: bold; }")
    lines.append("</style></head>")
    lines.append("<body>")
    lines.append("<h1>PCDoctor - System Diagnostic Report</h1>")
    lines.append(f"<p><strong>Collected at:</strong> {html_escape(snapshot.collected_at)}</p>")

    platform = snapshot.platform
    if platform:
        lines.append("<h2>Python Runtime</h2>")
        lines.append("<ul>")
        lines.append(f"<li><strong>Implementation:</strong> {html_escape(str(platform.get('python_implementation', 'Unknown')))}</li>")
        lines.append(f"<li><strong>Version:</strong> {html_escape(str(platform.get('python_version', 'Unknown')))}</li>")
        lines.append(f"<li><strong>Executable:</strong> {html_escape(str(platform.get('python_executable', 'Unknown')))}</li>")
        lines.append(f"<li><strong>OS Platform:</strong> {html_escape(str(platform.get('operating_system_platform', 'Unknown')))}</li>")
        lines.append("</ul>")

    system = snapshot.system
    if system:
        lines.append("<h2>Operating System</h2>")
        lines.append("<ul>")
        lines.append(f"<li><strong>OS:</strong> {html_escape(str(system.get('os', 'Unknown')))} {html_escape(str(system.get('os_release', '')))}</li>")
        lines.append(f"<li><strong>Machine:</strong> {html_escape(str(system.get('machine', 'Unknown')))}</li>")
        lines.append(f"<li><strong>Uptime:</strong> {system.get('uptime_hours', 'Unknown')} hours</li>")
        lines.append("</ul>")

    cpu = snapshot.cpu
    if cpu:
        lines.append("<h2>CPU</h2>")
        lines.append("<ul>")
        lines.append(f"<li><strong>Logical cores:</strong> {cpu.get('logical_cores', 'Unknown')}</li>")
        lines.append(f"<li><strong>Physical cores:</strong> {cpu.get('physical_cores', 'Unknown')}</li>")
        lines.append(f"<li><strong>Usage:</strong> {cpu.get('usage_percent', 'Unknown')}%</li>")
        lines.append(f"<li><strong>Frequency:</strong> {cpu.get('frequency_mhz', 'Unknown')} MHz</li>")
        lines.append("</ul>")

    memory = snapshot.memory
    if memory:
        lines.append("<h2>Memory</h2>")
        lines.append("<ul>")
        lines.append(f"<li><strong>Total:</strong> {memory.get('total_mb', 'Unknown')} MB</li>")
        lines.append(f"<li><strong>Available:</strong> {memory.get('available_mb', 'Unknown')} MB</li>")
        lines.append(f"<li><strong>Used:</strong> {memory.get('used_percent', 'Unknown')}%</li>")
        lines.append(f"<li><strong>Swap:</strong> {memory.get('swap_percent', 'Unknown')}%</li>")
        lines.append("</ul>")

    if snapshot.disks:
        lines.append("<h2>Disks</h2>")
        lines.append("<table><tr><th>Mountpoint</th><th>Filesystem</th><th>Used %</th><th>Free GB</th></tr>")
        for disk in snapshot.disks:
            lines.append(
                f"<tr><td>{html_escape(str(disk.get('mountpoint', '?')))}</td>"
                f"<td>{html_escape(str(disk.get('filesystem', '?')))}</td>"
                f"<td>{disk.get('used_percent', '?')}</td>"
                f"<td>{disk.get('free_gb', '?')}</td></tr>"
            )
        lines.append("</table>")

    lines.append("<h2>Detected Issues</h2>")
    if issues:
        lines.append("<table><tr><th>Severity</th><th>Issue</th><th>Confidence</th><th>Source</th><th>Fix</th></tr>")
        for issue in issues:
            sev_class = issue.severity
            fix = issue.fix_id or "-"
            lines.append(
                f"<tr><td class='{sev_class}'>{html_escape(issue.severity)}</td>"
                f"<td>{html_escape(issue.title)}</td>"
                f"<td>{issue.confidence:.0%}</td>"
                f"<td>{html_escape(issue.source)}</td>"
                f"<td>{html_escape(fix)}</td></tr>"
            )
        lines.append("</table>")
        lines.append("<h3>Issue Details</h3>")
        for issue in issues:
            lines.append(f"<h4>{html_escape(issue.title)}</h4>")
            lines.append("<ul>")
            lines.append(f"<li><strong>Confidence:</strong> {issue.confidence:.0%}</li>")
            lines.append(f"<li><strong>Source:</strong> {html_escape(issue.source)}</li>")
            if issue.causes:
                lines.append(f"<li><strong>Causes:</strong> {'; '.join(html_escape(c) for c in issue.causes)}</li>")
            lines.append(f"<li><strong>Explanation:</strong> {html_escape(issue.explanation)}</li>")
            if issue.fix_id:
                lines.append(f"<li><strong>Suggested fix:</strong> {html_escape(issue.fix_id)}</li>")
            lines.append("</ul>")
    else:
        lines.append("<p>No issues detected.</p>")

    lines.append("</body></html>")
    return "\n".join(lines)


def export_report(
    snapshot: SystemSnapshot,
    issues: list[Issue],
    format: str = "markdown",
) -> str:
    """Export a diagnostic report in the given format.

    Supported formats: ``markdown``, ``html``, ``text``.
    """
    format = format.lower()
    if format == "markdown":
        return build_markdown(snapshot, issues)
    if format == "html":
        return build_html(snapshot, issues)
    if format == "text":
        return build_report(snapshot, issues)
    raise ValueError(f"Unsupported export format: {format}")