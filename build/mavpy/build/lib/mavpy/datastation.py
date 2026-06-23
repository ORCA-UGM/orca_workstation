#!/usr/bin/env python3
import socket
import time
import rclpy
from rclpy.node import Node
from orca_msgs.msg import OrcaControl, FailsafeTrigger, OrcaDepth, OrcaAttitude # <-- Tambahkan import ini

class DataStation(Node):
    def __init__(self):
        super().__init__('orca_data_station_node')
        
        # Deklarasi Parameter Jaringan & Batas Waktu
        self.declare_parameter('tcp_host', '0.0.0.0')
        self.declare_parameter('tcp_port', 5000)
        self.declare_parameter('manual_control_topic', '/orca/manual/control')
        self.declare_parameter('recv_buffer_size', 1024)
        self.declare_parameter('failsafe_timeout_sec', 0.6)

        self.host = str(self.get_parameter('tcp_host').value)
        self.port = int(self.get_parameter('tcp_port').value)
        self.topic_name = str(self.get_parameter('manual_control_topic').value)
        self.recv_buffer_size = int(self.get_parameter('recv_buffer_size').value)
        self.timeout_sec = float(self.get_parameter('failsafe_timeout_sec').value)

        # Publisher Utama ke control_bridge.py
        self.publisher_ = self.create_publisher(OrcaControl, self.topic_name, 10)
        self.failsafe_pub = self.create_publisher(FailsafeTrigger, '/orca/failsafe/trigger', 10)

        # --- TELEMETRI: Subscriber Data Sensor dari ROV ---
        self.depth_sub = self.create_subscription(OrcaDepth, '/orca/sensor/depth', self.depth_cb, 10)
        self.alt_sub = self.create_subscription(OrcaAttitude, '/orca/sensor/attitude', self.alt_cb, 10)

        # Data Sensor Cache (Default 0.0)
        self.latest_depth = 0.0
        self.latest_pressure = 0.0
        self.latest_roll_spd = 0.0
        self.latest_pitch_spd = 0.0
        self.latest_yaw_spd = 0.0
        self.latest_roll = 0.0
        self.latest_pitch = 0.0
        self.latest_yaw = 0.0
        # --------------------------------------------------

        # Inisialisasi TCP Socket Server
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind((self.host, self.port))
        self.server_sock.listen(1)
        self.server_sock.setblocking(False)
        
        self.conn = None
        self.addr = None
        self.partial_buffer = ''

        # Variabel Pengawas Heartbeat (Watchdog)
        self.last_heartbeat_val = -1
        self.last_heartbeat_time = time.time()
        self.failsafe_triggered = False

        self.get_logger().info(f'🚀 [DataStation Watchdog] Menunggu koneksi TCP Laptop di {self.host}:{self.port}')
        self.create_timer(0.02, self.poll_socket)

    # --- CALLBACK AMBIL DATA SENSOR ---
    def depth_cb(self, msg: OrcaDepth):
        self.latest_depth = msg.depth
        self.latest_pressure = msg.pressure

    def alt_cb(self, msg: OrcaAttitude):
        self.latest_roll_spd = msg.rollspeed_deg_s
        self.latest_pitch_spd = msg.pitchspeed_deg_s
        self.latest_yaw_spd = msg.yawspeed_deg_s
        self.latest_roll = msg.roll_deg
        self.latest_pitch = msg.pitch_deg
        self.latest_yaw = msg.yaw_deg
    # ----------------------------------

    def poll_socket(self):
        # 1. Cek Apakah Ada Koneksi TCP Baru dari Laptop
        if self.conn is None:
            try:
                conn, addr = self.server_sock.accept()
                conn.setblocking(False)
                self.conn = conn
                self.addr = addr
                self.partial_buffer = ''
                self.last_heartbeat_time = time.time()
                self.failsafe_triggered = False
                self.get_logger().info(f'🤝 Jaringan Terhubung! GCS Laptop terdeteksi di: {addr}')
                recovery_msg = FailsafeTrigger()
                recovery_msg.active = False
                self.failsafe_pub.publish(recovery_msg)
            except BlockingIOError:
                pass
            except Exception as exc:
                self.get_logger().error(f'Gagal menerima koneksi TCP: {exc}')
                return

        # 2. Baca Data dari Socket TCP jika Laptop sudah terhubung
        if self.conn is not None:
            try:
                data = self.conn.recv(self.recv_buffer_size)
                if not data:
                    self.get_logger().warning('Koneksi TCP diputus secara software oleh laptop.')
                    self._close_conn()
                    return
                
                self.partial_buffer += data.decode(errors='ignore')
                while '\n' in self.partial_buffer:
                    line, self.partial_buffer = self.partial_buffer.split('\n', 1)
                    self._parse_and_publish(line.strip())

                # --- BALIKAN TELEMETRI: Tembak data sensor ke laptop ---
                # Menggunakan pembatas koma (,) dan diakhiri dengan baris baru (\n)
                telemetry_string = (
                    f"{self.latest_depth},{self.latest_pressure},"
                    f"{self.latest_roll_spd},{self.latest_pitch_spd},{self.latest_yaw_spd},"
                    f"{self.latest_roll},{self.latest_pitch},{self.latest_yaw}\n"
                )
                self.conn.sendall(telemetry_string.encode('utf-8'))
                # ------------------------------------------------------

            except BlockingIOError:
                pass
            except (socket.error, ConnectionResetError):
                self.get_logger().error('Koneksi TCP Terputus secara mendadak!')
                self._close_conn()
            except Exception as exc:
                self.get_logger().error(f'Error membaca/mengirim data TCP: {exc}')
                self._close_conn()

        # 3. KONDISI WATCHDOG: Jika data macet
        if time.time() - self.last_heartbeat_time > self.timeout_sec and not self.failsafe_triggered and self.conn is not None:
            self.failsafe_triggered = True
            self.get_logger().fatal("🚨 CLASH DETECTED! Sinyal Jaringan/Heartbeat Putus Total!")
            trigger_msg = FailsafeTrigger()
            trigger_msg.active = True
            self.failsafe_pub.publish(trigger_msg)
            self._close_conn()

    def _parse_and_publish(self, line: str):
        if not line:
            return
        decoded = [item.strip() for item in line.split(',')]
        if len(decoded) != 8:
            return
            
        try:
            forward_val = int(decoded[0])
            lateral_val = int(decoded[1])
            throttle_val = int(decoded[2])
            yaw_val = int(decoded[3])
            arm_mode_val = decoded[4]
            control_mode_val = decoded[5]
            gripper_mode_val = decoded[6]
            heartbeat_val = int(decoded[7])

            if heartbeat_val != self.last_heartbeat_val:
                self.last_heartbeat_val = heartbeat_val
                self.last_heartbeat_time = time.time()

            msg = OrcaControl()
            msg.forward = forward_val
            msg.lateral = lateral_val
            msg.throttle = throttle_val
            msg.yaw = yaw_val
            msg.arm_mode = arm_mode_val
            msg.control_mode = control_mode_val
            msg.gripper_mode = gripper_mode_val
            msg.source = 'manual_tcp'
            
            if not self.failsafe_triggered:
                self.publisher_.publish(msg)
                
        except ValueError as exc:
            self.get_logger().warning(f'Gagal mendecode data: {exc} | raw={line}')

    def _close_conn(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except Exception:
                pass
        self.conn = None
        self.addr = None
        self.partial_buffer = ''

    def destroy_node(self):
        self._close_conn()
        try:
            self.server_sock.close()
        except Exception:
            pass
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = DataStation()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()