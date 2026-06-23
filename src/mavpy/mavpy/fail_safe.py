#!/usr/bin/env python3
import time

import rclpy
from rclpy.node import Node

from orca_msgs.msg import FailsafeTrigger, OrcaDepth, OrcaControl


class FailSafeNode(Node):
    """
    Fail-safe planner.

    Node ini TIDAK mengirim perintah langsung ke Pixhawk.
    Node ini hanya menerbitkan OrcaControl ke /orca/failsafe/control.
    Eksekusi MAVLink tetap dilakukan oleh control_bridge sebagai jalur tunggal ke Pixhawk.

    Tidak ada data yang ditulis ke file. Semua status ditampilkan via terminal ROS 2.
    """

    def __init__(self):
        super().__init__('orca_fail_safe_node')

        self.declare_parameter('failsafe_trigger_topic', '/orca/failsafe/trigger')
        self.declare_parameter('failsafe_control_topic', '/orca/failsafe/control')
        self.declare_parameter('depth_topic', '/orca/sensor/depth')

        self.declare_parameter('target_surface_depth_m', 0.20)
        self.declare_parameter('ascent_pwm', 1650)
        self.declare_parameter('neutral_pwm', 1500)
        self.declare_parameter('control_mode', 'MANUAL')
        self.declare_parameter('depth_timeout_sec', 1.0)
        self.declare_parameter('max_ascent_sec', 10.0)
        self.declare_parameter('publish_hz', 10.0)
        self.declare_parameter('status_print_period_sec', 0.5)

        self.failsafe_trigger_topic = str(self.get_parameter('failsafe_trigger_topic').value)
        self.failsafe_control_topic = str(self.get_parameter('failsafe_control_topic').value)
        self.depth_topic = str(self.get_parameter('depth_topic').value)

        self.target_surface_depth = float(self.get_parameter('target_surface_depth_m').value)
        self.ascent_pwm = int(self.get_parameter('ascent_pwm').value)
        self.neutral_pwm = int(self.get_parameter('neutral_pwm').value)
        self.control_mode = str(self.get_parameter('control_mode').value).upper().strip()
        self.depth_timeout_sec = float(self.get_parameter('depth_timeout_sec').value)
        self.max_ascent_sec = float(self.get_parameter('max_ascent_sec').value)
        self.publish_hz = float(self.get_parameter('publish_hz').value)
        self.status_print_period = float(self.get_parameter('status_print_period_sec').value)

        self.control_pub = self.create_publisher(OrcaControl, self.failsafe_control_topic, 10)

        self.create_subscription(FailsafeTrigger, self.failsafe_trigger_topic, self.trigger_cb, 10)
        self.create_subscription(OrcaDepth, self.depth_topic, self.depth_cb, 10)

        self.failsafe_active = False
        self.completed = False
        self.current_depth = 0.0
        self.last_depth_time = None
        self.failsafe_start_time = None
        self.last_status_print_time = 0.0

        self.create_timer(1.0 / max(1.0, self.publish_hz), self.control_loop)
        self.get_logger().info('[FailSafeNode] Siap. Menunggu trigger fail-safe.')

    def trigger_cb(self, msg: FailsafeTrigger):
        if msg.active and not self.failsafe_active:
            self.failsafe_active = True
            self.completed = False
            self.failsafe_start_time = time.monotonic()
            self.get_logger().fatal('FAIL-SAFE AKTIF. Command aman mulai dipublish ke control_bridge.')

        elif not msg.active and self.failsafe_active:
            self.failsafe_active = False
            self.completed = False
            self.failsafe_start_time = None
            self._publish_neutral(disarm=True, source='failsafe_recovered')
            self.get_logger().info('Fail-safe nonaktif. Command netral/disarm dikirim satu kali.')

    def depth_cb(self, msg: OrcaDepth):
        self.current_depth = float(msg.depth)
        self.last_depth_time = time.monotonic()

    def control_loop(self):
        if not self.failsafe_active:
            return

        now = time.monotonic()
        elapsed = now - self.failsafe_start_time if self.failsafe_start_time else 0.0

        if elapsed > self.max_ascent_sec:
            self._publish_neutral(disarm=True, source='failsafe_timeout_disarm')
            self._print_periodic(
                'fatal',
                f'Batas waktu fail-safe tercapai ({elapsed:.1f}s). Neutral dan disarm dipublish.',
                0.5,
            )
            self.completed = True
            return

        depth_is_fresh = (
            self.last_depth_time is not None and
            (now - self.last_depth_time) <= self.depth_timeout_sec
        )

        if not depth_is_fresh:
            self._publish_neutral(disarm=False, source='failsafe_depth_stale')
            self._print_periodic(
                'warn',
                'Data depth tidak tersedia/stale. Command netral dipublish.',
                0.5,
            )
            return

        if self.current_depth > self.target_surface_depth and not self.completed:
            self._publish_ascent()
            self._print_periodic(
                'warn',
                f'Evakuasi naik. depth={self.current_depth:.2f}m target={self.target_surface_depth:.2f}m pwm={self.ascent_pwm}',
                self.status_print_period,
            )
        else:
            self._publish_neutral(disarm=True, source='failsafe_surface_reached')
            self._print_periodic(
                'fatal',
                f'Kedalaman aman tercapai ({self.current_depth:.2f}m). Neutral dan disarm dipublish.',
                0.5,
            )
            self.completed = True

    def _make_base_cmd(self, source: str) -> OrcaControl:
        msg = OrcaControl()
        msg.forward = self.neutral_pwm
        msg.lateral = self.neutral_pwm
        msg.throttle = self.neutral_pwm
        msg.yaw = self.neutral_pwm
        msg.control_mode = self.control_mode
        msg.gripper_mode = ''
        msg.source = source
        return msg

    def _publish_ascent(self):
        msg = self._make_base_cmd('failsafe_ascent')
        msg.throttle = self.ascent_pwm
        msg.arm_mode = 'arm'
        self.control_pub.publish(msg)

    def _publish_neutral(self, disarm: bool, source: str):
        msg = self._make_base_cmd(source)
        msg.arm_mode = 'disarm' if disarm else ''
        self.control_pub.publish(msg)

    def _print_periodic(self, level: str, message: str, period: float):
        now = time.monotonic()
        if now - self.last_status_print_time < period:
            return

        self.last_status_print_time = now

        if level == 'fatal':
            self.get_logger().fatal(message)
        elif level == 'warn':
            self.get_logger().warn(message)
        else:
            self.get_logger().info(message)


def main(args=None):
    rclpy.init(args=args)
    node = FailSafeNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
