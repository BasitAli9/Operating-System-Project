import threading
from queue import Queue, Empty
import time
import sys
from datetime import datetime
from contextlib import contextmanager
import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt

# ---------- Configuration ----------
DEFAULT_POOL_SIZE = 4

# ---------- Logic / Tasks (Backend) ----------
def get_time(): return datetime.now().strftime("%H:%M:%S")

def task_print(text, duration=0.1):
    t = threading.current_thread().name
    print(f"[{get_time()}] [{t}] PRINT start: '{text}'")
    if duration: time.sleep(duration)
    print(f"[{get_time()}] [{t}] PRINT done: '{text}'")

def task_sleep(sec):
    t = threading.current_thread().name
    print(f"[{get_time()}] [{t}] SLEEP start: {sec}s")
    time.sleep(sec)
    print(f"[{get_time()}] [{t}] SLEEP done: {sec}s")

def fib(n):
    if n < 2: return n
    a, b = 0, 1
    for _ in range(n - 1): a, b = b, a + b
    return b

def task_cpu(n):
    t = threading.current_thread().name
    print(f"[{get_time()}] [{t}] CPU start: fib({n})")
    start = time.time()
    res = fib(n)
    dur = time.time() - start
    print(f"[{get_time()}] [{t}] CPU done: fib({n}) = {res} (t={dur:.3f}s)")

def task_io_sim(text, writes=3, delay=0.4):
    t = threading.current_thread().name
    print(f"[{get_time()}] [{t}] IO_SIM start: '{text}'")
    for i in range(writes):
        time.sleep(delay)
        print(f"[{get_time()}] [{t}] IO_SIM write {i+1}/{writes} for '{text}'")
    print(f"[{get_time()}] [{t}] IO_SIM done: '{text}'")

# ---------- ThreadPool (Backend) ----------
class ThreadPool:
    def __init__(self, num_threads=4):
        self.tasks = Queue()
        self.threads = []
        self.num_threads = num_threads
        self.shutdown_flag = threading.Event()
        self.active_tasks = 0
        self.lock = threading.Lock()
        
        self.thread_status = [0] * num_threads 

        for i in range(self.num_threads):
            name = f"Thread {i+1}"
            t = threading.Thread(target=self._worker, args=(i,), name=name, daemon=True)
            t.start()
            self.threads.append(t)

    @contextmanager
    def _task_context(self, thread_idx):
        with self.lock: 
            self.active_tasks += 1
            self.thread_status[thread_idx] = 1 # Busy
        try: yield
        finally:
            with self.lock: 
                self.active_tasks -= 1
                self.thread_status[thread_idx] = 0 # Idle

    def _worker(self, idx):
        while not self.shutdown_flag.is_set():
            try: func, args = self.tasks.get(timeout=0.1)
            except Empty: continue
            
            with self._task_context(idx):
                try: func(*args)
                except Exception as e: print(f"ERR: {e}")
                finally: self.tasks.task_done()

    def add_task(self, func, *args):
        if not self.shutdown_flag.is_set(): self.tasks.put((func, args))

    def join(self):
        while self.tasks.unfinished_tasks > 0: time.sleep(0.1)

    def shutdown(self):
        self.shutdown_flag.set()

    def get_status(self):
        with self.lock: return self.thread_status[:] 

# ---------- CUSTOM HOVER BUTTON ----------
class SciFiButton(tk.Canvas):
    def __init__(self, parent, text, command, width=200, height=35):
        super().__init__(parent, width=width, height=height, bg="#0b0b0b", highlightthickness=0)
        self.command = command
        self.text = text
        self.base_col = "#1a1a1a"
        self.hover_col = "#00d4ff" # Cyan
        self.text_col = "#00d4ff"
        
        self.rect = self.create_rectangle(2, 2, width-2, height-2, outline=self.text_col, fill=self.base_col, width=1)
        self.label = self.create_text(width/2, height/2, text=text, fill=self.text_col, font=("Consolas", 10, "bold"))
        
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_click)

    def on_enter(self, e):
        self.itemconfig(self.rect, fill=self.hover_col, outline="white")
        self.itemconfig(self.label, fill="black")
        
    def on_leave(self, e):
        self.itemconfig(self.rect, fill=self.base_col, outline=self.text_col)
        self.itemconfig(self.label, fill=self.text_col)

    def on_click(self, e):
        self.command()

