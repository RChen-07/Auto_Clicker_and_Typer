import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from collections.abc import Callable

from pynput import keyboard, mouse


MIN_INTERVAL_MS = 10
MAX_INTERVAL_MS = 3_600_000
ClickStep = tuple[int, int, int]
KEY_ALIASES = {
    "control_l": "ctrl_l",
    "control_r": "ctrl_r",
    "return": "enter",
    "escape": "esc",
    "space": " ",
    "exclam": "!",
    "quotedbl": '"',
    "numbersign": "#",
    "dollar": "$",
    "percent": "%",
    "ampersand": "&",
    "apostrophe": "'",
    "parenleft": "(",
    "parenright": ")",
    "asterisk": "*",
    "plus": "+",
    "comma": ",",
    "minus": "-",
    "period": ".",
    "slash": "/",
    "colon": ":",
    "semicolon": ";",
    "less": "<",
    "equal": "=",
    "greater": ">",
    "question": "?",
    "at": "@",
    "bracketleft": "[",
    "backslash": "\\",
    "bracketright": "]",
    "asciicircum": "^",
    "underscore": "_",
    "grave": "`",
    "braceleft": "{",
    "bar": "|",
    "braceright": "}",
    "asciitilde": "~",
}


def normalize_key(key_name: str) -> str:
    normalized = key_name.lower()
    return KEY_ALIASES.get(normalized, normalized)


def is_interval_input(value: str) -> bool:
    return not value or all("0" <= character <= "9" for character in value)


def key_from_name(key_name: str) -> keyboard.Key | keyboard.KeyCode:
    normalized = normalize_key(key_name)
    if len(normalized) == 1:
        return keyboard.KeyCode.from_char(normalized)

    key = keyboard.Key.__members__.get(normalized)
    if key is None:
        raise ValueError(f"Unsupported keyboard key: {key_name}")
    return key


def validate_interval(value: str) -> int:
    try:
        interval = int(value)
    except ValueError as error:
        raise ValueError("Enter a whole number of milliseconds.") from error

    if not MIN_INTERVAL_MS <= interval <= MAX_INTERVAL_MS:
        raise ValueError(f"Interval must be {MIN_INTERVAL_MS} to {MAX_INTERVAL_MS:,} ms.")
    return interval


def validate_gap(value: str) -> int:
    try:
        gap = int(value)
    except ValueError as error:
        raise ValueError("Enter a whole number of milliseconds.") from error

    if not 0 <= gap <= MAX_INTERVAL_MS:
        raise ValueError(f"Step gap must be 0 to {MAX_INTERVAL_MS:,} ms.")
    return gap


def run_sequence_cycle(
    steps: tuple[ClickStep, ...],
    click_at: Callable[[int, int], None],
    wait: Callable[[float], bool],
) -> bool:
    for x, y, gap_ms in steps:
        click_at(x, y)
        if wait(gap_ms / 1000):
            return False
    return True


