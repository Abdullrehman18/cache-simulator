"""iOS-style Tkinter front-end for cache_sim.py. Run: python gui_tk.py (offline fallback; main GUI is gui.py)"""
import glob
import os
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from cache_sim import Cache, read_trace

HERE = os.path.dirname(os.path.abspath(__file__))
ADDR_BITS = 32

BG, WHITE, TEXT, MUTED, SEP, TRACK = "#F2F2F7", "#FFFFFF", "#1C1C1E", "#8E8E93", "#E5E5EA", "#E3E3E8"
BLUE, BLUE_DARK, GREEN, RED = "#007AFF", "#0062CC", "#34C759", "#FF3B30"
PURPLE, ORANGE = "#AF52DE", "#FF9500"
FONT = "Segoe UI"

SIZES = {f"{k}K": k * 1024 for k in (1, 2, 4, 8, 16, 32, 64)}
BLOCKS = {str(b): b for b in (8, 16, 32, 64, 128)}
ASSOCS = {"1": "1", "2": "2", "4": "4", "8": "8", "Full": "full"}
POLICIES = {"LRU": "LRU", "FIFO": "FIFO", "Random": "RANDOM"}


def rrect(c, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle on a canvas (smoothed polygon)."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def ease(t):
    return 1 - (1 - t) ** 3


class Card(tk.Canvas):
    """White rounded card; put widgets in .inner."""

    def __init__(self, parent, pad=20, radius=18, width=None):
        super().__init__(parent, bg=parent["bg"], highlightthickness=0, bd=0, height=10)
        if width:
            self.configure(width=width)
        self.pad, self.r = pad, radius
        self.inner = tk.Frame(self, bg=WHITE)
        self.win = self.create_window(pad, pad, window=self.inner, anchor="nw")
        # The embedded frame gets no <Configure> while it lies outside a too-small canvas,
        # so size the card from the frame's requested height after it has been filled.
        self.inner.bind("<Configure>", lambda e: self.fit())
        self.bind("<Configure>", self.draw)
        self.after_idle(self.fit)

    def fit(self):
        h = self.inner.winfo_reqheight() + 2 * self.pad
        if int(self.cget("height")) != h:
            self.configure(height=h)

    def draw(self, e):
        self.fit()
        self.delete("bg")
        rrect(self, 0, 0, e.width - 1, e.height - 1, self.r, fill=WHITE, outline="", tags="bg")
        self.tag_lower("bg")
        self.itemconfigure(self.win, width=e.width - 2 * self.pad)


class Segmented(tk.Canvas):
    """iOS segmented control with a sliding thumb."""

    def __init__(self, parent, var, options):
        super().__init__(parent, height=34, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.var, self.opts = var, options
        self.enabled, self.x, self.animating = True, None, False
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self.click)
        var.trace_add("write", lambda *_: self.slide())

    def seg_w(self):
        return (self.winfo_width() - 4) / len(self.opts)

    def target(self):
        return 2 + self.opts.index(self.var.get()) * self.seg_w()

    def click(self, e):
        if self.enabled and self.winfo_width() > 4:
            self.var.set(self.opts[max(0, min(len(self.opts) - 1, int((e.x - 2) // self.seg_w())))])

    def slide(self):
        self.goal = self.target()
        if self.x is None:
            self.x = self.goal
        if not self.animating:
            self.animating = True
            self.step()

    def step(self):
        self.x += (self.goal - self.x) * 0.3
        if abs(self.goal - self.x) < 0.5:
            self.x, self.animating = self.goal, False
        self.draw(keep_x=True)
        if self.animating:
            self.after(12, self.step)

    def set_enabled(self, on):
        self.enabled = on
        self.configure(cursor="hand2" if on else "arrow")
        self.draw()

    def draw(self, keep_x=False):
        w, h = self.winfo_width(), 34
        if w < 10:
            return
        if not keep_x or self.x is None:
            self.x = self.target() if not self.animating else self.x
        sw = self.seg_w()
        self.delete("all")
        rrect(self, 0, 0, w, h, 9, fill=TRACK, outline="")
        if self.enabled:
            rrect(self, self.x, 2, self.x + sw, h - 2, 7, fill=WHITE, outline="#D6D6DB")
        sel = self.opts.index(self.var.get())
        for i, o in enumerate(self.opts):
            color = TEXT if self.enabled else "#B0B0B5"
            self.create_text(2 + sw * (i + 0.5), h / 2, text=o, fill=color,
                             font=(FONT, 9, "bold" if i == sel and self.enabled else "normal"))


class Pill(tk.Canvas):
    """Rounded primary button."""

    def __init__(self, parent, text, command):
        super().__init__(parent, height=46, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.text, self.cmd, self.enabled, self.fill = text, command, True, BLUE
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self.enabled and self.recolor(BLUE_DARK))
        self.bind("<Leave>", lambda e: self.recolor(BLUE))
        self.bind("<Button-1>", lambda e: self.enabled and self.cmd())

    def recolor(self, c):
        self.fill = c
        self.draw()

    def set(self, text, enabled):
        self.text, self.enabled = text, enabled
        self.configure(cursor="hand2" if enabled else "watch")
        self.draw()

    def draw(self):
        w, h = self.winfo_width(), 46
        self.delete("all")
        rrect(self, 0, 0, w, h, 14, fill=self.fill if self.enabled else "#8EBDF7", outline="")
        self.create_text(w / 2, h / 2, text=self.text, fill=WHITE, font=(FONT, 11, "bold"))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cache Simulator")
        self.configure(bg=BG)
        self.geometry("1180x800")
        self.minsize(1050, 720)
        self.setup_style()
        self.traces = {os.path.basename(p): p for p in sorted(glob.glob(os.path.join(HERE, "traces", "*.txt")))}
        self.result, self.pct, self.shown_pct = None, 0, 0
        self.stats = None  # last result, for redraw on resize
        self.t = 1.0       # animation progress of the shown result

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.build_sidebar()
        self.build_main()
        self.after(50, self.update_bits)

    def setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TCombobox", fieldbackground=BG, background=BG, foreground=TEXT, arrowcolor=MUTED,
                    bordercolor=BG, lightcolor=BG, darkcolor=BG, padding=7)
        s.map("TCombobox", fieldbackground=[("readonly", BG)], selectbackground=[("readonly", BG)],
              selectforeground=[("readonly", TEXT)], bordercolor=[("focus", BLUE)])
        self.option_add("*TCombobox*Listbox.background", WHITE)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", BLUE)
        self.option_add("*TCombobox*Listbox.selectForeground", WHITE)
        self.option_add("*TCombobox*Listbox.font", (FONT, 10))
        s.configure("Treeview", background=WHITE, fieldbackground=WHITE, foreground=TEXT, rowheight=30,
                    borderwidth=0, bordercolor=WHITE, lightcolor=WHITE, darkcolor=WHITE, font=(FONT, 9))
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Treeview.Heading", background=WHITE, foreground=MUTED, relief="flat",
                    borderwidth=0, font=(FONT, 9, "bold"), padding=(0, 6))
        s.map("Treeview", background=[("selected", "#DCEBFF")], foreground=[("selected", TEXT)])
        s.map("Treeview.Heading", background=[("active", WHITE)])

    def text(self, parent, t, size=10, color=TEXT, bold=False):
        return tk.Label(parent, text=t, fg=color, bg=parent["bg"], font=(FONT, size, "bold" if bold else "normal"), anchor="w")

    def caption(self, parent, t):
        self.text(parent, t.upper(), 8, MUTED, bold=True).pack(anchor="w", pady=(16, 6))

    # ---------- sidebar ----------
    def build_sidebar(self):
        wrap = tk.Frame(self, bg=BG, padx=24, pady=24)
        wrap.grid(row=0, column=0, sticky="ns")
        card = Card(wrap, pad=22, width=330)
        card.pack(fill="x")
        f = card.inner
        self.text(f, "Cache Simulator", 19, bold=True).pack(anchor="w")
        self.text(f, "Pick a trace and a cache, then run.", 9, MUTED).pack(anchor="w")

        self.caption(f, "Trace")
        names = list(self.traces)
        self.trace = tk.StringVar(value=names[0] if names else "")
        self.trace_box = ttk.Combobox(f, textvariable=self.trace, values=names, state="readonly", font=(FONT, 10))
        self.trace_box.pack(fill="x")
        link = self.text(f, "Choose another fileâ€¦", 9, BLUE)
        link.configure(cursor="hand2")
        link.pack(anchor="w", pady=(6, 0))
        link.bind("<Button-1>", lambda e: self.browse())

        self.size = self.segment(f, "Cache size", list(SIZES), "16K")
        self.block = self.segment(f, "Block size (bytes)", list(BLOCKS), "32")
        self.assoc = self.segment(f, "Associativity (ways)", list(ASSOCS), "4")
        self.assoc_note = self.text(f, "", 8, MUTED)
        self.assoc_note.pack(anchor="w", pady=(5, 0))
        self.policy = self.segment(f, "Replacement policy", list(POLICIES), "LRU")
        self.policy_seg = self.last_seg
        for v in (self.size, self.block, self.assoc):
            v.trace_add("write", lambda *_: self.update_bits())

        tk.Frame(f, bg=WHITE, height=20).pack()
        self.run_btn = Pill(f, "Run Simulation", self.run)
        self.run_btn.pack(fill="x")
        self.prog = tk.Canvas(f, height=6, bg=WHITE, highlightthickness=0)
        self.prog.pack(fill="x", pady=(14, 0))
        self.status = self.text(f, "Ready", 9, MUTED)
        self.status.pack(anchor="w", pady=(6, 0))

    def segment(self, parent, title, opts, default):
        self.caption(parent, title)
        var = tk.StringVar(value=default)
        self.last_seg = Segmented(parent, var, opts)
        self.last_seg.pack(fill="x")
        return var

    # ---------- main ----------
    def build_main(self):
        m = tk.Frame(self, bg=BG, padx=4, pady=24)
        m.grid(row=0, column=1, sticky="nsew", padx=(0, 24))
        m.columnconfigure(0, weight=1)
        m.rowconfigure(4, weight=1)

        self.text(m, "Results", 24, bold=True).grid(row=0, column=0, sticky="w")
        self.summary = self.text(m, "No simulation yet", 10, MUTED)
        self.summary.grid(row=1, column=0, sticky="w", pady=(0, 16))

        top = tk.Frame(m, bg=BG)
        top.grid(row=2, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        ring_card = Card(top, width=210, pad=16)
        ring_card.grid(row=0, column=0, sticky="nsew")
        self.ring = tk.Canvas(ring_card.inner, width=178, height=178, bg=WHITE, highlightthickness=0)
        self.ring.pack()
        stats_card = Card(top)
        stats_card.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        self.vals = {}
        rows = [("accesses", "Total accesses", TEXT), ("hits", "Hits", GREEN),
                ("misses", "Misses", RED), ("miss_rate", "Miss rate", RED)]
        for i, (k, title, color) in enumerate(rows):
            r = tk.Frame(stats_card.inner, bg=WHITE)
            r.pack(fill="x")
            dot = tk.Canvas(r, width=10, height=10, bg=WHITE, highlightthickness=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline="")
            dot.pack(side="left", padx=(0, 10))
            self.text(r, title, 11).pack(side="left", pady=10)
            self.vals[k] = self.text(r, "â€”", 13, TEXT, bold=True)
            self.vals[k].pack(side="right")
            if i < len(rows) - 1:
                tk.Frame(stats_card.inner, bg=SEP, height=1).pack(fill="x")

        bits_card = Card(m)
        bits_card.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.text(bits_card.inner, f"Address breakdown Â· {ADDR_BITS}-bit byte address", 11, bold=True).pack(anchor="w", pady=(0, 10))
        self.bits = tk.Canvas(bits_card.inner, height=66, bg=WHITE, highlightthickness=0)
        self.bits.pack(fill="x")
        self.bits.bind("<Configure>", lambda e: self.update_bits())

        hist_card = Card(m)
        hist_card.grid(row=4, column=0, sticky="new", pady=(12, 0))
        head = tk.Frame(hist_card.inner, bg=WHITE)
        head.pack(fill="x", pady=(0, 6))
        self.text(head, "History", 11, bold=True).pack(side="left")
        clear = self.text(head, "Clear", 9, BLUE)
        clear.configure(cursor="hand2")
        clear.pack(side="right")
        clear.bind("<Button-1>", lambda e: self.tree.delete(*self.tree.get_children()))
        cols = ("trace", "size", "block", "assoc", "policy", "hit", "miss")
        heads = ("Trace", "Cache", "Block", "Ways", "Policy", "Hit rate", "Miss rate")
        self.tree = ttk.Treeview(hist_card.inner, columns=cols, show="headings", height=6)
        for c, h in zip(cols, heads):
            self.tree.heading(c, text=h, anchor="w" if c == "trace" else "center")
            self.tree.column(c, width=190 if c == "trace" else 70, anchor="w" if c == "trace" else "center")
        self.tree.tag_configure("alt", background="#F7F7FA")
        self.tree.pack(fill="x")
        self.draw_result()

    # ---------- drawing ----------
    def draw_result(self):
        s, t = self.stats, ease(self.t)
        hr = s["hit_rate"] * t if s else 0
        c = self.ring
        c.delete("all")
        c.create_oval(12, 12, 166, 166, outline=TRACK, width=15)
        if s and hr > 0:
            c.create_arc(12, 12, 166, 166, start=90, extent=-359.99 * hr, style="arc", outline=GREEN, width=15)
        c.create_text(89, 82, text=f"{hr:.1%}" if s else "â€”", fill=TEXT, font=(FONT, 22, "bold"))
        c.create_text(89, 110, text="hit rate", fill=MUTED, font=(FONT, 9))
        if s:
            for k in ("accesses", "hits", "misses"):
                self.vals[k].config(text=f"{round(s[k] * t):,}")
            self.vals["miss_rate"].config(text=f"{s['miss_rate'] * t:.2%}")


    def draw_progress(self):
        p = self.prog
        w = p.winfo_width()
        p.delete("all")
        rrect(p, 0, 0, w, 6, 3, fill=TRACK, outline="")
        if self.shown_pct > 1:
            rrect(p, 0, 0, w * self.shown_pct / 100, 6, 3, fill=BLUE, outline="")

    def update_bits(self):
        c = self.make_cache()
        if c is None:
            return
        self.assoc_note.config(text="Direct-mapped â€” no replacement choice" if c.assoc == 1 else
                               "Fully associative â€” one set" if c.num_sets == 1 else
                               f"{c.assoc}-way set associative")
        self.policy_seg.set_enabled(c.assoc != 1)
        tag = ADDR_BITS - c.index_bits - c.offset_bits
        b = self.bits
        w = max(b.winfo_width(), 300)
        b.delete("all")
        x = 0
        for name, n, color in (("Tag", tag, PURPLE), ("Index", c.index_bits, BLUE), ("Offset", c.offset_bits, ORANGE)):
            seg = w * n / ADDR_BITS
            if n:
                rrect(b, x, 0, x + seg - 4, 26, 8, fill=color, outline="")
                b.create_text(x + (seg - 4) / 2, 13, text=f"{n}", fill=WHITE, font=(FONT, 9, "bold"))
                b.create_text(x, 44, anchor="w", text=name if seg > 50 else name[0], fill=color, font=(FONT, 9, "bold"))
            x += seg
        b.create_text(0, 60, anchor="w", fill=MUTED, font=(FONT, 9),
                      text=f"{c.num_sets} sets Ã— {c.assoc} ways Ã— {c.block} B")

    # ---------- actions ----------
    def make_cache(self):
        try:
            return Cache(SIZES[self.size.get()], BLOCKS[self.block.get()], ASSOCS[self.assoc.get()],
                         POLICIES[self.policy.get()])
        except ValueError:
            return None

    def browse(self):
        path = filedialog.askopenfilename(initialdir=os.path.join(HERE, "traces"),
                                          filetypes=[("Trace files", "*.txt"), ("All files", "*.*")])
        if path:
            self.traces[os.path.basename(path)] = path
            self.trace_box["values"] = list(self.traces)
            self.trace.set(os.path.basename(path))

    def run(self):
        cache = self.make_cache()
        path = self.traces.get(self.trace.get(), "")
        if cache is None:
            return self.status.config(text="Invalid configuration", fg=RED)
        if not os.path.isfile(path):
            return self.status.config(text="Trace not found â€” run workloads.py first", fg=RED)
        self.run_btn.set("Runningâ€¦", False)
        self.result, self.pct, self.shown_pct, self.msg = None, 0, 0, "Loading traceâ€¦"
        threading.Thread(target=self.work, args=(cache, path), daemon=True).start()
        self.poll()

    def work(self, cache, path):
        try:
            addrs = read_trace(path)
            self.msg = f"Simulating {len(addrs):,} accessesâ€¦"
            step = max(1, len(addrs) // 200)
            access = cache.access
            for i in range(0, len(addrs), step):
                for a in addrs[i:i + step]:
                    access(a)
                self.pct = min(100, (i + step) * 100 / len(addrs))
            self.pct = 100
            self.result = (cache, path)
        except (OSError, ValueError, IndexError) as e:
            self.result = e

    def poll(self):
        self.shown_pct += (self.pct - self.shown_pct) * 0.25  # glide toward real progress
        self.draw_progress()
        self.status.config(text=self.msg, fg=MUTED)
        failed = isinstance(self.result, Exception)
        if not failed and (self.result is None or self.shown_pct < 99):
            self.after(16, self.poll)
            return
        self.run_btn.set("Run Simulation", True)
        if isinstance(self.result, Exception):
            self.status.config(text=f"Could not read trace: {self.result}", fg=RED)
            return
        cache, path = self.result
        s = cache.stats()
        self.status.config(text="Done", fg=GREEN)
        self.summary.config(text=f"{os.path.basename(path)}  Â·  {cache.size // 1024} KB  Â·  {cache.block} B blocks  Â·  "
                                 f"{cache.assoc}-way ({cache.num_sets} sets)  Â·  {cache.policy}")
        n = len(self.tree.get_children())
        self.tree.insert("", 0, tags=("alt",) if n % 2 else (), values=(
            os.path.basename(path), f"{cache.size // 1024} KB", f"{cache.block} B",
            "Full" if cache.num_sets == 1 and cache.assoc > 1 else cache.assoc, cache.policy,
            f"{s['hit_rate']:.2%}", f"{s['miss_rate']:.2%}"))
        self.stats, self.t = s, 0.0
        self.animate()

    def animate(self):
        self.t = min(1.0, self.t + 1 / 40)  # ~0.65 s
        self.draw_result()
        if self.t < 1:
            self.after(16, self.animate)


if __name__ == "__main__":
    App().mainloop()
