#!/usr/bin/env python3
import socket
import time
from typing import Optional

import rclpy
from rclpy.node import Node

from orca_msgs.msg import OrcaControl, FailsafeTrigger, OrcaDepth, OrcaAttitude


class SupervisoryControl(Node):
    """
    TCP supervisor pada Jetson.

    Fungsi utama:
    1. Menerima control command frame dari GCS laptop.
    2. Mempublish OrcaControl ke control_bridge.
    3. Mengirim telemetry frame kembali ke GCS.
    4. Mengawasi heartbeat dan memicu fail-safe jika koneksi hilang.

    Tidak ada data yang ditulis ke file. Semua monitoring ditampilkan via terminal ROS 2.
    """

    def __init__(self):
        super().__init__('orca_supervisory_control_node')

        # =========================
        # Parameter jaringan
        # =========================
        self.declare_parameter('tcp_host', '0.0.0.0')
        self.declare_parameter('tcp_port', 5000)
        self.declare_parameter('recv_buffer_size', 2048)
        self.declare_parameter('failsafe_timeout_sec', 0.6)
        self.declare_parameter('telemetry_hz', 20.0)
        self.declare_parameter('status_print_period_sec', 1.0)

        self.declare_parameter('manual_control_topic', '/orca/manual/control')
        self.declare_parameter('failsafe_trigger_topic', '/orca/failsafe/trigger')
        self.declare_parameter('depth_topic', '/orca/sensor/depth')
        self.declare_parameter('attitude_topic', '/orca/sensor/attitude')

        # Opsional: deteksi fisik kabel LAN dari Linux carrier.
        self.declare_parameter('enable_ethernet_carrier_check', True)
        self.declare_parameter('ethernet_interface', 'eth0')

        self.host = str(self.get_parameter('tcp_host').value)
        self.port = int(self.get_parameter('tcp_port').value)
        self.recv_buffer_size = int(self.get_parameter('recv_buffer_size').value)
        self.timeout_sec = float(self.get_parameter('failsafe_timeout_sec').value)
        self.telemetry_period = 1.0 / max(1.0, float(self.get_parameter('telemetry_hz').value))
        self.status_print_period = float(self.get_parameter('status_print_period_sec').value)

        self.manual_control_topic = str(self.get_parameter('manual_control_topic').value)
        self.failsafe_trigger_topic = str(self.get_parameter('failsafe_trigger_topic').value)
        self.depth_topic = str(self.get_parameter('depth_topic').value)
        self.attitude_topic = str(self.get_parameter('attitude_topic').value)

        self.enable_ethernet_check = bool(self.get_parameter('enable_ethernet_carrier_check').value)
        self.ethernet_interface = str(self.get_parameter('ethernet_interface').value)
        self.eth_warning_printed = False

        # =========================
        # ROS publisher/subscriber
        # =========================
        self.manual_pub = self.create_publisher(OrcaControl, self.manual_control_topic, 10)
        self.failsafe_pub = self.create_publisher(FailsafeTrigger, self.failsafe_trigger_topic, 10)

        self.create_subscription(OrcaDepth, self.depth_topic, self.depth_cb, 10)
        self.create_subscription(OrcaAttitude, self.attitude_topic, self.attitude_cb, 10)

        # =========================
        # Cache sensor untuk telemetri
        # =========================
        self.latest_depth = 0.0
        self.latest_pressure = 0.0
        self.latest_roll_speed = 0.0
        self.latest_pitch_speed = 0.0
        self.latest_yaw_speed = 0.0
        self.latest_roll = 0.0
        self.latest_pitch = 0.0
        self.latest_yaw = 0.0

        # =========================
        # TCP server
        # =========================
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind((self.host, self.port))
        self.server_sock.listen(1)
        self.server_sock.setblocking(False)

        self.conn: Optional[socket.socket] = None
        self.addr = None
        self.rx_buffer = ''

        # =========================
        # Supervisory state
        # =========================
        self.last_heartbeat_val: Optional[int] = None
        self.last_heartbeat_time = time.monotonic()
        self.last_rx_time = 0.0
        self.last_telemetry_send_time = 0.0
        self.last_status_print_time = 0.0
        self.last_failsafe_publish_time = 0.0

        self.failsafe_active = False
        self.received_frames = 0
        self.expected_frames = 0
        self.missed_frames = 0
        self.latest_frame_hz = 0.0

        self.get_logger().info(
            f'[SupervisoryControl] Menunggu koneksi GCS di {self.host}:{self.port}'
        )

        self.create_timer(0.02, self.loop)  # 50 Hz

    # ==========================================================
    # Sensor callbacks
    # ==========================================================
    def depth_cb(self, msg: OrcaDepth):
        self.latest_depth = float(msg.depth)
        self.latest_pressure = float(msg.pressure)

    def attitude_cb(self, msg: OrcaAttitude):
        self.latest_roll_speed = float(msg.rollspeed_deg_s)
        self.latest_pitch_speed = float(msg.pitchspeed_deg_s)
        self.latest_yaw_speed = float(msg.yawspeed_deg_s)
        self.latest_roll = float(msg.roll_deg)
        self.latest_pitch = float(msg.pitch_deg)
        self.latest_yaw = float(msg.yaw_deg)

    # ==========================================================
    # Main loop
    # ==========================================================
    def loop(self):
        now = time.monotonic()

        if self.conn is None:
            self._try_accept_gcs()
            self._republish_failsafe_if_needed(now)
            self._print_status_if_needed(now)
            return

        if self._ethernet_link_is_down():
            self._trigger_failsafe('Ethernet carrier hilang. Kabel LAN kemungkinan tercabut.')
            self._print_status_if_needed(now)
            return

        self._read_gcs_frames()

        if (now - self.last_heartbeat_time) > self.timeout_sec:
            self._trigger_failsafe(
                f'Heartbeat timeout. Tidak ada frame valid selama {now - self.last_heartbeat_time:.3f} s.'
            )
            self._print_status_if_needed(now)
            return

        if (now - self.last_telemetry_send_time) >= self.telemetry_period:
            self._send_telemetry_frame()
            self.last_telemetry_send_time = now

        self._print_status_if_needed(now)

    # ==========================================================
    # TCP handling
    # ==========================================================
    def _try_accept_gcs(self):
        try:
            conn, addr = self.server_sock.accept()
            conn.setblocking(False)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

            self.conn = conn
            self.addr = addr
            self.rx_buffer = ''

            now = time.monotonic()
            self.last_heartbeat_time = now
            self.last_rx_time = now
            self.last_telemetry_send_time = 0.0
            self.last_heartbeat_val = None
            self.received_frames = 0
            self.expected_frames = 0
            self.missed_frames = 0
            self.latest_frame_hz = 0.0

            self.get_logger().info(f'[SupervisoryControl] GCS terhubung dari {addr}')
            self._set_failsafe(False)

        except BlockingIOError:
            pass
        except Exception as exc:
            self.get_logger().error(f'Gagal menerima koneksi GCS: {exc}')

    def _read_gcs_frames(self):
        while True:
            try:
                data = self.conn.recv(self.recv_buffer_size)
                if not data:
                    self._trigger_failsafe('Koneksi TCP ditutup oleh GCS.')
                    return

                self.rx_buffer += data.decode(errors='ignore')

                while '\n' in self.rx_buffer:
                    line, self.rx_buffer = self.rx_buffer.split('\n', 1)
                    self._parse_control_frame(line.strip())

            except BlockingIOError:
                break
            except (ConnectionResetError, BrokenPipeError, OSError) as exc:
                self._trigger_failsafe(f'Koneksi TCP terputus mendadak: {exc}')
                break
            except Exception as exc:
                self._trigger_failsafe(f'Error saat membaca frame TCP: {exc}')
                break

    def _close_conn(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except Exception:
                pass

        self.conn = None
        self.addr = None
        self.rx_buffer = ''

    # ==========================================================
    # Frame parsing
    # Format baru:
    # CMD,forward,lateral,throttle,yaw,arm_mode,control_mode,gripper_mode,heartbeat
    #
    # Format lama masih diterima:
    # forward,lateral,throttle,yaw,arm_mode,control_mode,gripper_mode,heartbeat
    # ==========================================================
    def _parse_control_frame(self, line: str):
        if not line:
            return

        items = [item.strip() for item in line.split(',')]

        if items[0].upper() == 'CMD':
            items = items[1:]

        if len(items) != 8:
            self.get_logger().warning(f'Frame kendali tidak valid. Jumlah field={len(items)} raw={line}')
            return

        try:
            forward = self._clamp_pwm(int(items[0]))
            lateral = self._clamp_pwm(int(items[1]))
            throttle = self._clamp_pwm(int(items[2]))
            yaw = self._clamp_pwm(int(items[3]))

            arm_mode = items[4]
            control_mode = items[5]
            gripper_mode = items[6]
            heartbeat = int(items[7])

            now = time.monotonic()
            self._update_heartbeat_statistics(heartbeat, now)

            msg = OrcaControl()
            msg.forward = forward
            msg.lateral = lateral
            msg.throttle = throttle
            msg.yaw = yaw
            msg.arm_mode = arm_mode
            msg.control_mode = control_mode
            msg.gripper_mode = gripper_mode
            msg.source = 'manual_gcs'

            if not self.failsafe_active:
                self.manual_pub.publish(msg)

        except ValueError as exc:
            self.get_logger().warning(f'Gagal decode frame kendali: {exc}. Raw={line}')

    def _update_heartbeat_statistics(self, heartbeat: int, now: float):
        if self.last_rx_time > 0.0:
            dt = now - self.last_rx_time
            if dt > 0.0:
                self.latest_frame_hz = 1.0 / dt

        self.last_rx_time = now
        self.last_heartbeat_time = now
        self.received_frames += 1

        if self.last_heartbeat_val is not None:
            diff = (heartbeat - self.last_heartbeat_val) % 10000
            if diff <= 0:
                diff = 1

            self.expected_frames += diff
            if diff > 1:
                self.missed_frames += diff - 1
        else:
            self.expected_frames += 1

        self.last_heartbeat_val = heartbeat

    # ==========================================================
    # Telemetry frame
    # Format:
    # TEL,depth,pressure,roll_spd,pitch_spd,yaw_spd,roll,pitch,yaw,hb,age_ms,missed_pct,failsafe
    # ==========================================================
    def _send_telemetry_frame(self):
        if self.conn is None:
            return

        now = time.monotonic()
        hb_age_ms = (now - self.last_heartbeat_time) * 1000.0
        missed_ratio = self._missed_frame_ratio()
        hb = self.last_heartbeat_val if self.last_heartbeat_val is not None else -1
        failsafe_flag = 1 if self.failsafe_active else 0

        frame = (
            'TEL,'
            f'{self.latest_depth:.3f},{self.latest_pressure:.3f},'
            f'{self.latest_roll_speed:.3f},{self.latest_pitch_speed:.3f},{self.latest_yaw_speed:.3f},'
            f'{self.latest_roll:.3f},{self.latest_pitch:.3f},{self.latest_yaw:.3f},'
            f'{hb},{hb_age_ms:.2f},{missed_ratio:.2f},{failsafe_flag}\n'
        )

        try:
            self.conn.sendall(frame.encode('utf-8'))
        except BlockingIOError:
            pass
        except (BrokenPipeError, ConnectionResetError, OSError) as exc:
            self._trigger_failsafe(f'Gagal mengirim telemetri ke GCS: {exc}')
        except Exception as exc:
            self._trigger_failsafe(f'Error telemetri: {exc}')

    # ==========================================================
    # Fail-safe management
    # ==========================================================
    def _trigger_failsafe(self, reason: str):
        if not self.failsafe_active:
            self.get_logger().fatal(f'[FAIL-SAFE TRIGGER] {reason}')
            self._set_failsafe(True)

        self._close_conn()

    def _set_failsafe(self, active: bool):
        self.failsafe_active = active
        msg = FailsafeTrigger()
        msg.active = active
        self.failsafe_pub.publish(msg)
        self.last_failsafe_publish_time = time.monotonic()

        if active:
            self.get_logger().fatal('[SupervisoryControl] Fail-safe aktif.')
        else:
            self.get_logger().info('[SupervisoryControl] Fail-safe nonaktif. Sistem siap menerima kendali GCS.')

    def _republish_failsafe_if_needed(self, now: float):
        if not self.failsafe_active:
            return

        if now - self.last_failsafe_publish_time >= 0.2:
            msg = FailsafeTrigger()
            msg.active = True
            self.failsafe_pub.publish(msg)
            self.last_failsafe_publish_time = now

    # ==========================================================
    # Monitoring terminal
    # ==========================================================
    def _print_status_if_needed(self, now: float):
        if now - self.last_status_print_time < self.status_print_period:
            return

        self.last_status_print_time = now
        connection = 'CONNECTED' if self.conn is not None else 'WAITING'
        hb_age_ms = (now - self.last_heartbeat_time) * 1000.0

        self.get_logger().info(
            f'Status={connection} | failsafe={self.failsafe_active} | '
            f'hb_age={hb_age_ms:.1f} ms | rx_hz={self.latest_frame_hz:.1f} | '
            f'missed_frame={self._missed_frame_ratio():.2f}% | depth={self.latest_depth:.2f} m'
        )

    def _missed_frame_ratio(self) -> float:
        if self.expected_frames <= 0:
            return 0.0
        return (self.missed_frames / self.expected_frames) * 100.0

    # ==========================================================
    # Ethernet carrier check
    # ==========================================================
    def _ethernet_link_is_down(self) -> bool:
        if not self.enable_ethernet_check:
            return False

        carrier_path = f'/sys/class/net/{self.ethernet_interface}/carrier'

        try:
            with open(carrier_path, 'r') as f:
                carrier = f.read().strip()
            return carrier == '0'

        except FileNotFoundError:
            if not self.eth_warning_printed:
                self.get_logger().warning(
                    f'Interface {self.ethernet_interface} tidak ditemukan. '
                    'Pemeriksaan carrier Ethernet dinonaktifkan.'
                )
                self.eth_warning_printed = True
            self.enable_ethernet_check = False
            return False

        except Exception:
            return False

    @staticmethod
    def _clamp_pwm(value: int) -> int:
        return max(1100, min(1900, value))

    def destroy_node(self):
        self._close_conn()
        try:
            self.server_sock.close()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = SupervisoryControl()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
