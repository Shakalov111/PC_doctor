"""PCDoctor graphical user interface.

Built with customtkinter as specified in the architecture document.
Diagnostics run in a background thread so the window never freezes.
"""

from __future__ import annotations

import tkinter
import tkinter.messagebox
from threading import Thread
from typing import Any

import customtkinter as ctk

from pcdoctor.analysis.ai import analyze_with_ai
from pcdoctor.analysis.models import SystemSnapshot
from pcdoctor.analysis.rules import analyze
from pcdoctor.main import collect_snapshot
from pcdoctor.config import AppConfig, delete_api_key, get_api_key, load_config, save_config, set_api_key
from pcdoctor.fixes.executor import FixExecutor
from pcdoctor.fixes.registry import list_fixes
from pcdoctor.privacy import prepare_for_cloud
from pcdoctor.report import export_report
from pcdoctor.storage import get_recent_actions, get_recent_diagnostics, save_action, save_diagnostic


class PCDoctorGUI(ctk.CTk):
    """Main PCDoctor application window."""

    def __init__(self) -> None:
        super().__init__()

        self.title("PCDoctor - AI-assisted computer diagnostics")
        self.geometry("1100x700")
        self.minsize(900, 600)

        self.config: AppConfig = load_config()
        self.snapshot: SystemSnapshot | None = None
        self.issues: list[Any] = []
        self.ai_issues: list[Any] = []
        self.executor = FixExecutor(self.config, auto_confirm=False)

        self._setup_ui()
        self._load_settings()

    def _setup_ui(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(6, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar, text="PCDoctor", font=ctk.CTkFont(size=24, weight="bold")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(25, 10))

        self.btn_dashboard = ctk.CTkButton(
            self.sidebar, text="Dashboard", command=self._show_dashboard
        )
        self.btn_dashboard.grid(row=1, column=0, padx=20, pady=10)

        self.btn_diagnostics = ctk.CTkButton(
            self.sidebar, text="Run Diagnostics", command=self._show_diagnostics
        )
        self.btn_diagnostics.grid(row=2, column=0, padx=20, pady=10)

        self.btn_issues = ctk.CTkButton(
            self.sidebar, text="Issues & Fixes", command=self._show_issues
        )
        self.btn_issues.grid(row=3, column=0, padx=20, pady=10)

        self.btn_history = ctk.CTkButton(
            self.sidebar, text="History", command=self._show_history
        )
        self.btn_history.grid(row=4, column=0, padx=20, pady=10)

        self.btn_settings = ctk.CTkButton(
            self.sidebar, text="Settings", command=self._show_settings
        )
        self.btn_settings.grid(row=5, column=0, padx=20, pady=10)

        self.appearance_mode_menu = ctk.CTkOptionMenu(
            self.sidebar,
            values=["System", "Light", "Dark"],
            command=self._change_appearance_mode,
        )
        self.appearance_mode_menu.grid(row=7, column=0, padx=20, pady=20)

        self.content = ctk.CTkFrame(self, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.pages: dict[str, ctk.CTkFrame] = {}

        self._create_dashboard_page()
        self._create_diagnostics_page()
        self._create_issues_page()
        self._create_history_page()
        self._create_settings_page()

        self._switch_page("dashboard")

    def _switch_page(self, name: str) -> None:
        """Raise the named page to the top."""
        for page in self.pages.values():
            page.grid_remove()
        self.pages[name].grid(row=0, column=0, sticky="nsew")

    def _create_dashboard_page(self) -> None:
        page = ctk.CTkFrame(self.content)
        page.grid_columnconfigure(0, weight=1)

        label = ctk.CTkLabel(
            page, text="Dashboard", font=ctk.CTkFont(size=28, weight="bold")
        )
        label.grid(row=0, column=0, padx=40, pady=(40, 20), sticky="w")

        self.dashboard_info = ctk.CTkTextbox(page, width=800, height=300)
        self.dashboard_info.grid(row=1, column=0, padx=40, pady=20, sticky="nsew")

        btn_refresh = ctk.CTkButton(
            page, text="Refresh System Info", command=self._refresh_dashboard
        )
        btn_refresh.grid(row=2, column=0, padx=40, pady=(0, 40), sticky="w")

        self.pages["dashboard"] = page

    def _create_diagnostics_page(self) -> None:
        page = ctk.CTkFrame(self.content)
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(3, weight=1)

        label = ctk.CTkLabel(
            page, text="Run Diagnostics", font=ctk.CTkFont(size=28, weight="bold")
        )
        label.grid(row=0, column=0, padx=40, pady=(40, 20), sticky="w")

        controls = ctk.CTkFrame(page)
        controls.grid(row=1, column=0, padx=40, pady=10, sticky="ew")
        controls.grid_columnconfigure(3, weight=1)

        self.btn_run_diag = ctk.CTkButton(
            controls, text="Start Diagnostics", command=self._run_diagnostics_threaded
        )
        self.btn_run_diag.grid(row=0, column=0, padx=10, pady=10)

        self.switch_ai = ctk.CTkSwitch(
            controls, text="Enable AI analysis", command=self._toggle_ai
        )
        self.switch_ai.grid(row=0, column=1, padx=10, pady=10)

        self.btn_export = ctk.CTkButton(
            controls, text="Export Report", command=self._export_report
        )
        self.btn_export.grid(row=0, column=2, padx=10, pady=10)

        self.progress = ctk.CTkProgressBar(controls)
        self.progress.grid(row=0, column=3, padx=10, pady=10, sticky="ew")
        self.progress.set(0)

        self.diag_output = ctk.CTkTextbox(
            page, width=900, height=400, font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.diag_output.grid(row=3, column=0, padx=40, pady=20, sticky="nsew")

        self.pages["diagnostics"] = page

    def _create_issues_page(self) -> None:
        page = ctk.CTkFrame(self.content)
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        label = ctk.CTkLabel(
            page, text="Issues & Fixes", font=ctk.CTkFont(size=28, weight="bold")
        )
        label.grid(row=0, column=0, padx=40, pady=(40, 20), sticky="w")

        self.issues_output = ctk.CTkTextbox(
            page, width=900, height=450, font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.issues_output.grid(row=1, column=0, padx=40, pady=20, sticky="nsew")

        self.pages["issues"] = page

    def _create_history_page(self) -> None:
        page = ctk.CTkFrame(self.content)
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        label = ctk.CTkLabel(
            page, text="History", font=ctk.CTkFont(size=28, weight="bold")
        )
        label.grid(row=0, column=0, padx=40, pady=(40, 20), sticky="w")

        self.history_output = ctk.CTkTextbox(
            page, width=900, height=500, font=ctk.CTkFont(family="Consolas", size=11)
        )
        self.history_output.grid(row=1, column=0, padx=40, pady=20, sticky="nsew")

        btn_refresh_hist = ctk.CTkButton(
            page, text="Refresh History", command=self._refresh_history
        )
        btn_refresh_hist.grid(row=2, column=0, padx=40, pady=(0, 40), sticky="w")

        self.pages["history"] = page

    def _create_settings_page(self) -> None:
        page = ctk.CTkFrame(self.content)
        page.grid_columnconfigure(1, weight=1)

        label = ctk.CTkLabel(
            page, text="Settings", font=ctk.CTkFont(size=28, weight="bold")
        )
        label.grid(row=0, column=0, columnspan=2, padx=40, pady=(40, 30), sticky="w")

        ctk.CTkLabel(page, text="AI API Key:").grid(row=1, column=0, padx=40, pady=10, sticky="w")
        self.entry_api_key = ctk.CTkEntry(page, width=300, show="*")
        self.entry_api_key.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        btn_save_key = ctk.CTkButton(page, text="Save Key", command=self._save_api_key, width=80)
        btn_save_key.grid(row=1, column=2, padx=10, pady=10)
        btn_delete_key = ctk.CTkButton(page, text="Delete Key", command=self._delete_api_key, width=80)
        btn_delete_key.grid(row=1, column=3, padx=10, pady=10)

        ctk.CTkLabel(page, text="AI Provider:").grid(row=2, column=0, padx=40, pady=10, sticky="w")
        self.entry_provider = ctk.CTkEntry(page, width=300)
        self.entry_provider.insert(0, self.config.ai_provider)
        self.entry_provider.grid(row=2, column=1, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(page, text="Base URL:").grid(row=3, column=0, padx=40, pady=10, sticky="w")
        self.entry_base_url = ctk.CTkEntry(page, width=400)
        self.entry_base_url.insert(0, self.config.ai_base_url)
        self.entry_base_url.grid(row=3, column=1, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(page, text="Model:").grid(row=4, column=0, padx=40, pady=10, sticky="w")
        self.entry_model = ctk.CTkEntry(page, width=300)
        self.entry_model.insert(0, self.config.ai_model)
        self.entry_model.grid(row=4, column=1, padx=10, pady=10, sticky="w")

        self.switch_confirm = ctk.CTkSwitch(
            page, text="Require confirmation before running fixes",
            command=self._toggle_confirmation
        )
        self.switch_confirm.grid(row=5, column=0, columnspan=2, padx=40, pady=20, sticky="w")
        self.switch_confirm.select() if self.config.require_confirmation else self.switch_confirm.deselect()

        self.switch_auto = ctk.CTkSwitch(
            page, text="Auto-execute low-risk fixes",
            command=self._toggle_auto_execute
        )
        self.switch_auto.grid(row=6, column=0, columnspan=2, padx=40, pady=10, sticky="w")
        self.switch_auto.select() if self.config.auto_execute_low_risk else self.switch_auto.deselect()

        btn_save_cfg = ctk.CTkButton(page, text="Save Settings", command=self._save_settings)
        btn_save_cfg.grid(row=7, column=0, padx=40, pady=30, sticky="w")

        self.pages["settings"] = page

    def _show_dashboard(self) -> None:
        self._switch_page("dashboard")
        self._refresh_dashboard()

    def _show_diagnostics(self) -> None:
        self._switch_page("diagnostics")

    def _show_issues(self) -> None:
        self._switch_page("issues")
        self._refresh_issues()

    def _show_history(self) -> None:
        self._switch_page("history")
        self._refresh_history()

    def _show_settings(self) -> None:
        self._switch_page("settings")

    def _change_appearance_mode(self, mode: str) -> None:
        ctk.set_appearance_mode(mode.lower())

    def _refresh_dashboard(self) -> None:
        if self.snapshot is None:
            self.dashboard_info.delete("0.0", "end")
            self.dashboard_info.insert(
                "0.0", "No diagnostic data yet. Run diagnostics from the sidebar."
            )
            return

        s = self.snapshot
        lines = [
            f"Collected at: {s.collected_at}",
            "",
            "=== Operating System ===",
            f"OS: {s.system.get('os', 'Unknown')} {s.system.get('os_release', '')}",
            f"Machine: {s.system.get('machine', 'Unknown')}",
            f"Uptime: {s.system.get('uptime_hours', 'Unknown')} hours",
            "",
            "=== Python Runtime ===",
            f"Implementation: {s.platform.get('python_implementation', 'Unknown')}",
            f"Version: {s.platform.get('python_version', 'Unknown')}",
            f"Executable: {s.platform.get('python_executable', 'Unknown')}",
            f"Platform: {s.platform.get('operating_system_platform', 'Unknown')}",
            "",
            "=== CPU ===",
            f"Logical cores: {s.cpu.get('logical_cores', 'Unknown')}",
            f"Physical cores: {s.cpu.get('physical_cores', 'Unknown')}",
            f"Usage: {s.cpu.get('usage_percent', 'Unknown')}%",
            f"Frequency: {s.cpu.get('frequency_mhz', 'Unknown')} MHz",
            "",
            "=== Memory ===",
            f"Total: {s.memory.get('total_mb', 'Unknown')} MB",
            f"Available: {s.memory.get('available_mb', 'Unknown')} MB",
            f"Used: {s.memory.get('used_percent', 'Unknown')}%",
            f"Swap: {s.memory.get('swap_percent', 'Unknown')}%",
            "",
            "=== Disks ===",
        ]
        for disk in s.disks:
            lines.append(
                f"  {disk.get('mountpoint', '?')}: {disk.get('used_percent', '?')}% used, "
                f"{disk.get('free_gb', '?')} GB free ({disk.get('filesystem', '?')})"
            )

        lines.append("")
        lines.append(f"Detected issues: {len(self.issues) + len(self.ai_issues)}")

        self.dashboard_info.delete("0.0", "end")
        self.dashboard_info.insert("0.0", "\n".join(lines))

    def _run_diagnostics_threaded(self) -> None:
        self.btn_run_diag.configure(state="disabled")
        self.progress.set(0)
        self.diag_output.delete("0.0", "end")
        self.diag_output.insert("0.0", "Collecting system information...\n")

        thread = Thread(target=self._run_diagnostics, daemon=True)
        thread.start()

    def _run_diagnostics(self) -> None:
        try:
            self.progress.set(0.2)
            self._append_diag("Collectors running...\n")

            snapshot = collect_snapshot(include_logs=True)
            self.snapshot = snapshot

            self.progress.set(0.4)
            self._append_diag("Running rules engine...\n")

            issues = analyze(snapshot)
            self.issues = issues

            ai_issues: list[Any] = []
            if self.config.ai_enabled:
                self._append_diag("Running AI analysis...\n")
                report = prepare_for_cloud(snapshot.to_dict())
                ai_result = analyze_with_ai(self.config, report)
                if ai_result.available:
                    ai_issues = ai_result.issues
                    if ai_result.error:
                        self._append_diag(f"AI warning: {ai_result.error}\n")
                else:
                    self._append_diag(f"AI unavailable: {ai_result.error}\n")
            self.ai_issues = ai_issues

            all_issues = list(issues)
            for ai_issue in ai_issues:
                if not any(i.title == ai_issue.title for i in all_issues):
                    all_issues.append(ai_issue)

            save_diagnostic(snapshot, self.issues)

            self.progress.set(1.0)

            self.after(0, self._display_diagnostics, snapshot, all_issues)

        except Exception as exc:
            self.after(0, self._append_diag, f"Error: {type(exc).__name__}: {exc}\n")
            self.after(0, lambda: self.btn_run_diag.configure(state="normal"))
            self.after(0, lambda: self.progress.set(0))

    def _append_diag(self, text: str) -> None:
        self.after(0, lambda: self._append_diag_ui(text))

    def _append_diag_ui(self, text: str) -> None:
        self.diag_output.insert("end", text)
        self.diag_output.see("end")

    def _display_diagnostics(self, snapshot: SystemSnapshot, all_issues: list[Any]) -> None:
        self.btn_run_diag.configure(state="normal")

        lines = [
            f"Diagnostics complete at {snapshot.collected_at}",
            f"Issues found: {len(all_issues)}",
            "",
        ]

        system = snapshot.system
        lines.append(f"OS: {system.get('os', 'Unknown')} {system.get('os_release', '')}")
        lines.append(f"Uptime: {system.get('uptime_hours', 'Unknown')} hours")
        lines.append("")

        cpu = snapshot.cpu
        lines.append(f"CPU usage: {cpu.get('usage_percent', 'Unknown')}%")
        lines.append("")

        memory = snapshot.memory
        lines.append(f"Memory used: {memory.get('used_percent', 'Unknown')}%")
        lines.append("")

        if snapshot.disks:
            lines.append("Disks:")
            for disk in snapshot.disks:
                lines.append(
                    f"  {disk.get('mountpoint', '?')}: {disk.get('used_percent', '?')}% used"
                )
        lines.append("")

        lines.append("=== Issues ===")
        if all_issues:
            for issue in all_issues:
                lines.append(f"[{issue.severity.upper()}] {issue.title}")
                lines.append(
                    f"  Confidence: {issue.confidence:.0%} | Source: {issue.source}"
                )
                if issue.explanation:
                    lines.append(f"  {issue.explanation}")
                if issue.fix_id:
                    lines.append(f"  Suggested fix: {issue.fix_id}")
                lines.append("")
        else:
            lines.append("No issues detected.")

        self.diag_output.delete("0.0", "end")
        self.diag_output.insert("0.0", "\n".join(lines))

    def _toggle_ai(self) -> None:
        self.config.ai_enabled = self.switch_ai.get()
        save_config(self.config)

    def _refresh_issues(self) -> None:
        if not self.issues and not self.ai_issues:
            self.issues_output.delete("0.0", "end")
            self.issues_output.insert(
                "0.0", "Run diagnostics first to see issues."
            )
            return

        lines = ["=== Detected Issues ===", ""]
        all_issues = list(self.issues)
        for ai_issue in self.ai_issues:
            if not any(i.title == ai_issue.title for i in all_issues):
                all_issues.append(ai_issue)

        if all_issues:
            for issue in all_issues:
                lines.append(f"[{issue.severity.upper()}] {issue.title}")
                lines.append(
                    f"  Confidence: {issue.confidence:.0%} | Source: {issue.source}"
                )
                if issue.causes:
                    lines.append(f"  Causes: {'; '.join(issue.causes)}")
                lines.append(f"  Explanation: {issue.explanation}")
                if issue.fix_id:
                    lines.append(f"  Suggested fix: {issue.fix_id}")
                lines.append("")
        else:
            lines.append("No issues detected.")

        self.issues_output.delete("0.0", "end")
        self.issues_output.insert("0.0", "\n".join(lines))

    def _refresh_history(self) -> None:
        lines = ["=== Diagnostic History ===", ""]
        try:
            diagnostics = get_recent_diagnostics(limit=10)
            for d in diagnostics:
                import json
                snap = json.loads(d["snapshot_json"])
                issues_list = json.loads(d["issues_json"])
                lines.append(f"Run at: {d['collected_at']}")
                lines.append(f"  Issues: {len(issues_list)}")
                lines.append("")
        except Exception as exc:
            lines.append(f"Error loading history: {exc}")

        lines.append("=== Action Log ===")
        try:
            actions = get_recent_actions(limit=20)
            for a in actions:
                status = "OK" if a["success"] else "FAILED"
                lines.append(f"{a['timestamp']} | {a['action']} | {status}")
                if a["error"]:
                    lines.append(f"  Error: {a['error']}")
        except Exception as exc:
            lines.append(f"Error loading actions: {exc}")

        self.history_output.delete("0.0", "end")
        self.history_output.insert("0.0", "\n".join(lines))

    def _export_report(self) -> None:
        if self.snapshot is None:
            tkinter.messagebox.showwarning("PCDoctor", "Run diagnostics first.")
            return

        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("HTML", "*.html"), ("Text", "*.txt")],
        )
        if not path:
            return

        try:
            all_issues = list(self.issues)
            for ai_issue in self.ai_issues:
                if not any(i.title == ai_issue.title for i in all_issues):
                    all_issues.append(ai_issue)

            fmt = path.rsplit(".", 1)[-1].lower() if "." in path else "markdown"
            report_text = export_report(self.snapshot, all_issues, format=fmt)

            with open(path, "w", encoding="utf-8") as f:
                f.write(report_text)

            tkinter.messagebox.showinfo("PCDoctor", f"Report exported to {path}")
        except Exception as exc:
            tkinter.messagebox.showerror("PCDoctor", f"Export failed: {exc}")

    def _load_settings(self) -> None:
        self.entry_api_key.delete(0, "end")
        key = get_api_key()
        if key:
            self.entry_api_key.insert(0, key)

        self.entry_provider.delete(0, "end")
        self.entry_provider.insert(0, self.config.ai_provider)

        self.entry_base_url.delete(0, "end")
        self.entry_base_url.insert(0, self.config.ai_base_url)

        self.entry_model.delete(0, "end")
        self.entry_model.insert(0, self.config.ai_model)

    def _save_api_key(self) -> None:
        key = self.entry_api_key.get().strip()
        if key:
            set_api_key(key)
            tkinter.messagebox.showinfo(
                "PCDoctor", "API key saved to Windows Credential Manager."
            )
        else:
            tkinter.messagebox.showwarning("PCDoctor", "Please enter an API key.")

    def _delete_api_key(self) -> None:
        delete_api_key()
        self.entry_api_key.delete(0, "end")
        tkinter.messagebox.showinfo("PCDoctor", "API key deleted.")

    def _toggle_confirmation(self) -> None:
        self.config.require_confirmation = self.switch_confirm.get()
        save_config(self.config)

    def _toggle_auto_execute(self) -> None:
        self.config.auto_execute_low_risk = self.switch_auto.get()
        save_config(self.config)

    def _save_settings(self) -> None:
        self.config.ai_provider = self.entry_provider.get().strip() or "openai"
        self.config.ai_base_url = self.entry_base_url.get().strip() or "https://api.openai.com/v1"
        self.config.ai_model = self.entry_model.get().strip() or "gpt-3.5-turbo"
        save_config(self.config)
        tkinter.messagebox.showinfo("PCDoctor", "Settings saved.")


def main() -> None:
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")
    app = PCDoctorGUI()
    app.mainloop()


if __name__ == "__main__":
    main()