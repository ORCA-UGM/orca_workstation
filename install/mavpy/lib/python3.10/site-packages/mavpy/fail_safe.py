#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from orca_msgs.msg import FailsafeTrigger, OrcaDepth
from pymavlink import mavutil

class FailSafeNode(Node):
    def __init__(self):
        super().__init__('fail_safe_node')
        
        # Koneksi MAVLink sekunder khusus emergency
        self.master = mavutil.mavlink_connection('udpin:0.0.0.0:14552')
        
        # SUDAH DISESUAIKAN: Berlangganan ke topik milik depth_node.py
        self.create_subscription(OrcaDepth, '/orca/sensor/depth', self.depth_cb, 10)
        self.create_subscription(FailsafeTrigger, '/orca/failsafe/trigger', self.trigger_cb, 10)
        
        self.failsafe_active = False
        self.current_depth = 0.0
        self.target_failsafe_depth = 0.2  # Batas evakuasi 0.2 meter
        
        self.create_timer(0.1, self.control_loop)

    def trigger_cb(self, msg: FailsafeTrigger):
        if msg.active and not self.failsafe_active:
            self.failsafe_active = True
            self.get_logger().fatal("🚨 FAIL-SAFE LIVE: Memulai Proses Evakuasi ROV ke Permukaan!")

    def depth_cb(self, msg: OrcaDepth):
        # Membaca data kedalaman terkalibrasi dari depth_node.py
        self.current_depth = msg.depth 

    def control_loop(self):
        if not self.failsafe_active:
            return
            
        # Tahap 1: Jika posisi ROV lebih dalam dari 0.2m, dorong ke atas
        if self.current_depth > self.target_failsafe_depth:
            self.get_logger().warn(f"Mengevakuasi... Kedalaman: {self.current_depth:.2f}m -> Target: {self.target_failsafe_depth}m")
            
            # Berikan daya thrust vertikal (Throttle) untuk naik, sumbu lain dinetralkan
            self.master.mav.rc_channels_override_send(
                self.master.target_system, self.master.target_component,
                0, 0, 
                1650,  # Nilai PWM Vertikal untuk Naik (sesuaikan arah thruster ROV)
                1500, 1500, 1500, 0, 0
            )
            
        # Tahap 2: Jika sudah sampai di kedalaman aman (<= 0.2m), kunci dan matikan robot
        else:
            self.get_logger().fatal("🎯 ROV Berhasil Mencapai Permukaan Aman! Menjalankan Prosedur DISARM.")
            
            # Matikan pergerakan motor (Netral)
            self.master.mav.rc_channels_override_send(
                self.master.target_system, self.master.target_component,
                0, 0, 1500, 1500, 1500, 1500, 0, 0
            )
            # Amankan sistem (DISARM)
            self.master.mav.command_long_send(
                self.master.target_system, self.master.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0,
                0, 0, 0, 0, 0, 0, 0
            )
            
            self.get_logger().info("🔴 PROSEDUR SELESAI. Robot aman untuk dievakuasi manual.")
            self.destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = FailSafeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        rclpy.shutdown()

if __name__ == '__main__':
    main()