class ScreenClicker:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Screen Clicker")
        self.root.geometry("620x760")
        self.root.minsize(540, 660)
        self.root.configure(bg="#171b19")

        self.clicking = False
        self.capture_target: str | None = None
        self.capturing_position = False
        self.steps: list[ClickStep] = []
        self.hotkey_down = False
        self.action_count = 0
        self.stop_event = threading.Event()
        self.mouse_controller = mouse.Controller()
        self.keyboard_controller = keyboard.Controller()
        self.hotkey = "f6"

        self.interval_var = tk.StringVar(value="100")
        self.action_var = tk.StringVar(value="Mouse click")
        self.button_var = tk.StringVar(value="Left")
        self.target_key_var = tk.StringVar(value="A")
        self.hotkey_var = tk.StringVar(value="F6")
        self.status_var = tk.StringVar(value="READY")
        self.activity_var = tk.StringVar(value="READY  |  PRESS F6 TO START")
        self.count_var = tk.StringVar(value="0")

        self._configure_styles()
        self._build_ui()
        self.root.bind_all("<KeyPress>", self._capture_key)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self.listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self.listener.start()

    def _configure_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Clicker.TCombobox",
            fieldbackground="#242a26",
            background="#242a26",
            foreground="#f0f2ec",
            arrowcolor="#b7c2ba",
            bordercolor="#39443d",
            padding=8,
        )
        style.map(
            "Clicker.TCombobox",
            fieldbackground=[("readonly", "#242a26")],
            foreground=[("readonly", "#f0f2ec")],
        )

    def _build_ui(self) -> None:
        page = tk.Frame(self.root, bg="#171b19", padx=30, pady=25)
        page.pack(fill="both", expand=True)

        heading = tk.Frame(page, bg="#171b19")
        heading.pack(fill="x", pady=(0, 24))
        tk.Label(
            heading,
            text="SCREEN CLICKER",
            bg="#171b19",
            fg="#f0f2ec",
            font=("Segoe UI", 21, "bold"),
        ).pack(anchor="w")
        tk.Label(
            heading,
            text="AUTOMATION / WINDOWS",
            bg="#171b19",
            fg="#94a198",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(4, 0))

        settings = tk.Frame(
            page,
            bg="#202622",
            highlightthickness=1,
            highlightbackground="#343e37",
            padx=20,
            pady=18,
        )
        settings.pack(fill="x")
        self.settings_panel = settings

        self._section_label(settings, "CLICK SETTINGS").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 16)
        )
        self._field_label(settings, "Interval").grid(row=1, column=0, sticky="w")
        interval_row = tk.Frame(settings, bg="#202622")
        interval_row.grid(row=1, column=1, sticky="ew")
        self.interval_entry = tk.Entry(
            interval_row,
            textvariable=self.interval_var,
            validate="key",
            validatecommand=(self.root.register(is_interval_input), "%P"),
            bg="#242a26",
            fg="#f0f2ec",
            insertbackground="#d5f36a",
            relief="flat",
            font=("Segoe UI", 11),
            highlightthickness=1,
            highlightbackground="#39443d",
            highlightcolor="#d5f36a",
        )
        self.interval_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        tk.Label(
            interval_row,
            text="ms",
            bg="#202622",
            fg="#a9b4ac",
            font=("Segoe UI", 10),
        ).pack(side="left")

        self._field_label(settings, "Action").grid(row=2, column=0, sticky="w", pady=(17, 0))
        self.action_picker = ttk.Combobox(
            settings,
            textvariable=self.action_var,
            values=("Mouse click", "Mouse sequence", "Keyboard key"),
            state="readonly",
            style="Clicker.TCombobox",
            font=("Segoe UI", 10),
        )
        self.action_picker.grid(row=2, column=1, sticky="ew", pady=(17, 0))
        self.action_picker.bind("<<ComboboxSelected>>", self._update_action_settings)

        self.mouse_button_label = self._field_label(settings, "Mouse button")
        self.mouse_button_label.grid(row=3, column=0, sticky="w", pady=(17, 0))
        self.button_picker = ttk.Combobox(
            settings,
            textvariable=self.button_var,
            values=("Left", "Right", "Middle"),
            state="readonly",
            style="Clicker.TCombobox",
            font=("Segoe UI", 10),
        )
        self.button_picker.grid(row=3, column=1, sticky="ew", pady=(17, 0))

        self.target_key_label = self._field_label(settings, "Keyboard key")
        self.target_key_label.grid(row=4, column=0, sticky="w", pady=(17, 0))
        self.target_key_button = tk.Button(
            settings,
            textvariable=self.target_key_var,
            command=self._begin_target_capture,
            bg="#242a26",
            fg="#d5f36a",
            activebackground="#303a32",
            activeforeground="#e5f9a1",
            relief="flat",
            padx=14,
            pady=7,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self.target_key_button.grid(row=4, column=1, sticky="w", pady=(17, 0))

        settings.grid_columnconfigure(1, weight=1)
        self._build_sequence_ui(page)

        hotkey_row = tk.Frame(page, bg="#171b19")
        hotkey_row.pack(fill="x", pady=(22, 20))
        hotkey_text = tk.Frame(hotkey_row, bg="#171b19")
        hotkey_text.pack(side="left", fill="x", expand=True)
        self._field_label(hotkey_text, "Global toggle key").pack(anchor="w")
        tk.Label(
            hotkey_text,
            text="Press it from any window to start or stop",
            bg="#171b19",
            fg="#94a198",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(3, 0))
        self.hotkey_button = tk.Button(
            hotkey_row,
            textvariable=self.hotkey_var,
            command=self._begin_hotkey_capture,
            bg="#242a26",
            fg="#d5f36a",
            activebackground="#303a32",
            activeforeground="#e5f9a1",
            relief="flat",
            padx=18,
            pady=9,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self.hotkey_button.pack(side="right")

        self.action_button = tk.Button(
            page,
            text="START CLICKING",
            command=self.toggle_clicking,
            bg="#d5f36a",
            fg="#1a2118",
            activebackground="#e2f995",
            activeforeground="#1a2118",
            relief="flat",
            pady=13,
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
        )
        self.action_button.pack(fill="x")

        self.activity_banner = tk.Label(
            page,
            textvariable=self.activity_var,
            bg="#263329",
            fg="#d5f36a",
            pady=10,
            font=("Segoe UI", 12, "bold"),
        )
        self.activity_banner.pack(fill="x", pady=(0, 8))

        footer = tk.Frame(page, bg="#171b19")
        footer.pack(fill="x", pady=(20, 0))
        status = tk.Frame(footer, bg="#171b19")
        status.pack(side="left")
        tk.Label(
            status,
            textvariable=self.status_var,
            bg="#171b19",
            fg="#d5f36a",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            status,
            text="STATUS",
            bg="#171b19",
            fg="#849087",
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(3, 0))
        counter = tk.Frame(footer, bg="#171b19")
        counter.pack(side="right")
        tk.Label(
            counter,
            textvariable=self.count_var,
            bg="#171b19",
            fg="#f0f2ec",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="e")
        tk.Label(
            counter,
            text="ACTIONS",
            bg="#171b19",
            fg="#849087",
            font=("Segoe UI", 8),
        ).pack(anchor="e")

        self._update_action_settings()

    def _build_sequence_ui(self, page: tk.Frame) -> None:
        self.steps_panel = tk.Frame(
            page,
            bg="#202622",
            highlightthickness=1,
            highlightbackground="#343e37",
            padx=16,
            pady=14,
        )
        panel_heading = tk.Frame(self.steps_panel, bg="#202622")
        panel_heading.pack(fill="x", pady=(0, 10))
        self._section_label(panel_heading, "CLICK ORDER").pack(side="left")
        tk.Button(
            panel_heading,
            text="ADD POSITION / F8",
            command=self._begin_position_capture,
            bg="#303a32",
            fg="#d5f36a",
            activebackground="#3c493e",
            activeforeground="#e5f9a1",
            relief="flat",
            padx=10,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side="right")

        list_frame = tk.Frame(self.steps_panel, bg="#202622")
        list_frame.pack(fill="x")
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        self.steps_list = tk.Listbox(
            list_frame,
            height=4,
            bg="#242a26",
            fg="#f0f2ec",
            selectbackground="#46563b",
            selectforeground="#ffffff",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#39443d",
            font=("Consolas", 10),
            activestyle="none",
            exportselection=False,
            yscrollcommand=scrollbar.set,
        )
        scrollbar.configure(command=self.steps_list.yview)
        self.steps_list.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")

        step_actions = tk.Frame(self.steps_panel, bg="#202622")
        step_actions.pack(fill="x", pady=(9, 0))
        for label, command in (
            ("REMOVE", self._remove_step),
            ("MOVE UP", lambda: self._move_step(-1)),
            ("MOVE DOWN", lambda: self._move_step(1)),
            ("SET GAP", self._edit_step_gap),
        ):
            tk.Button(
                step_actions,
                text=label,
                command=command,
                bg="#303a32",
                fg="#e4e9e2",
                activebackground="#3c493e",
                activeforeground="#ffffff",
                relief="flat",
                padx=8,
                pady=6,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
            ).pack(side="left", padx=(0, 6))
        tk.Label(
            self.steps_panel,
            text="Move the cursor to a target, then press F8 to add it. Gap is the wait after that click.",
            bg="#202622",
            fg="#94a198",
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(9, 0))

    @staticmethod
    def _section_label(parent: tk.Widget, text: str) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg="#202622",
            fg="#d5f36a",
            font=("Segoe UI", 9, "bold"),
        )

    @staticmethod
    def _field_label(parent: tk.Widget, text: str) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=parent.cget("bg"),
            fg="#e4e9e2",
            font=("Segoe UI", 10),
        )

    def _begin_hotkey_capture(self) -> None:
        self.capture_target = "hotkey"
        self.hotkey_var.set("PRESS KEY")
        self.hotkey_button.configure(fg="#ffffff")
        self.interval_entry.configure(state="disabled")
        self.hotkey_button.focus_set()

    def _begin_target_capture(self) -> None:
        self.capture_target = "target"
        self.target_key_var.set("PRESS KEY")
        self.target_key_button.configure(fg="#ffffff")
        self.interval_entry.configure(state="disabled")
        self.target_key_button.focus_set()

    def _capture_key(self, event: tk.Event) -> str | None:
        if self.capture_target is None:
            return None
        target = self.capture_target
        self.capture_target = None
        normalized = normalize_key(event.keysym)
        if target == "hotkey":
            self.hotkey = normalized
            self.hotkey_var.set(self._format_key_name(normalized))
            self.hotkey_button.configure(fg="#d5f36a")
        else:
            try:
                key_from_name(normalized)
            except ValueError as error:
                self.target_key_var.set("A")
                self.target_key_button.configure(fg="#d5f36a")
                self._restore_interval_entry()
                messagebox.showerror("Unsupported key", str(error), parent=self.root)
                return "break"
            self.target_key_var.set(self._format_key_name(normalized))
            self.target_key_button.configure(fg="#d5f36a")
        self._restore_interval_entry()
        self.hotkey_down = normalized == self.hotkey
        return "break"

    def _restore_interval_entry(self) -> None:
        self.interval_entry.configure(state="disabled" if self.clicking else "normal")

    @staticmethod
    def _format_key_name(key_name: str) -> str:
        return key_name.upper() if key_name.isalnum() else key_name

    def _update_action_settings(self, _event: tk.Event | None = None) -> None:
        action = self.action_var.get()
        if action in ("Mouse click", "Mouse sequence"):
            self.mouse_button_label.grid()
            self.button_picker.grid()
            self.target_key_label.grid_remove()
            self.target_key_button.grid_remove()
        else:
            self.mouse_button_label.grid_remove()
            self.button_picker.grid_remove()
            self.target_key_label.grid()
            self.target_key_button.grid()
        if action == "Mouse sequence":
            self.steps_panel.pack(fill="x", pady=(16, 0), after=self.settings_panel)
        else:
            self.steps_panel.pack_forget()

    def _begin_position_capture(self) -> None:
        self.capturing_position = True
        self.status_var.set("MOVE CURSOR, PRESS F8")

    def _capture_position_from_hotkey(self) -> None:
        self.capturing_position = False
        x, y = self.mouse_controller.position
        self.root.after(0, self._add_position, x, y)

    def _add_position(self, x: int, y: int) -> None:
        try:
            gap_ms = validate_interval(self.interval_var.get())
        except ValueError:
            gap_ms = 100
        self.steps.append((x, y, gap_ms))
        self._refresh_steps(len(self.steps) - 1)
        self.status_var.set(f"POSITION {len(self.steps)} ADDED")

    def _refresh_steps(self, selected_index: int | None = None) -> None:
        self.steps_list.delete(0, tk.END)
        for index, (x, y, gap_ms) in enumerate(self.steps, start=1):
            self.steps_list.insert(
                tk.END,
                f"{index:02d}  |  X {x:>5}  Y {y:>5}  |  wait {gap_ms} ms",
            )
        if selected_index is not None and self.steps:
            selected_index = min(max(selected_index, 0), len(self.steps) - 1)
            self.steps_list.selection_set(selected_index)
            self.steps_list.activate(selected_index)

    def _selected_step_index(self) -> int | None:
        selection = self.steps_list.curselection()
        return selection[0] if selection else None

    def _remove_step(self) -> None:
        index = self._selected_step_index()
        if index is None:
            return
        self.steps.pop(index)
        self._refresh_steps(index)

    def _move_step(self, offset: int) -> None:
        index = self._selected_step_index()
        if index is None:
            return
        new_index = index + offset
        if not 0 <= new_index < len(self.steps):
            return
        self.steps[index], self.steps[new_index] = self.steps[new_index], self.steps[index]
        self._refresh_steps(new_index)

    def _edit_step_gap(self) -> None:
        index = self._selected_step_index()
        if index is None:
            return
        gap_ms = simpledialog.askinteger(
            "Step gap",
            "Milliseconds to wait after this click:",
            initialvalue=self.steps[index][2],
            minvalue=0,
            maxvalue=MAX_INTERVAL_MS,
            parent=self.root,
        )
        if gap_ms is None:
            return
        gap_ms = validate_gap(str(gap_ms))
        x, y, _ = self.steps[index]
        self.steps[index] = (x, y, gap_ms)
        self._refresh_steps(index)

    @staticmethod
    def _pynput_key_name(key: keyboard.Key | keyboard.KeyCode) -> str | None:
        if isinstance(key, keyboard.KeyCode):
            return normalize_key(key.char) if key.char else None
        return normalize_key(key.name) if key.name else None

    def _on_key_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        key_name = self._pynput_key_name(key)
        if self.capturing_position:
            if key_name == "f8":
                self._capture_position_from_hotkey()
            return
        if self.capture_target is not None or self.hotkey_down:
            return
        if key_name == self.hotkey:
            self.hotkey_down = True
            self.root.after(0, self.toggle_clicking)

    def _on_key_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if self._pynput_key_name(key) == self.hotkey:
            self.hotkey_down = False

    def toggle_clicking(self) -> None:
        if self.clicking:
            self.stop_clicking()
        else:
            self.start_clicking()

    def start_clicking(self) -> None:
        action = self.action_var.get()
        if action == "Mouse sequence":
            interval = 0
        else:
            try:
                interval = validate_interval(self.interval_var.get())
            except ValueError as error:
                self.status_var.set("CHECK INTERVAL")
                messagebox.showerror("Invalid interval", str(error), parent=self.root)
                return

        sequence: tuple[ClickStep, ...] = ()
        if action in ("Mouse click", "Mouse sequence"):
            target = {
                "Left": mouse.Button.left,
                "Right": mouse.Button.right,
                "Middle": mouse.Button.middle,
            }[self.button_var.get()]
            if action == "Mouse sequence":
                if not self.steps:
                    self.status_var.set("ADD POSITIONS")
                    messagebox.showerror(
                        "No positions",
                        "Add at least one screen position to the click order.",
                        parent=self.root,
                    )
                    return
                sequence = tuple(self.steps)
        else:
            try:
                target = key_from_name(self.target_key_var.get())
            except ValueError as error:
                self.status_var.set("CHECK KEY")
                messagebox.showerror("Invalid key", str(error), parent=self.root)
                return
            if normalize_key(self.target_key_var.get()) == self.hotkey:
                self.status_var.set("KEY CONFLICT")
                messagebox.showerror(
                    "Key conflict",
                    "The repeated key cannot also be the global toggle key.",
                    parent=self.root,
                )
                return

        self.clicking = True
        self.stop_event.clear()
        self.interval_entry.configure(state="disabled")
        self.status_var.set("CLICKING")
        self._set_activity_running(True)
        self.action_button.configure(
            text="STOP CLICKING",
            bg="#ff796c",
            activebackground="#ff988e",
        )
        threading.Thread(
            target=self._click_loop,
            args=(interval, action, target, sequence),
            daemon=True,
        ).start()

    def stop_clicking(self) -> None:
        self.clicking = False
        self.stop_event.set()
        self.interval_entry.configure(state="normal")
        self.status_var.set("READY")
        self._set_activity_running(False)
        self.action_button.configure(
            text="START CLICKING",
            bg="#d5f36a",
            activebackground="#e2f995",
        )

    def _set_activity_running(self, running: bool) -> None:
        if running:
            self.activity_var.set(f"RUNNING  |  PRESS {self.hotkey_var.get()} TO STOP")
            self.activity_banner.configure(bg="#542d2a", fg="#ff9b8f")
            self.root.title("RUNNING - Screen Clicker")
        else:
            self.activity_var.set(f"READY  |  PRESS {self.hotkey_var.get()} TO START")
            self.activity_banner.configure(bg="#263329", fg="#d5f36a")
            self.root.title("Screen Clicker")

    def _click_loop(
        self,
        interval: int,
        action: str,
        target: mouse.Button | keyboard.Key | keyboard.KeyCode,
        sequence: tuple[ClickStep, ...],
    ) -> None:
        while not self.stop_event.is_set():
            try:
                if action == "Mouse sequence":
                    if not isinstance(target, mouse.Button):
                        raise TypeError("Mouse sequence requires a mouse button.")
                    completed = run_sequence_cycle(
                        sequence,
                        lambda x, y: self._click_position(x, y, target),
                        self.stop_event.wait,
                    )
                    if not completed:
                        return
                    continue
                if action == "Mouse click":
                    self.mouse_controller.click(target)
                else:
                    self.keyboard_controller.press(target)
                    self.keyboard_controller.release(target)
            except Exception as error:
                self.root.after(0, self._click_failed, str(error))
                return
            self._record_action()
            if self.stop_event.wait(interval / 1000):
                break

    def _click_position(self, x: int, y: int, button: mouse.Button) -> None:
        self.mouse_controller.position = (x, y)
        self.mouse_controller.click(button)
        self._record_action()

    def _record_action(self) -> None:
        self.action_count += 1
        self.root.after(0, self.count_var.set, str(self.action_count))

    def _click_failed(self, message: str) -> None:
        self.stop_clicking()
        self.status_var.set("CLICK FAILED")
        self.activity_var.set("CLICK FAILED  |  CHECK THE ERROR")
        self.activity_banner.configure(bg="#59451f", fg="#ffd27a")
        messagebox.showerror("Click failed", message, parent=self.root)

    def _close(self) -> None:
        self.stop_event.set()
        self.listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    app_root = tk.Tk()
    ScreenClicker(app_root)
    app_root.mainloop()