# ---------- ULTIMATE RESPONSIVE GUI ----------
class UltimateGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Thread Pool & Multithreaded Task Server (Sci-Fi Edition)")
        self.root.geometry("1100x750")
        self.root.configure(bg="black")
        
        # Responsive Grid
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        # Colors
        self.c_bg = "black"
        self.c_cyan = "#00f3ff"
        self.c_red = "#ff003c"
        self.c_green = "#39ff14"
        self.c_grid = "#1c1c1c"

        self.pool = ThreadPool(4)
        self.log_queue = Queue()
        self.history = []

        # --- BACKGROUND GRID ANIMATION ---
        self.canvas = tk.Canvas(root, bg="black", highlightthickness=0)
        self.canvas.place(relwidth=1, relheight=1)
        self._draw_grid()
        self.scan_line = self.canvas.create_line(0, 0, 3000, 0, fill=self.c_cyan, width=2)
        self.scan_y = 0

        # --- LAYOUT SECTIONS ---
        self._build_header()
        self._build_visualizer()
        
        # Main Body Container
        self.body = tk.Frame(self.root, bg="black")
        self.body.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.body.columnconfigure(1, weight=1) # Allow Terminal to expand
        self.body.rowconfigure(0, weight=1)

        # Build Controls (Left) AND Terminal (Right) immediately
        self._build_controls()
        self._build_terminal()

        # Start Loops
        self._animate_scan()
        self._update_logs()
        self._monitor_threads()
        
        # Capture prints
        sys.stdout = self
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def write(self, text):
        if text.strip(): self.log_queue.put(text.strip())
    def flush(self): pass

    def _draw_grid(self):
        w, h = 3000, 2000 
        step = 40
        for i in range(0, w, step):
            self.canvas.create_line(i, 0, i, h, fill=self.c_grid)
        for i in range(0, h, step):
            self.canvas.create_line(0, i, w, i, fill=self.c_grid)

    def _animate_scan(self):
        self.scan_y += 5
        if self.scan_y > self.root.winfo_height(): self.scan_y = 0
        self.canvas.coords(self.scan_line, 0, self.scan_y, self.root.winfo_width(), self.scan_y)
        self.root.after(30, self._animate_scan)

    def _build_header(self):
        fr = tk.Frame(self.root, bg="black", bd=0)
        fr.grid(row=0, column=0, sticky="ew", padx=20, pady=20)
        
        tk.Label(fr, text="THREAD POOL SERVER", font=("Impact", 30), bg="black", fg=self.c_cyan).pack(side=tk.LEFT)
        self.clock_lbl = tk.Label(fr, text="00:00:00", font=("Consolas", 15), bg="black", fg="white")
        self.clock_lbl.pack(side=tk.RIGHT)
        self._update_clock()

    def _update_clock(self):
        self.clock_lbl.config(text=datetime.now().strftime("%H:%M:%S"))
        self.root.after(100, self._update_clock)

    def _build_visualizer(self):
        container = tk.Frame(self.root, bg="black")
        container.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))
        
        tk.Label(container, text="ACTIVE THREADS", font=("Consolas", 10, "bold"), bg="black", fg="white").pack(anchor="w")
        
        box_frame = tk.Frame(container, bg="black")
        box_frame.pack(fill=tk.X, expand=True, pady=5)
        
        self.thread_rects = []
        for i in range(4):
            fr = tk.Frame(box_frame, bg="black", highlightbackground=self.c_cyan, highlightthickness=1)
            fr.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, ipady=10)
            
            lbl = tk.Label(fr, text=f"Thread {i+1}", font=("Consolas", 14, "bold"), bg="black", fg="#555")
            lbl.pack(fill=tk.BOTH, expand=True)
            self.thread_rects.append(lbl)

    def _build_controls(self):
        controls = tk.Frame(self.body, bg="black", width=420)
        controls.grid(row=0, column=0, sticky="ns", padx=(0, 20))
        controls.pack_propagate(False) 
        
        tk.Label(controls, text=":: TASK INPUTS ::", font=("Consolas", 12, "bold"), bg="black", fg=self.c_cyan).pack(anchor="w", pady=10)
        
        self._add_row(controls, "Print text:", "Hello from GUI", "print", "Add Print")
        self._add_row(controls, "Sleep (s):", "2.0", "sleep", "Add Sleep")
        self._add_row(controls, "Fib(n):", "30", "cpu", "Add CPU")
        self._add_row(controls, "IO text:", "IOTask", "io", "Add IO Sim")
        
        tk.Label(controls, text=":: CONTROLS ::", font=("Consolas", 12, "bold"), bg="black", fg=self.c_cyan).pack(anchor="w", pady=(30, 10))
        
        SciFiButton(controls, "Run Demo", self.run_demo, width=400).pack(pady=5)
        SciFiButton(controls, "CPU Benchmark", self.run_compare, width=400).pack(pady=5)
        SciFiButton(controls, "Wait (Finish All)", self.wait_all, width=400).pack(pady=5)
        SciFiButton(controls, "Show Timeline", self.show_timeline, width=400).pack(pady=5)
        SciFiButton(controls, "Exit", self.on_close, width=400).pack(pady=5)

    def _build_terminal(self):
        # Create Frame
        term_frame = tk.Frame(self.body, bg="black", highlightbackground=self.c_cyan, highlightthickness=1)
        term_frame.grid(row=0, column=1, sticky="nsew")
        
        # Create Label
        tk.Label(term_frame, text=" LOG OUTPUT ", bg="black", fg=self.c_cyan, font=("Consolas", 10)).pack(anchor="nw")
        
        # Create Text Widget
        self.term = tk.Text(term_frame, bg="black", fg=self.c_green, font=("Courier New", 10), relief="flat", padx=10, pady=10)
        self.term.pack(fill=tk.BOTH, expand=True)

    def _monitor_threads(self):
        statuses = self.pool.get_status() 
        for i, status in enumerate(statuses):
            lbl = self.thread_rects[i]
            if status == 1: # Busy
                lbl.config(bg=self.c_red, fg="black", text=f"Thread {i+1} [BUSY]")
            else: # Idle
                lbl.config(bg="black", fg=self.c_green, text=f"Thread {i+1} [IDLE]")
        self.root.after(200, self._monitor_threads)

    def _add_row(self, parent, label, default, key, btn_text):
        f = tk.Frame(parent, bg="black")
        f.pack(fill=tk.X, pady=5)
        
        tk.Label(f, text=label, width=12, anchor="w", bg="black", fg="white", font=("Consolas", 10)).pack(side=tk.LEFT)
        
        e = tk.Entry(f, bg="#111", fg=self.c_cyan, insertbackground="white", font=("Consolas", 11), relief="flat")
        e.insert(0, default)
        e.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        setattr(self, f"e_{key}", e)
        
        btn = tk.Button(f, text=btn_text, bg=self.c_cyan, fg="black", font=("Arial", 8, "bold"), width=10, 
                        command=lambda: self.add_task(key))
        btn.pack(side=tk.RIGHT)

    def _update_logs(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self.term.insert(tk.END, f"{msg}\n")
                self.term.see(tk.END)
        except Empty: pass
        self.root.after(100, self._update_logs)

    # --- ACTIONS ---
    def add_task(self, key):
        try:
            if key == "print": 
                val = self.e_print.get()
                self._submit(task_print, val)
            if key == "sleep": 
                val = float(self.e_sleep.get())
                self._submit(task_sleep, val)
            if key == "cpu": 
                val = int(self.e_cpu.get())
                self._submit(task_cpu, val)
            if key == "io": 
                val = self.e_io.get()
                self._submit(task_io_sim, val)
        except: messagebox.showerror("Error", "Invalid Input")

    def _submit(self, func, *args):
        def wrapper(*a, **k):
            t = threading.current_thread().name
            name = func.__name__
            start = time.time()
            self.history.append({"name": name, "thread": t, "start": start, "end": None})
            
            print(f"[{t}] Task start: {name}{a}")
            try: func(*a, **k)
            finally:
                self.history[-1]["end"] = time.time()
                print(f"[{t}] Task end: {name}")

        self.pool.add_task(wrapper, *args)

    def run_demo(self):
        print("--- DEMO STARTED ---")
        seq = [
            (task_print, ("Demo-Task-1",)),
            (task_sleep, (2,)),
            (task_cpu, (30,)),
            (task_io_sim, ("Demo-File", 3, 0.5)),
            (task_print, ("Demo-End",)),
        ]
        for f, a in seq: self._submit(f, *a)

    def run_compare(self):
        def _run():
            print("--- BENCHMARK STARTED ---")
            t0 = time.time()
            for _ in range(8): fib(30)
            t_s = time.time() - t0
            
            p2 = ThreadPool(4)
            t1 = time.time()
            for _ in range(8): p2.add_task(task_cpu, 30)
            p2.join()
            t_p = time.time() - t1
            p2.shutdown()
            
            res = f"Single: {t_s:.2f}s | Pool: {t_p:.2f}s | Speedup: {t_s/t_p:.2f}x"
            print(f"RESULT: {res}")
            messagebox.showinfo("Benchmark", res)
        threading.Thread(target=_run, daemon=True).start()

    def wait_all(self):
        threading.Thread(target=lambda: (print("--- WAITING ---"), self.pool.join(), print("--- FINISHED ---")), daemon=True).start()

    def on_close(self):
        self.pool.shutdown()
        self.root.destroy()
        sys.exit()

    def show_timeline(self):
        if not self.history: return messagebox.showinfo("Timeline", "No data yet.")
        finished = [h for h in self.history if h['end'] is not None]
        if not finished: return messagebox.showinfo("Timeline", "Tasks still running.")
        
        start_t = min(h['start'] for h in finished)
        threads = sorted(list(set(h['thread'] for h in finished)))
        
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(10, 5))
        
        for h in finished:
            y_idx = threads.index(h['thread'])
            ax.barh(y_idx, h['end']-h['start'], left=h['start']-start_t, height=0.5, color=self.c_cyan, edgecolor='white')
            
        ax.set_yticks(range(len(threads)))
        ax.set_yticklabels(threads)
        ax.set_xlabel("Time (s)")
        ax.set_title("Thread Execution Timeline")
        plt.show()

if __name__ == "__main__":
    root = tk.Tk()
    app = UltimateGUI(root)
    root.mainloop()