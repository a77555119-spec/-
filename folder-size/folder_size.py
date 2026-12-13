"""폴더 크기 탐색기 - 메인 폴더와 하위 폴더의 용량을 큰 순서로 표시.
실행: python folder_size.py   (Python 3.8+, 추가 설치 없음)
"""
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox


def fmt(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:,.0f} {unit}" if unit == "B" else f"{n:,.1f} {unit}"
        n /= 1024


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("폴더 크기 탐색기")
        self.geometry("900x600")
        self.sizes = {}      # 폴더 경로 -> 총 크기
        self.files = {}      # 폴더 경로 -> 파일 수
        self.cancel = False

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)
        self.path_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="폴더 선택", command=self.choose).pack(side="left", padx=4)
        ttk.Button(top, text="스캔", command=self.scan).pack(side="left")

        cols = ("size", "pct", "count")
        self.tree = ttk.Treeview(self, columns=cols, selectmode="browse")
        self.tree.heading("#0", text="이름")
        self.tree.heading("size", text="크기")
        self.tree.heading("pct", text="상위 폴더 대비")
        self.tree.heading("count", text="파일 수")
        self.tree.column("#0", width=480)
        self.tree.column("size", width=110, anchor="e")
        self.tree.column("pct", width=110, anchor="e")
        self.tree.column("count", width=90, anchor="e")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        self.tree.bind("<<TreeviewOpen>>", self.on_open)
        self.tree.bind("<Double-1>", self.open_in_explorer)

        self.status = tk.StringVar(value="폴더를 선택하고 [스캔]을 누르세요. (더블클릭: 탐색기에서 열기)")
        ttk.Label(self, textvariable=self.status).pack(fill="x", padx=8, pady=(0, 6))

    def choose(self):
        p = filedialog.askdirectory()
        if p:
            self.path_var.set(os.path.normpath(p))
            self.scan()

    def scan(self):
        root = self.path_var.get().strip()
        if not os.path.isdir(root):
            messagebox.showerror("오류", "올바른 폴더 경로가 아닙니다.")
            return
        self.cancel = True  # 이전 스캔 중단
        self.sizes.clear()
        self.files.clear()
        self.tree.delete(*self.tree.get_children())
        self.status.set("스캔 중...")
        self.cancel = False
        threading.Thread(target=self.worker, args=(root,), daemon=True).start()

    def worker(self, root):
        self.measure(root)
        if not self.cancel:
            self.after(0, self.show_root, root)

    def measure(self, path):
        """폴더 총 크기와 파일 수를 재귀 계산(심볼릭 링크/정션 제외)."""
        total = count = 0
        try:
            with os.scandir(path) as it:
                for e in it:
                    if self.cancel:
                        return 0
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            self.measure(e.path)
                            total += self.sizes.get(e.path, 0)
                            count += self.files.get(e.path, 0)
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                            count += 1
                    except OSError:
                        pass
        except OSError:
            pass
        self.sizes[path] = total
        self.files[path] = count
        return total

    def show_root(self, root):
        total = self.sizes.get(root, 0)
        node = self.tree.insert("", "end", iid=root, text=root, open=True,
                                values=(fmt(total), "100%", f"{self.files.get(root, 0):,}"))
        self.fill(node, root)
        self.status.set(f"완료: 총 {fmt(total)} / 파일 {self.files.get(root, 0):,}개")

    def fill(self, node, path):
        """node 아래에 하위 폴더를 큰 순서로 채우고, 파일은 합산 한 줄로 표시."""
        self.tree.delete(*self.tree.get_children(node))
        parent_total = self.sizes.get(path, 0) or 1
        subs, file_total, file_cnt = [], 0, 0
        try:
            with os.scandir(path) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            subs.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            file_total += e.stat(follow_symlinks=False).st_size
                            file_cnt += 1
                    except OSError:
                        pass
        except OSError:
            return
        subs.sort(key=lambda p: self.sizes.get(p, 0), reverse=True)
        for p in subs:
            s = self.sizes.get(p, 0)
            n = self.tree.insert(node, "end", iid=p, text=os.path.basename(p),
                                 values=(fmt(s), f"{s / parent_total * 100:.1f}%",
                                         f"{self.files.get(p, 0):,}"))
            if self.has_subdir(p):
                self.tree.insert(n, "end", iid=p + "\0dummy", text="")
        if file_cnt:
            self.tree.insert(node, "end", text="[이 폴더의 파일들]",
                             values=(fmt(file_total), f"{file_total / parent_total * 100:.1f}%",
                                     f"{file_cnt:,}"))

    @staticmethod
    def has_subdir(path):
        try:
            with os.scandir(path) as it:
                return any(e.is_dir(follow_symlinks=False) and not e.is_symlink() for e in it)
        except OSError:
            return False

    def on_open(self, _):
        node = self.tree.focus()
        kids = self.tree.get_children(node)
        if len(kids) == 1 and kids[0].endswith("\0dummy"):
            self.fill(node, node)

    def open_in_explorer(self, _):
        p = self.tree.focus()
        if p and os.path.isdir(p):
            try:
                os.startfile(p)  # Windows
            except AttributeError:
                pass


if __name__ == "__main__":
    App().mainloop()
