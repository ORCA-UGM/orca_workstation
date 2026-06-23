import socket
import time
import threading
import queue
from collections import deque
import tkinter as tk
from tkinter import ttk

import matplotlib
matplotlib.use('TkAgg')
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


class ROVTeleopGCSGUI:
    def __init__(self):
        # =========================
        # Network configuration
        # =========================
        self.tcp_host = '192.168.137.113'  # Ganti sesuai IP Jetson
        self.tcp_port = 5000
        self.recv_buffer_size = 2048
        self.publish_hz = 50.0
        self.reconnect_interval = 1.0

        # =========================
        # Control configuration
        # =========================
        self.step_pwm = 10
        self.pwm_min = 1160
        self.pwm_max = 1840
        self.neutral_pwm = 1500

        # =========================
        # Runtime state
        # =========================
        self.running = True
        self.connected = False
        self.sock = None
        self.telemetry_buffer = ''
        self.next_reconnect_time = 0.0

        self.state_lock = threading.Lock()
        self.gui_queue = queue.Queue(maxsize=1000)

        # =========================
        # Control state
        # =========================
        self.axis_pwm = {
            'forward': 1500,
            'lateral': 1500,
            'throttle': 1500,
            'yaw': 1500,
        }
        self.axis_dir = {
            'forward': 0,
            'lateral': 0,
            'throttle': 0,
            'yaw': 0,
        }
        self.arm_toggle = 'disarm'
        self.control_modes = ['MANUAL', 'ALT_HOLD']
        self.control_mode_idx = 0
        self.gripper_states = ['open_right', 'close', 'open_left']
        self.gripper_idx = 1
        self.heartbeat_counter = 0
        self.sent_heartbeat_time = {}

        self.last_tx_status = {
            'forward': 1500,
            'lateral': 1500,
            'throttle': 1500,
            'yaw': 1500,
            'arm_mode': 'disarm',
            'control_mode': 'MANUAL',
            'gripper_mode': 'close',
            'heartbeat': 0,
            'raw_frame': '',
        }

        self.last_rx_status = {
            'depth': 0.0,
            'pressure': 0.0,
            'roll_spd': 0.0,
            'pitch_spd': 0.0,
            'yaw_spd': 0.0,
            'roll': 0.0,
            'pitch': 0.0,
            'yaw': 0.0,
            'hb_echo': 0,
            'hb_age_ms': 0.0,
            'missed_pct': 0.0,
            'failsafe_flag': 0,
            'rtt_ms': 0.0,
        }

        # =========================
        # History for plots
        # =========================
        self.max_points = 600
        self.plot_window_sec = 20.0
        self.start_time = time.monotonic()
        self.hist_t = deque(maxlen=self.max_points)
        self.hist_depth = deque(maxlen=self.max_points)
        self.hist_pressure = deque(maxlen=self.max_points)
        self.hist_rtt = deque(maxlen=self.max_points)
        self.hist_hb_age = deque(maxlen=self.max_points)
        self.hist_roll = deque(maxlen=self.max_points)
        self.hist_pitch = deque(maxlen=self.max_points)
        self.hist_yaw = deque(maxlen=self.max_points)

        # =========================
        # GUI state
        # =========================
        self.fullscreen = False
        self.plot_enabled = True
        self.last_plot_sample_time = 0.0
        self.plot_sample_interval = 0.05  # Sample grafik 20 Hz agar tetap ringan
        self.plot_redraw_interval_ms = 50  # Redraw grafik 20 Hz, fixed axis, tanpa auto-scale

        self.root = tk.Tk()
        self.root.title('ORCA GCS GUI - ROV Guard Dashboard')
        self.root.geometry('1400x900')
        self.root.minsize(1100, 700)
        self.root.configure(bg='#f4f7fb')
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)

        # Keyboard binding
        self.root.bind('<KeyPress>', self.on_key_press)
        self.root.bind('<KeyRelease>', self.on_key_release)
        self.root.bind('<F11>', self.toggle_fullscreen)
        self.root.bind('<Escape>', self.exit_fullscreen)

        self.build_gui()
        self.root.focus_set()

        self.net_thread = threading.Thread(target=self.network_loop, daemon=True)
        self.net_thread.start()

        self.root.after(10, self.process_gui_queue)
        self.root.after(20, self.update_gui_labels)
        self.root.after(self.plot_redraw_interval_ms, self.update_plots)

    # ==========================================================
    # GUI construction
    # ==========================================================
    def build_gui(self):
        # ======================================================
        # Light dashboard style adapted from the reference GCS:
        # white card panels, soft background, status badges,
        # compact metrics, and tabbed dashboard/log layout.
        # ======================================================
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except Exception:
            pass

        self.COLOR_BG = '#f4f7fb'
        self.COLOR_CARD = '#ffffff'
        self.COLOR_BORDER = '#d5dce8'
        self.COLOR_TEXT = '#1f2937'
        self.COLOR_MUTED = '#667085'
        self.COLOR_BLUE = '#2563eb'
        self.COLOR_OK_TEXT = '#067647'
        self.COLOR_OK_BG = '#ecfdf3'
        self.COLOR_OK_BORDER = '#75e0a7'
        self.COLOR_WARN_TEXT = '#b54708'
        self.COLOR_WARN_BG = '#fffaeb'
        self.COLOR_ERR_TEXT = '#b42318'
        self.COLOR_ERR_BG = '#fff1f3'
        self.COLOR_ERR_BORDER = '#fda29b'

        self.root.configure(bg=self.COLOR_BG)

        style.configure('TFrame', background=self.COLOR_BG)
        style.configure('Card.TFrame', background=self.COLOR_CARD)
        style.configure(
            'Card.TLabelframe',
            background=self.COLOR_CARD,
            foreground='#344054',
            bordercolor=self.COLOR_BORDER,
            relief='solid'
        )
        style.configure(
            'Card.TLabelframe.Label',
            background=self.COLOR_BG,
            foreground='#344054',
            font=('Segoe UI', 10, 'bold')
        )
        style.configure('TLabel', background=self.COLOR_BG, foreground=self.COLOR_TEXT, font=('Segoe UI', 10))
        style.configure('Card.TLabel', background=self.COLOR_CARD, foreground=self.COLOR_TEXT, font=('Segoe UI', 10))
        style.configure('Muted.TLabel', background=self.COLOR_CARD, foreground=self.COLOR_MUTED, font=('Segoe UI', 9))
        style.configure('Title.TLabel', background=self.COLOR_BG, foreground='#111827', font=('Segoe UI', 16, 'bold'))
        style.configure('Subtitle.TLabel', background=self.COLOR_BG, foreground=self.COLOR_MUTED, font=('Segoe UI', 9))
        style.configure('Metric.TLabel', background=self.COLOR_CARD, foreground='#111827', font=('Consolas', 11, 'bold'))
        style.configure('PanelTitle.TLabel', background=self.COLOR_CARD, foreground=self.COLOR_MUTED, font=('Segoe UI', 9, 'bold'))

        style.configure(
            'Primary.TButton',
            font=('Segoe UI', 9, 'bold'),
            foreground='#ffffff',
            background=self.COLOR_BLUE,
            bordercolor='#1d4ed8',
            padding=(8, 5)
        )
        style.map('Primary.TButton', background=[('active', '#1d4ed8'), ('pressed', '#1e40af')])

        style.configure(
            'Soft.TButton',
            font=('Segoe UI', 9),
            foreground=self.COLOR_TEXT,
            background='#ffffff',
            bordercolor='#aeb8c8',
            padding=(8, 5)
        )
        style.map('Soft.TButton', background=[('active', '#edf3ff'), ('pressed', '#dbeafe')])

        style.configure(
            'Danger.TButton',
            font=('Segoe UI', 9, 'bold'),
            foreground=self.COLOR_ERR_TEXT,
            background='#fff5f5',
            bordercolor='#f5a5a0',
            padding=(8, 5)
        )
        style.map('Danger.TButton', background=[('active', '#fee4e2'), ('pressed', '#fecaca')])

        style.configure(
            'Horizontal.TProgressbar',
            background=self.COLOR_BLUE,
            troughcolor='#ffffff',
            bordercolor='#c7d0df',
            lightcolor=self.COLOR_BLUE,
            darkcolor=self.COLOR_BLUE
        )

        style.configure('TNotebook', background=self.COLOR_BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=(14, 7), font=('Segoe UI', 9), background='#e9eef6', foreground='#344054')
        style.map('TNotebook.Tab', background=[('selected', '#ffffff')], foreground=[('selected', '#111827')])

        main = ttk.Frame(self.root, padding=(12, 10, 12, 10))
        main.pack(fill='both', expand=True)

        # =========================
        # Header
        # =========================
        header = ttk.Frame(main)
        header.pack(fill='x', pady=(0, 8))

        title_block = ttk.Frame(header)
        title_block.pack(side='left', fill='x', expand=True)

        ttk.Label(
            title_block,
            text='ORCA Ground Control Station',
            style='Title.TLabel'
        ).pack(anchor='w')

        ttk.Label(
            title_block,
            text='ROV-Guard | Tethered Teleoperation, Telemetry, and Fail-Safe Monitoring',
            style='Subtitle.TLabel'
        ).pack(anchor='w', pady=(2, 0))

        header_badges = ttk.Frame(header)
        header_badges.pack(side='right')

        self.status_label = self.make_badge(header_badges, 'DISCONNECTED', 'error', width=15)
        self.status_label.pack(side='left', padx=(4, 0))

        self.failsafe_label = self.make_badge(header_badges, 'FAILSAFE: 0', 'ok', width=13)
        self.failsafe_label.pack(side='left', padx=(6, 0))

        # =========================
        # Connection summary card
        # =========================
        conn_frame = ttk.LabelFrame(main, text='TCP Link', style='Card.TLabelframe', padding=(10, 8))
        conn_frame.pack(fill='x', pady=(0, 8))

        self.host_var = tk.StringVar(value=self.tcp_host)
        self.port_var = tk.StringVar(value=str(self.tcp_port))

        ttk.Label(conn_frame, text='Jetson Host', style='Card.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(conn_frame, textvariable=self.host_var, style='Metric.TLabel').grid(row=0, column=1, sticky='w', padx=(6, 18))

        ttk.Label(conn_frame, text='Port', style='Card.TLabel').grid(row=0, column=2, sticky='w')
        ttk.Label(conn_frame, textvariable=self.port_var, style='Metric.TLabel').grid(row=0, column=3, sticky='w', padx=(6, 18))

        self.link_rtt_badge = self.make_badge(conn_frame, 'RTT: - ms', 'warn', width=13)
        self.link_rtt_badge.grid(row=0, column=4, sticky='w', padx=(0, 8))

        self.link_hb_badge = self.make_badge(conn_frame, 'HB Age: - ms', 'warn', width=15)
        self.link_hb_badge.grid(row=0, column=5, sticky='w', padx=(0, 8))

        self.link_missed_badge = self.make_badge(conn_frame, 'Missed: - %', 'warn', width=13)
        self.link_missed_badge.grid(row=0, column=6, sticky='w', padx=(0, 8))

        self.link_note_var = tk.StringVar(value='Keyboard control active. Use NEUTRAL before handling the vehicle physically.')
        ttk.Label(conn_frame, textvariable=self.link_note_var, style='Muted.TLabel').grid(row=1, column=0, columnspan=7, sticky='w', pady=(8, 0))
        conn_frame.columnconfigure(7, weight=1)

        # =========================
        # Tabs
        # =========================
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill='both', expand=True)

        dashboard_tab = ttk.Frame(self.tabs, padding=8)
        log_tab = ttk.Frame(self.tabs, padding=8)

        self.tabs.add(dashboard_tab, text='Dashboard')
        self.tabs.add(log_tab, text='Frames / Log')

        # =========================
        # Dashboard top cards
        # =========================
        top = ttk.Frame(dashboard_tab)
        top.pack(fill='x')

        tx_frame = ttk.LabelFrame(top, text='Transmitted Command (TX)', style='Card.TLabelframe', padding=(10, 8))
        tx_frame.pack(side='left', fill='both', expand=True, padx=(0, 6))

        rx_frame = ttk.LabelFrame(top, text='Received Telemetry (RX)', style='Card.TLabelframe', padding=(10, 8))
        rx_frame.pack(side='left', fill='both', expand=True, padx=6)

        mon_frame = ttk.LabelFrame(top, text='Connection Monitoring', style='Card.TLabelframe', padding=(10, 8))
        mon_frame.pack(side='left', fill='both', expand=True, padx=(6, 0))

        # TX display
        self.tx_vars = {k: tk.StringVar(value='-') for k in [
            'forward', 'lateral', 'throttle', 'yaw',
            'arm_mode', 'control_mode', 'gripper_mode', 'heartbeat', 'raw_frame'
        ]}
        self.tx_bars = {}

        for i, key in enumerate(['forward', 'lateral', 'throttle', 'yaw']):
            self.add_progress_metric(
                tx_frame,
                row=i,
                label=key.capitalize(),
                variable=self.tx_vars[key],
                bar_key=key
            )

        mode_row = ttk.Frame(tx_frame, style='Card.TFrame')
        mode_row.grid(row=4, column=0, columnspan=3, sticky='ew', pady=(8, 0))
        mode_row.columnconfigure((0, 1, 2), weight=1)

        self.arm_chip = self.make_badge(mode_row, 'ARM: disarm', 'warn')
        self.arm_chip.grid(row=0, column=0, sticky='ew', padx=(0, 4))

        self.mode_chip = self.make_badge(mode_row, 'MODE: MANUAL', 'ok')
        self.mode_chip.grid(row=0, column=1, sticky='ew', padx=4)

        self.gripper_chip = self.make_badge(mode_row, 'GRIPPER: close', 'ok')
        self.gripper_chip.grid(row=0, column=2, sticky='ew', padx=(4, 0))

        ttk.Label(tx_frame, text='Heartbeat', style='Card.TLabel').grid(row=5, column=0, sticky='w', pady=(8, 2))
        ttk.Label(tx_frame, textvariable=self.tx_vars['heartbeat'], style='Metric.TLabel').grid(row=5, column=1, sticky='w', padx=6, pady=(8, 2))
        tx_frame.columnconfigure(2, weight=1)

        # RX display
        self.rx_vars = {k: tk.StringVar(value='-') for k in [
            'depth', 'pressure', 'roll', 'pitch', 'yaw',
            'roll_spd', 'pitch_spd', 'yaw_spd'
        ]}

        rx_items = [
            ('Depth (m)', 'depth'),
            ('Pressure (mbar)', 'pressure'),
            ('Roll (deg)', 'roll'),
            ('Pitch (deg)', 'pitch'),
            ('Yaw (deg)', 'yaw'),
            ('Roll Speed', 'roll_spd'),
            ('Pitch Speed', 'pitch_spd'),
            ('Yaw Speed', 'yaw_spd'),
        ]
        for i, (label, key) in enumerate(rx_items):
            self.add_metric_row(rx_frame, i, label, self.rx_vars[key])

        # Monitoring display
        self.mon_vars = {k: tk.StringVar(value='-') for k in [
            'rtt_ms', 'hb_age_ms', 'missed_pct', 'hb_echo', 'raw_frame'
        ]}

        mon_items = [
            ('RTT (ms)', 'rtt_ms'),
            ('Heartbeat Age (ms)', 'hb_age_ms'),
            ('Missed (%)', 'missed_pct'),
            ('HB Echo', 'hb_echo'),
        ]
        for i, (label, key) in enumerate(mon_items):
            self.add_metric_row(mon_frame, i, label, self.mon_vars[key])

        button_row = ttk.Frame(mon_frame, style='Card.TFrame')
        button_row.grid(row=4, column=0, columnspan=2, sticky='ew', pady=(12, 0))

        ttk.Button(button_row, text='ARM / DISARM (J)', style='Primary.TButton', command=self.toggle_arm).pack(side='left', padx=(0, 4))
        ttk.Button(button_row, text='MODE (K)', style='Soft.TButton', command=self.toggle_mode).pack(side='left', padx=4)
        ttk.Button(button_row, text='GRIPPER', style='Soft.TButton', command=self.cycle_gripper).pack(side='left', padx=4)
        ttk.Button(button_row, text='NEUTRAL', style='Danger.TButton', command=self.reset_motion_to_neutral).pack(side='left', padx=4)
        ttk.Button(button_row, text='PLOT ON/OFF', style='Soft.TButton', command=self.toggle_plot).pack(side='left', padx=4)

        # =========================
        # Keyboard mapping card
        # =========================
        help_frame = ttk.LabelFrame(dashboard_tab, text='Keyboard Mapping', style='Card.TLabelframe', padding=(10, 8))
        help_frame.pack(fill='x', pady=8)

        ttk.Label(
            help_frame,
            text='W/S: Forward | A/D: Lateral | Arrow Left/Right: Yaw | Arrow Up/Down: Throttle | J: Arm | K: Mode | R/C/L: Gripper | F11: Fullscreen | Esc: Exit Fullscreen',
            style='Card.TLabel'
        ).pack(anchor='w')

        # =========================
        # Plot card
        # =========================
        plot_frame = ttk.LabelFrame(dashboard_tab, text='Orientation Graph', style='Card.TLabelframe', padding=(10, 8))
        plot_frame.pack(fill='both', expand=True)

        self.fig = Figure(figsize=(12, 5), dpi=90, facecolor=self.COLOR_CARD)
        self.ax_att = self.fig.add_subplot(111)

        self.line_roll, = self.ax_att.plot([], [], label='Roll')
        self.line_pitch, = self.ax_att.plot([], [], label='Pitch')
        self.line_yaw, = self.ax_att.plot([], [], label='Yaw')

        self.ax_att.set_title('Orientation vs Time')
        self.ax_att.set_xlabel('Time (s)')
        self.ax_att.set_ylabel('deg')
        self.ax_att.grid(True, alpha=0.3)
        self.ax_att.legend(loc='upper right')

        # Fixed Y-axis, tanpa auto-scale
        # Data roll, pitch, yaw berada pada rentang -180 sampai 180 derajat
        self.ax_att.set_ylim(-180, 180)
        self.ax_att.set_yticks([-180, -120, -60, 0, 60, 120, 180])

        self.fig.subplots_adjust(
            left=0.08,
            right=0.98,
            top=0.88,
            bottom=0.16
        )

        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().configure(bg=self.COLOR_CARD, highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # =========================
        # Log tab
        # =========================
        log_top = ttk.LabelFrame(log_tab, text='Frame Monitor', style='Card.TLabelframe', padding=(10, 8))
        log_top.pack(fill='x', pady=(0, 8))

        ttk.Label(log_top, text='Last TX Frame', style='PanelTitle.TLabel').pack(anchor='w')
        self.raw_tx_label = tk.Text(log_top, height=2, wrap='word', bg='#ffffff', fg='#111827', bd=1, relief='solid', font=('Consolas', 10))
        self.raw_tx_label.pack(fill='x', pady=(3, 8))
        self.raw_tx_label.configure(state='disabled')

        ttk.Label(log_top, text='Last Parsed Telemetry', style='PanelTitle.TLabel').pack(anchor='w')
        self.raw_rx_label = tk.Text(log_top, height=7, wrap='word', bg='#ffffff', fg='#111827', bd=1, relief='solid', font=('Consolas', 10))
        self.raw_rx_label.pack(fill='x', pady=(3, 0))
        self.raw_rx_label.configure(state='disabled')

        note = ttk.LabelFrame(log_tab, text='Notes', style='Card.TLabelframe', padding=(10, 8))
        note.pack(fill='x')

        ttk.Label(
            note,
            text='This tab only mirrors TX/RX information from the existing TCP telemetry flow. It does not change the communication protocol or control logic.',
            style='Card.TLabel'
        ).pack(anchor='w')

    def make_badge(self, parent, text, state='ok', width=None):
        color_map = {
            'ok': (self.COLOR_OK_TEXT, self.COLOR_OK_BG, self.COLOR_OK_BORDER),
            'warn': (self.COLOR_WARN_TEXT, self.COLOR_WARN_BG, '#fec84b'),
            'error': (self.COLOR_ERR_TEXT, self.COLOR_ERR_BG, self.COLOR_ERR_BORDER),
        }
        fg, bg, border = color_map.get(state, color_map['warn'])
        label = tk.Label(
            parent,
            text=text,
            fg=fg,
            bg=bg,
            bd=1,
            relief='solid',
            padx=8,
            pady=4,
            font=('Segoe UI', 9, 'bold'),
            width=width
        )
        label._badge_state = state
        return label

    def set_badge(self, label, text, state='ok'):
        if label is None:
            return
        color_map = {
            'ok': (self.COLOR_OK_TEXT, self.COLOR_OK_BG),
            'warn': (self.COLOR_WARN_TEXT, self.COLOR_WARN_BG),
            'error': (self.COLOR_ERR_TEXT, self.COLOR_ERR_BG),
        }
        fg, bg = color_map.get(state, color_map['warn'])
        label.configure(text=text, fg=fg, bg=bg)
        label._badge_state = state

    def add_metric_row(self, parent, row, label, variable):
        ttk.Label(parent, text=label, style='Card.TLabel').grid(row=row, column=0, sticky='w', pady=3)
        ttk.Label(parent, textvariable=variable, style='Metric.TLabel').grid(row=row, column=1, sticky='e', padx=(14, 0), pady=3)
        parent.columnconfigure(1, weight=1)

    def add_progress_metric(self, parent, row, label, variable, bar_key):
        ttk.Label(parent, text=label, style='Card.TLabel').grid(row=row, column=0, sticky='w', pady=3)
        ttk.Label(parent, textvariable=variable, style='Metric.TLabel').grid(row=row, column=1, sticky='e', padx=8, pady=3)

        bar = ttk.Progressbar(
            parent,
            orient='horizontal',
            length=220,
            mode='determinate',
            maximum=self.pwm_max - self.pwm_min,
            style='Horizontal.TProgressbar'
        )
        bar.grid(row=row, column=2, sticky='ew', padx=(4, 0), pady=3)
        self.tx_bars[bar_key] = bar


    # ==========================================================
    # Network thread
    # ==========================================================
    def network_loop(self):
        loop_delay = 1.0 / self.publish_hz

        while self.running:
            loop_start = time.monotonic()

            self.update_axis_pwm_threadsafe()

            if not self.connected:
                self.connect_to_jetson()
            else:
                frame = self.build_control_frame()
                try:
                    self.sock.sendall(frame.encode('utf-8'))
                    self.push_gui_event({'type': 'tx', 'frame': frame})
                    self.read_available_telemetry()
                except (socket.timeout, BrokenPipeError, ConnectionResetError, OSError):
                    self.handle_disconnect()

            elapsed = time.monotonic() - loop_start
            sleep_time = loop_delay - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def connect_to_jetson(self):
        now = time.monotonic()
        if now < self.next_reconnect_time:
            return
        self.next_reconnect_time = now + self.reconnect_interval

        try:
            self.safe_close_socket()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(0.5)
            sock.connect((self.tcp_host, self.tcp_port))
            sock.setblocking(False)

            self.sock = sock
            self.connected = True
            self.telemetry_buffer = ''
            self.push_gui_event({'type': 'connection', 'connected': True})
        except Exception:
            self.connected = False
            self.safe_close_socket()
            self.push_gui_event({'type': 'connection', 'connected': False})

    def safe_close_socket(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None

    def handle_disconnect(self):
        self.connected = False
        self.safe_close_socket()
        with self.state_lock:
            self.arm_toggle = 'disarm'
            for axis in self.axis_pwm:
                self.axis_pwm[axis] = self.neutral_pwm
                self.axis_dir[axis] = 0
        self.push_gui_event({'type': 'connection', 'connected': False})

    def read_available_telemetry(self):
        try:
            while True:
                incoming = self.sock.recv(self.recv_buffer_size)
                if not incoming:
                    self.handle_disconnect()
                    return

                self.telemetry_buffer += incoming.decode(errors='ignore')

                while '\n' in self.telemetry_buffer:
                    raw_line, self.telemetry_buffer = self.telemetry_buffer.split('\n', 1)
                    parsed = self.parse_telemetry_frame(raw_line.strip())
                    if parsed is not None:
                        self.push_gui_event({'type': 'rx', 'data': parsed})

        except BlockingIOError:
            return
        except (ConnectionResetError, OSError):
            self.handle_disconnect()

    def push_gui_event(self, item):
        try:
            self.gui_queue.put_nowait(item)
        except queue.Full:
            # Buang event lama agar GUI tidak tertahan oleh backlog.
            try:
                self.gui_queue.get_nowait()
                self.gui_queue.put_nowait(item)
            except queue.Empty:
                pass

    # ==========================================================
    # Frame build and parse
    # ==========================================================
    def build_control_frame(self):
        with self.state_lock:
            self.heartbeat_counter = (self.heartbeat_counter + 1) % 10000
            hb = self.heartbeat_counter
            self.sent_heartbeat_time[hb] = time.monotonic()

            if len(self.sent_heartbeat_time) > 120:
                for key in list(self.sent_heartbeat_time.keys())[:-100]:
                    self.sent_heartbeat_time.pop(key, None)

            return (
                f"CMD,{self.axis_pwm['forward']},{self.axis_pwm['lateral']},"
                f"{self.axis_pwm['throttle']},{self.axis_pwm['yaw']},"
                f"{self.arm_toggle},{self.control_modes[self.control_mode_idx]},"
                f"{self.gripper_states[self.gripper_idx]},{hb}\n"
            )

    def parse_telemetry_frame(self, line):
        if not line:
            return None

        items = [x.strip() for x in line.split(',')]
        # TEL,depth,pressure,roll_spd,pitch_spd,yaw_spd,roll,pitch,yaw,hb,hb_age_ms,missed_pct,failsafe
        if len(items) != 13 or items[0].upper() != 'TEL':
            return None

        try:
            hb_echo = int(items[9])
            now = time.monotonic()
            rtt_ms = self.last_rx_status['rtt_ms']

            with self.state_lock:
                if hb_echo in self.sent_heartbeat_time:
                    rtt_ms = (now - self.sent_heartbeat_time[hb_echo]) * 1000.0

            return {
                'depth': float(items[1]),
                'pressure': float(items[2]),
                'roll_spd': float(items[3]),
                'pitch_spd': float(items[4]),
                'yaw_spd': float(items[5]),
                'roll': float(items[6]),
                'pitch': float(items[7]),
                'yaw': float(items[8]),
                'hb_echo': hb_echo,
                'hb_age_ms': float(items[10]),
                'missed_pct': float(items[11]),
                'failsafe_flag': int(items[12]),
                'rtt_ms': rtt_ms,
            }
        except ValueError:
            return None

    # ==========================================================
    # GUI queue processing
    # ==========================================================
    def process_gui_queue(self):
        processed = 0
        max_per_cycle = 120

        while processed < max_per_cycle:
            try:
                item = self.gui_queue.get_nowait()
            except queue.Empty:
                break

            typ = item.get('type')

            if typ == 'connection':
                self.connected = bool(item.get('connected', False))

            elif typ == 'tx':
                self.update_tx_status_from_frame(item.get('frame', ''))

            elif typ == 'rx':
                self.update_rx_status(item.get('data', {}))

            processed += 1

        if self.running:
            self.root.after(10, self.process_gui_queue)

    def update_tx_status_from_frame(self, frame):
        items = frame.strip().split(',')
        if len(items) != 9 or items[0].upper() != 'CMD':
            return

        try:
            self.last_tx_status = {
                'forward': int(items[1]),
                'lateral': int(items[2]),
                'throttle': int(items[3]),
                'yaw': int(items[4]),
                'arm_mode': items[5],
                'control_mode': items[6],
                'gripper_mode': items[7],
                'heartbeat': int(items[8]),
                'raw_frame': frame.strip(),
            }
        except ValueError:
            return

    def update_rx_status(self, data):
        if not data:
            return

        self.last_rx_status.update(data)

        now = time.monotonic()
        if now - self.last_plot_sample_time >= self.plot_sample_interval:
            self.last_plot_sample_time = now
            t = now - self.start_time
            self.hist_t.append(t)
            self.hist_depth.append(self.last_rx_status['depth'])
            self.hist_pressure.append(self.last_rx_status['pressure'])
            self.hist_rtt.append(self.last_rx_status['rtt_ms'])
            self.hist_hb_age.append(self.last_rx_status['hb_age_ms'])
            self.hist_roll.append(self.last_rx_status['roll'])
            self.hist_pitch.append(self.last_rx_status['pitch'])
            self.hist_yaw.append(self.last_rx_status['yaw'])

    # ==========================================================
    # GUI update functions
    # ==========================================================
    def update_gui_labels(self):
        tx = self.last_tx_status
        rx = self.last_rx_status

        # Header badges
        self.set_badge(
            self.status_label,
            'CONNECTED' if self.connected else 'DISCONNECTED',
            'ok' if self.connected else 'error'
        )

        self.set_badge(
            self.failsafe_label,
            f"FAILSAFE: {rx['failsafe_flag']}",
            'error' if rx['failsafe_flag'] else 'ok'
        )

        # Link summary badges
        rtt_state = 'ok' if rx['rtt_ms'] <= 100 else ('warn' if rx['rtt_ms'] <= 250 else 'error')
        hb_state = 'ok' if rx['hb_age_ms'] <= 500 else ('warn' if rx['hb_age_ms'] <= 1000 else 'error')
        missed_state = 'ok' if rx['missed_pct'] <= 5 else ('warn' if rx['missed_pct'] <= 20 else 'error')

        self.set_badge(self.link_rtt_badge, f"RTT: {rx['rtt_ms']:.1f} ms", rtt_state)
        self.set_badge(self.link_hb_badge, f"HB Age: {rx['hb_age_ms']:.1f} ms", hb_state)
        self.set_badge(self.link_missed_badge, f"Missed: {rx['missed_pct']:.1f} %", missed_state)

        # TX panel
        for key in ['forward', 'lateral', 'throttle', 'yaw', 'arm_mode', 'control_mode', 'gripper_mode', 'heartbeat']:
            self.tx_vars[key].set(str(tx[key]))

        for axis in ['forward', 'lateral', 'throttle', 'yaw']:
            self.tx_bars[axis]['value'] = max(
                0,
                min(self.pwm_max - self.pwm_min, tx[axis] - self.pwm_min)
            )

        self.set_badge(
            self.arm_chip,
            f"ARM: {tx['arm_mode']}",
            'ok' if tx['arm_mode'] == 'arm' else 'warn'
        )
        self.set_badge(
            self.mode_chip,
            f"MODE: {tx['control_mode']}",
            'ok' if tx['control_mode'] == 'MANUAL' else 'warn'
        )
        self.set_badge(
            self.gripper_chip,
            f"GRIPPER: {tx['gripper_mode']}",
            'ok'
        )

        self.mon_vars['raw_frame'].set(tx['raw_frame'])

        # RX panel
        for key in ['depth', 'pressure', 'roll', 'pitch', 'yaw', 'roll_spd', 'pitch_spd', 'yaw_spd']:
            self.rx_vars[key].set(f"{rx[key]:.2f}")

        self.mon_vars['rtt_ms'].set(f"{rx['rtt_ms']:.2f}")
        self.mon_vars['hb_age_ms'].set(f"{rx['hb_age_ms']:.2f}")
        self.mon_vars['missed_pct'].set(f"{rx['missed_pct']:.2f}")
        self.mon_vars['hb_echo'].set(str(rx['hb_echo']))

        # Log tab mirrors
        if hasattr(self, 'raw_tx_label'):
            self.raw_tx_label.configure(state='normal')
            self.raw_tx_label.delete('1.0', 'end')
            self.raw_tx_label.insert('1.0', tx['raw_frame'])
            self.raw_tx_label.configure(state='disabled')

        if hasattr(self, 'raw_rx_label'):
            rx_text = (
                f"depth={rx['depth']:.2f}, pressure={rx['pressure']:.2f}\n"
                f"roll={rx['roll']:.2f}, pitch={rx['pitch']:.2f}, yaw={rx['yaw']:.2f}\n"
                f"roll_spd={rx['roll_spd']:.2f}, pitch_spd={rx['pitch_spd']:.2f}, yaw_spd={rx['yaw_spd']:.2f}\n"
                f"hb_echo={rx['hb_echo']}, hb_age_ms={rx['hb_age_ms']:.2f}, missed_pct={rx['missed_pct']:.2f}, failsafe={rx['failsafe_flag']}\n"
                f"rtt_ms={rx['rtt_ms']:.2f}"
            )
            self.raw_rx_label.configure(state='normal')
            self.raw_rx_label.delete('1.0', 'end')
            self.raw_rx_label.insert('1.0', rx_text)
            self.raw_rx_label.configure(state='disabled')

        if self.running:
            self.root.after(20, self.update_gui_labels)


    def update_plots(self):
        if not self.plot_enabled:
            if self.running:
                self.root.after(self.plot_redraw_interval_ms, self.update_plots)
            return

        if len(self.hist_t) >= 2:
            t = list(self.hist_t)
            roll = list(self.hist_roll)
            pitch = list(self.hist_pitch)
            yaw = list(self.hist_yaw)

            self.line_roll.set_data(t, roll)
            self.line_pitch.set_data(t, pitch)
            self.line_yaw.set_data(t, yaw)

            self.apply_rolling_xlim(self.ax_att, t)
            self.canvas.draw_idle()

        if self.running:
            self.root.after(self.plot_redraw_interval_ms, self.update_plots)

    def apply_rolling_xlim(self, ax, t):
        xmax = max(t)
        xmin = max(0.0, xmax - self.plot_window_sec)
        ax.set_xlim(xmin, max(xmax, xmin + 5.0))

    @staticmethod
    def set_ylim_safe(ax, data):
        if not data:
            return
        ymin = min(data)
        ymax = max(data)
        if ymin == ymax:
            ymin -= 1.0
            ymax += 1.0
        pad = max((ymax - ymin) * 0.15, 0.5)
        ax.set_ylim(ymin - pad, ymax + pad)

    # ==========================================================
    # Control update
    # ==========================================================
    def update_axis_pwm_threadsafe(self):
        with self.state_lock:
            for axis in self.axis_pwm:
                direction = self.axis_dir[axis]

                if direction == 1:
                    self.axis_pwm[axis] += self.step_pwm
                elif direction == -1:
                    self.axis_pwm[axis] -= self.step_pwm
                else:
                    if self.axis_pwm[axis] > self.neutral_pwm:
                        self.axis_pwm[axis] -= self.step_pwm
                    elif self.axis_pwm[axis] < self.neutral_pwm:
                        self.axis_pwm[axis] += self.step_pwm

                self.axis_pwm[axis] = max(self.pwm_min, min(self.pwm_max, self.axis_pwm[axis]))

    def reset_motion_to_neutral(self):
        with self.state_lock:
            for axis in self.axis_pwm:
                self.axis_pwm[axis] = self.neutral_pwm
                self.axis_dir[axis] = 0

    def toggle_arm(self):
        with self.state_lock:
            self.arm_toggle = 'arm' if self.arm_toggle == 'disarm' else 'disarm'

    def toggle_mode(self):
        with self.state_lock:
            self.control_mode_idx = (self.control_mode_idx + 1) % len(self.control_modes)

    def cycle_gripper(self):
        with self.state_lock:
            self.gripper_idx = (self.gripper_idx + 1) % len(self.gripper_states)

    def toggle_plot(self):
        self.plot_enabled = not self.plot_enabled

    # ==========================================================
    # Keyboard events
    # ==========================================================
    def on_key_press(self, event):
        key = event.keysym.lower()

        if key == 'j':
            self.toggle_arm()
            return
        if key == 'k':
            self.toggle_mode()
            return
        if key == 'r':
            with self.state_lock:
                self.gripper_idx = 0
            return
        if key == 'c':
            with self.state_lock:
                self.gripper_idx = 1
            return
        if key == 'l':
            with self.state_lock:
                self.gripper_idx = 2
            return

        with self.state_lock:
            if key == 'w':
                self.axis_dir['forward'] = 1
            elif key == 's':
                self.axis_dir['forward'] = -1
            elif key == 'd':
                self.axis_dir['lateral'] = 1
            elif key == 'a':
                self.axis_dir['lateral'] = -1
            elif event.keysym == 'Right':
                self.axis_dir['yaw'] = 1
            elif event.keysym == 'Left':
                self.axis_dir['yaw'] = -1
            elif event.keysym == 'Up':
                self.axis_dir['throttle'] = 1
            elif event.keysym == 'Down':
                self.axis_dir['throttle'] = -1

    def on_key_release(self, event):
        key = event.keysym.lower()
        with self.state_lock:
            if key in ['w', 's']:
                self.axis_dir['forward'] = 0
            elif key in ['a', 'd']:
                self.axis_dir['lateral'] = 0
            elif event.keysym in ['Left', 'Right']:
                self.axis_dir['yaw'] = 0
            elif event.keysym in ['Up', 'Down']:
                self.axis_dir['throttle'] = 0

    # ==========================================================
    # Window handling
    # ==========================================================
    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes('-fullscreen', self.fullscreen)
        return 'break'

    def exit_fullscreen(self, event=None):
        self.fullscreen = False
        self.root.attributes('-fullscreen', False)
        return 'break'

    def on_close(self):
        self.running = False
        self.safe_close_socket()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    app = ROVTeleopGCSGUI()
    app.run()
