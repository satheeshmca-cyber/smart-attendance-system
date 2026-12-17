import os
import time
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import cv2
import qrcode
from PIL import Image, ImageTk

import database

QR_FOLDER = "qr_codes"
os.makedirs(QR_FOLDER, exist_ok=True)


class SmartAttendanceApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Smart Attendance System Pro")
        self.root.geometry("1040x680")
        self.root.minsize(920, 600)

        database.init_db()
        self.qr_preview_photo = None

        # Top Header
        header = tk.Frame(root, bg="#0f172a", padx=16, pady=12)
        header.pack(fill="x")

        tk.Label(
            header,
            text="Smart Attendance System",
            font=("Segoe UI", 17, "bold"),
            fg="white",
            bg="#0f172a",
        ).pack(side="left")

        cutoff_box = tk.Frame(header, bg="#0f172a")
        cutoff_box.pack(side="right")
        tk.Label(
            cutoff_box,
            text="Late After (HH:MM:SS):",
            font=("Segoe UI", 10),
            fg="#cbd5e1",
            bg="#0f172a",
        ).pack(side="left", padx=(0, 6))

        self.entry_cutoff = ttk.Entry(cutoff_box, width=10)
        self.entry_cutoff.insert(0, database.DEFAULT_CUTOFF_TIME)
        self.entry_cutoff.pack(side="left")

        # Summary Stats Bar
        stats_bar = tk.Frame(root, bg="#e2e8f0", padx=16, pady=8)
        stats_bar.pack(fill="x")

        self.lbl_total = tk.Label(stats_bar, text="Students: 0", font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#0f172a")
        self.lbl_present = tk.Label(stats_bar, text="Present: 0", font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#15803d")
        self.lbl_late = tk.Label(stats_bar, text="Late: 0", font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#b45309")
        self.lbl_absent = tk.Label(stats_bar, text="Absent: 0", font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#b91c1c")
        self.lbl_rate = tk.Label(stats_bar, text="Attendance: 0.0%", font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#1d4ed8")

        for lbl in (self.lbl_total, self.lbl_present, self.lbl_late, self.lbl_absent, self.lbl_rate):
            lbl.pack(side="left", padx=(0, 22))

        # Notebook Tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=10)

        self.tab_register = ttk.Frame(self.notebook)
        self.tab_scan = ttk.Frame(self.notebook)
        self.tab_records = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_register, text="1. Students & QR Codes")
        self.notebook.add(self.tab_scan, text="2. Live QR Scanner")
        self.notebook.add(self.tab_records, text="3. Attendance & Reports")

        self.build_register_tab()
        self.build_scan_tab()
        self.build_records_tab()
        self.refresh_stats()

    def refresh_stats(self):
        date_str = self.filter_date.get().strip() if hasattr(self, "filter_date") else datetime.now().strftime("%Y-%m-%d")
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        stats = database.get_daily_stats(date_str)
        self.lbl_total.config(text=f"Students: {stats['total_students']}")
        self.lbl_present.config(text=f"Present: {stats['present']}")
        self.lbl_late.config(text=f"Late: {stats['late']}")
        self.lbl_absent.config(text=f"Absent: {stats['absent']}")
        self.lbl_rate.config(text=f"Attendance ({date_str}): {stats['rate']:.1f}%")

    # ---------------- TAB 1: STUDENTS & QR ----------------
    def build_register_tab(self):
        left = ttk.LabelFrame(self.tab_register, text="Register New Student", padding=14)
        left.pack(side="left", fill="y", padx=10, pady=10)

        ttk.Label(left, text="Student ID:").grid(row=0, column=0, sticky="w", pady=6)
        self.entry_id = ttk.Entry(left, width=26)
        self.entry_id.grid(row=0, column=1, pady=6, padx=6)

        ttk.Label(left, text="Full Name:").grid(row=1, column=0, sticky="w", pady=6)
        self.entry_name = ttk.Entry(left, width=26)
        self.entry_name.grid(row=1, column=1, pady=6, padx=6)

        ttk.Label(left, text="Department:").grid(row=2, column=0, sticky="w", pady=6)
        self.entry_dept = ttk.Entry(left, width=26)
        self.entry_dept.grid(row=2, column=1, pady=6, padx=6)

        ttk.Button(
            left,
            text="Register & Generate QR",
            command=self.register_student,
        ).grid(row=3, column=0, columnspan=2, pady=12, sticky="ew")

        self.qr_label = ttk.Label(left, text="Select or register a student\nto preview QR code", anchor="center", justify="center")
        self.qr_label.grid(row=4, column=0, columnspan=2, pady=10)

        btn_row = ttk.Frame(left)
        btn_row.grid(row=5, column=0, columnspan=2, pady=6, sticky="ew")
        ttk.Button(btn_row, text="View Selected QR", command=self.show_selected_qr).pack(side="left", expand=True, fill="x", padx=(0, 4))
        ttk.Button(btn_row, text="Open QR Folder", command=self.open_qr_folder).pack(side="left", expand=True, fill="x", padx=(4, 0))

        ttk.Button(left, text="Delete Selected Student", command=self.delete_selected_student).grid(
            row=6, column=0, columnspan=2, pady=(8, 0), sticky="ew"
        )

        right = ttk.LabelFrame(self.tab_register, text="Registered Students", padding=10)
        right.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        cols = ("id", "name", "dept", "created")
        self.student_tree = ttk.Treeview(right, columns=cols, show="headings")
        for col, heading, w in [
            ("id", "Student ID", 110),
            ("name", "Full Name", 170),
            ("dept", "Department", 130),
            ("created", "Registered At", 150),
        ]:
            self.student_tree.heading(col, text=heading)
            self.student_tree.column(col, width=w)

        self.student_tree.pack(fill="both", expand=True)
        self.student_tree.bind("<<TreeviewSelect>>", lambda e: self.show_selected_qr())
        self.refresh_students()

    def _generate_qr_file(self, student_id: str) -> str:
        qr_path = os.path.join(QR_FOLDER, f"{student_id}.png")
        qr_img = qrcode.make(student_id)
        qr_img.save(qr_path)
        return qr_path

    def _display_qr_preview(self, qr_path: str):
        if os.path.exists(qr_path):
            preview = Image.open(qr_path).resize((180, 180))
            self.qr_preview_photo = ImageTk.PhotoImage(preview)
            self.qr_label.config(image=self.qr_preview_photo, text="")
        else:
            self.qr_label.config(image="", text="QR image not found")

    def register_student(self):
        student_id = self.entry_id.get().strip()
        name = self.entry_name.get().strip()
        dept = self.entry_dept.get().strip()

        if not student_id or not name or not dept:
            messagebox.showwarning("Missing Info", "Please fill in Student ID, Full Name, and Department.")
            return

        ok, msg = database.add_student(student_id, name, dept)
        if not ok:
            messagebox.showerror("Registration Error", msg)
            return

        qr_path = self._generate_qr_file(student_id)
        self._display_qr_preview(qr_path)

        self.entry_id.delete(0, tk.END)
        self.entry_name.delete(0, tk.END)
        self.entry_dept.delete(0, tk.END)
        self.refresh_students()
        self.refresh_stats()
        messagebox.showinfo("Success", f"{msg}\nQR saved at: {qr_path}")

    def show_selected_qr(self):
        sel = self.student_tree.selection()
        if not sel:
            return
        student_id = str(self.student_tree.item(sel[0], "values")[0])
        qr_path = os.path.join(QR_FOLDER, f"{student_id}.png")
        if not os.path.exists(qr_path):
            qr_path = self._generate_qr_file(student_id)
        self._display_qr_preview(qr_path)

    def open_qr_folder(self):
        os.startfile(os.path.abspath(QR_FOLDER))

    def delete_selected_student(self):
        sel = self.student_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a student first.")
            return
        student_id, name = self.student_tree.item(sel[0], "values")[0], self.student_tree.item(sel[0], "values")[1]
        if not messagebox.askyesno("Confirm Delete", f"Delete {name} ({student_id}) and their attendance logs?"):
            return
        ok, msg = database.delete_student(str(student_id))
        if ok:
            qr_path = os.path.join(QR_FOLDER, f"{student_id}.png")
            if os.path.exists(qr_path):
                os.remove(qr_path)
            self.qr_label.config(image="", text="Select or register a student\nto preview QR code")
            self.refresh_students()
            self.refresh_records()
            self.refresh_stats()
            messagebox.showinfo("Deleted", msg)

    def refresh_students(self):
        for item in self.student_tree.get_children():
            self.student_tree.delete(item)
        for row in database.get_all_students():
            self.student_tree.insert("", "end", values=row)

    # ---------------- TAB 2: SCANNER ----------------
    def build_scan_tab(self):
        frame = ttk.Frame(self.tab_scan, padding=24)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="Live Webcam QR Attendance Scanner",
            font=("Segoe UI", 15, "bold"),
        ).pack(pady=(6, 4))

        ttk.Label(
            frame,
            text="Hold a student's QR code in front of the webcam to mark attendance automatically.\nPress 'q' inside the camera window to stop scanning.",
            justify="center",
        ).pack(pady=8)

        ttk.Button(
            frame,
            text="Start Webcam QR Scanner",
            command=self.start_qr_scanner,
        ).pack(pady=12, ipadx=14, ipady=6)

        ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=18)

        manual_box = ttk.LabelFrame(frame, text="Manual Check-In (Backup Option)", padding=14)
        manual_box.pack(pady=6)

        ttk.Label(manual_box, text="Student ID:").grid(row=0, column=0, padx=6)
        self.manual_id = ttk.Entry(manual_box, width=26)
        self.manual_id.grid(row=0, column=1, padx=6)
        ttk.Button(manual_box, text="Mark Attendance", command=self.manual_mark).grid(row=0, column=2, padx=6)

        self.scan_status = ttk.Label(
            frame,
            text="Status: Ready",
            font=("Segoe UI", 11, "bold"),
            foreground="#1e293b",
        )
        self.scan_status.pack(pady=16)

    def _cutoff(self) -> str:
        val = self.entry_cutoff.get().strip()
        return val if val else database.DEFAULT_CUTOFF_TIME

    def manual_mark(self):
        sid = self.manual_id.get().strip()
        if not sid:
            messagebox.showwarning("Missing ID", "Please enter a Student ID.")
            return
        ok, msg = database.mark_attendance(sid, self._cutoff())
        self.scan_status.config(text=f"Status: {msg}")
        self.manual_id.delete(0, tk.END)
        self.refresh_records()
        self.refresh_stats()
        if ok:
            messagebox.showinfo("Recorded", msg)
        else:
            messagebox.showwarning("Notice", msg)

    def start_qr_scanner(self):
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            messagebox.showerror(
                "Webcam Unavailable",
                "Could not access camera. Use Manual Check-In below or verify camera permissions.",
            )
            return

        detector = cv2.QRCodeDetector()
        last_seen = {}
        banner_text = "Align QR code with camera | Press 'q' to quit"
        banner_color = (255, 255, 255)
        cutoff = self._cutoff()

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            data, bbox, _ = detector.detectAndDecode(frame)
            if data:
                sid = data.strip()
                now = time.time()
                if sid not in last_seen or (now - last_seen[sid] > 3):
                    ok, msg = database.mark_attendance(sid, cutoff)
                    last_seen[sid] = now
                    banner_text = msg
                    banner_color = (0, 255, 120) if ok else (0, 180, 255)
                    self.scan_status.config(text=f"Status: {msg}")
                    self.refresh_records()
                    self.refresh_stats()
                    self.root.update_idletasks()

                if bbox is not None:
                    pts = bbox.astype(int).reshape(-1, 2)
                    for i in range(len(pts)):
                        cv2.line(frame, tuple(pts[i]), tuple(pts[(i + 1) % len(pts)]), banner_color, 3)

            cv2.rectangle(frame, (0, 0), (frame.shape[1], 46), (15, 23, 42), -1)
            cv2.putText(frame, banner_text, (14, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.68, banner_color, 2)

            cv2.imshow("Smart Attendance QR Scanner (Press 'q' to quit)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        cap.release()
        cv2.destroyAllWindows()

    # ---------------- TAB 3: RECORDS ----------------
    def build_records_tab(self):
        bar = ttk.Frame(self.tab_records, padding=10)
        bar.pack(fill="x")

        ttk.Label(bar, text="Date (YYYY-MM-DD):").pack(side="left", padx=(0, 4))
        self.filter_date = ttk.Entry(bar, width=13)
        self.filter_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.filter_date.pack(side="left", padx=(0, 8))

        ttk.Label(bar, text="Status:").pack(side="left", padx=(0, 4))
        self.filter_status = ttk.Combobox(bar, values=["All", "Present", "Late"], width=10, state="readonly")
        self.filter_status.set("All")
        self.filter_status.pack(side="left", padx=(0, 8))

        ttk.Button(bar, text="Apply Filter", command=self.apply_filters).pack(side="left", padx=3)
        ttk.Button(bar, text="All Dates", command=self.show_all_dates).pack(side="left", padx=3)

        ttk.Button(bar, text="Export CSV", command=self.export_csv).pack(side="right", padx=3)
        ttk.Button(bar, text="Delete Record", command=self.delete_record).pack(side="right", padx=3)

        cols = ("rec_id", "date", "time", "id", "name", "dept", "status")
        self.records_tree = ttk.Treeview(self.tab_records, columns=cols, show="headings")
        for col, heading, w in [
            ("rec_id", "ID", 55),
            ("date", "Date", 100),
            ("time", "Time", 90),
            ("id", "Student ID", 110),
            ("name", "Student Name", 180),
            ("dept", "Department", 140),
            ("status", "Status", 90),
        ]:
            self.records_tree.heading(col, text=heading)
            self.records_tree.column(col, width=w)

        self.records_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.refresh_records()

    def apply_filters(self):
        self.refresh_records()
        self.refresh_stats()

    def show_all_dates(self):
        self.filter_date.delete(0, tk.END)
        self.refresh_records()
        self.refresh_stats()

    def refresh_records(self):
        for item in self.records_tree.get_children():
            self.records_tree.delete(item)
        date_val = self.filter_date.get().strip() if hasattr(self, "filter_date") else ""
        status_val = self.filter_status.get() if hasattr(self, "filter_status") else "All"
        for row in database.get_attendance(date_val, status_val):
            self.records_tree.insert("", "end", values=row)

    def delete_record(self):
        sel = self.records_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select an attendance row to delete.")
            return
        rec_id = int(self.records_tree.item(sel[0], "values")[0])
        if messagebox.askyesno("Confirm", "Delete this attendance entry?"):
            if database.delete_attendance_record(rec_id):
                self.refresh_records()
                self.refresh_stats()

    def export_csv(self):
        default_name = f"attendance_{datetime.now().strftime('%Y-%m-%d')}.csv"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv")],
        )
        if not filepath:
            return
        count = database.export_attendance_csv(
            filepath,
            self.filter_date.get().strip(),
            self.filter_status.get(),
        )
        messagebox.showinfo("Exported", f"Saved {count} rows to:\n{filepath}")


if __name__ == "__main__":
    root = tk.Tk()
    app = SmartAttendanceApp(root)
    root.mainloop()