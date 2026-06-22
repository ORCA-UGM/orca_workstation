#!/usr/bin/env python3
import socket

import rclpy
from rclpy.node import Node
from orca_msgs.msg import OrcaControl


class JoystickTCPReceiver(Node):
    def __init__(self):
        super().__init__('orca_joystick_tcp_receiver_node')
        self.declare_parameter('tcp_host', '0.0.0.0')
        self.declare_parameter('tcp_port', 5000)
        self.declare_parameter('manual_control_topic', '/orca/manual/control')
        self.declare_parameter('recv_buffer_size', 1024)

        self.host = str(self.get_parameter('tcp_host').value)
        self.port = int(self.get_parameter('tcp_port').value)
        self.topic_name = str(self.get_parameter('manual_control_topic').value)
        self.recv_buffer_size = int(self.get_parameter('recv_buffer_size').value)

        self.publisher_ = self.create_publisher(OrcaControl, self.topic_name, 10)

        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind((self.host, self.port))
        self.server_sock.listen(1)
        self.server_sock.setblocking(False)
        self.conn = None
        self.addr = None
        self.partial_buffer = ''

        self.get_logger().info(f'Menunggu koneksi joystick TCP di {self.host}:{self.port}')
        self.create_timer(0.02, self.poll_socket)

    def poll_socket(self):
        if self.conn is None:
            try:
                conn, addr = self.server_sock.accept()
                conn.setblocking(False)
                self.conn = conn
                self.addr = addr
                self.partial_buffer = ''
                self.get_logger().info(f'Koneksi joystick diterima dari {addr}')
            except BlockingIOError:
                return
            except Exception as exc:
                self.get_logger().error(f'Gagal menerima koneksi joystick: {exc}')
                return

        try:
            data = self.conn.recv(self.recv_buffer_size)
            if not data:
                self.get_logger().warning('Koneksi joystick TCP terputus.')
                self._close_conn()
                return
            self.partial_buffer += data.decode(errors='ignore')
            while '\n' in self.partial_buffer:
                line, self.partial_buffer = self.partial_buffer.split('\n', 1)
                self._parse_and_publish(line.strip())
        except BlockingIOError:
            return
        except Exception as exc:
            self.get_logger().error(f'Error membaca data joystick: {exc}')
            self._close_conn()

    def _parse_and_publish(self, line: str):
        if not line:
            return
        decoded = [item.strip() for item in line.split(',')]
        if len(decoded) != 7:
            self.get_logger().warning(f'Format data joystick salah: {line}')
            return
        try:
            msg = OrcaControl()
            msg.forward = int(decoded[0])
            msg.lateral = int(decoded[1])
            msg.throttle = int(decoded[2])
            msg.yaw = int(decoded[3])
            msg.arm_mode = decoded[4]
            msg.control_mode = decoded[5]
            msg.gripper_mode = decoded[6]
            msg.source = 'manual_tcp'
            self.publisher_.publish(msg)
        except ValueError as exc:
            self.get_logger().warning(f'Gagal parse data joystick: {exc} | raw={line}')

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
    node = JoystickTCPReceiver()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
