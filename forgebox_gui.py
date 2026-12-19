#!/usr/bin/env python3
"""ForgeBox desktop UI (Tkinter, stdlib only). Dark mode, nested categories."""
import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
import forgebox as fb

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ForgeBox"); self.geometry("820x560")
        self.catalog = fb.load_catalog()
        self.found = []
        style = ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        self.configure(bg="#1e1e1e")
        style.configure("TFrame", background="#1e1e1e")
        style.configure("TLabel", background="#1e1e1e", foreground="#e6e6e6")
        style.configure("TButton", background="#252526", foreground="#e6e6e6")
        style.configure("TLabelframe", background="#1e1e1e")
        style.configure("TLabelframe.Label", background="#1e1e1e", foreground="#e6e6e6")
        style.configure("Horizontal.TProgressbar", troughcolor="#252526", background="#0e639c")
        top = ttk.Frame(self); top.pack(fill="x", padx=8, pady=8)
        ttk.Label(top, text="Scan folder:").pack(side="left")
        self.root_var = tk.StringVar(value=str(Path.home() / "workspace"))
        ttk.Entry(top, textvariable=self.root_var, width=44).pack(side="left", padx=4)
        ttk.Button(top, text="Browse", command=self.browse).pack(side="left", padx=2)
        ttk.Button(top, text="Scan", command=self.do_scan).pack(side="left", padx=2)
        ttk.Button(top, text="Check updates", command=self.do_updates).pack(side="left", padx=2)
        self.tree_frame = ttk.Frame(self); self.tree_frame.pack(fill="both", expand=True, padx=8)
        bottom = ttk.Frame(self); bottom.pack(fill="x", padx=8, pady=6)
        self.progress = ttk.Progressbar(bottom, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True)
        self.pct = tk.StringVar(value="0%"); ttk.Label(bottom, textvariable=self.pct, width=6).pack(side="left", padx=4)
        self.status = tk.StringVar(value="Scan a folder to find your tools.")
        ttk.Label(self, textvariable=self.status).pack(fill="x", padx=8, pady=(0, 6))
        self.do_scan()
    def browse(self):
        d = filedialog.askdirectory()
        if d: self.root_var.set(d)
    def render(self):
        for w in self.tree_frame.winfo_children(): w.destroy()
        groups = {}
        for item in self.found: groups.setdefault(item["category"], []).append(item)
        if not groups:
            ttk.Label(self.tree_frame, text="No catalog tools found in that folder.").pack(anchor="w")
            return
        for cat in sorted(groups):
            outer = ttk.Labelframe(self.tree_frame, text=cat.capitalize()); outer.pack(fill="x", pady=4)
            for item in sorted(groups[cat], key=lambda x: x["name"]):
                row = ttk.Frame(outer); row.pack(fill="x", padx=6, pady=2)
                version = (f"binary v{item['version']}" if item["version"] else "installed version unknown")
                if item["source_version"]:
                    version += f"; source v{item['source_version']}"
                label = f"{item['name']}  ({version})"
                if not item["entry_candidates"]:
                    label += "  [no declared launch file]"
                if item.get("update"): label += "  [UPDATE: v" + str(item.get("latest")) + "]"
                ttk.Label(row, text=label).pack(side="left")
                ttk.Button(row, text="Review launch…", state="normal" if item["entry_candidates"] else "disabled", command=lambda i=item: self.do_launch(i)).pack(side="right")
    def do_scan(self):
        self.progress["value"] = 50; self.pct.set("50%"); self.update_idletasks()
        self.found = fb.scan([self.root_var.get()], self.catalog)
        self.progress["value"] = 100; self.pct.set("100%")
        self.status.set(f"Found {len(self.found)} tools.")
        self.render()
    def do_updates(self):
        rows, cache = fb.check_updates(self.found, cache={})
        fb.save_cache(cache); self.found = rows
        n = sum(1 for r in rows if r["update"])
        self.status.set(f"Update check done. {n} updates found.")
        self.render()
    def do_launch(self, item):
        try:
            entry_name = None
            if len(item["entry_candidates"]) > 1:
                choices = "\n".join(fb.entry_token(Path(p), Path(item["path"])) for p in item["entry_candidates"])
                entry_name = simpledialog.askstring("Choose launch entry",
                    f"Type one exact filename:\n{choices}", parent=self)
                if entry_name is None:
                    return
            plan = fb.launch(item, dry_run=True, entry_name=entry_name)
            approved = messagebox.askokcancel("Review launch",
                f"No process has started.\n\nFolder: {plan['cwd']}\n"
                f"Arguments: {json.dumps(plan['argv'], ensure_ascii=False)}", parent=self)
            if approved:
                started = fb.launch(item, entry_name=plan["entry_name"])
                self.status.set(f"Started {item['name']}: {started['entry']}")
        except Exception as exc:
            messagebox.showerror("ForgeBox", str(exc))

if __name__ == "__main__":
    App().mainloop()
