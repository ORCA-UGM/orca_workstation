#!/usr/bin/env python3
"""
================================================
  LoRa SX1278 - RECEIVER (RX) + ROS 2 NODE
  Platform  : NVIDIA Jetson Orin Nano
  ROS 2     : Humble
  Library   : spidev, Jetson.GPIO, rclpy
  Frekuensi : 433 MHz
================================================

PIN MAPPING (Jetson Orin Nano 40-pin Header):
  LoRa VCC   -> Pin 1  (3.3V)   JANGAN 5V!
  LoRa GND   -> Pin 6  (GND)
  LoRa SCK   -> Pin 23 (SPI1_CLK  / BCM 11)
  LoRa MISO  -> Pin 21 (SPI1_MISO / BCM  9)
  LoRa MOSI  -> Pin 19 (SPI1_MOSI / BCM 10)
  LoRa CS    -> Pin 24 (SPI1_CS0  / BCM  8)
  LoRa RST   -> Pin 11 (BCM 17)
  LoRa DIO0  -> Pin 22 (BCM 25)

TOPICS:
  /lora/sequence  [lora_receiver/msg/LoraSequence]

ACTION SERVER:
  /lora/receive_sequence  [lora_receiver/action/ReceiveSequence]
    Goal     -> target_count  : minta tangkap N paket
    Feedback -> progress tiap paket masuk
    Result   -> ringkasan akhir (total, avg RSSI, avg SNR)
"""

import time
import threading

import spidev
import Jetson.GPIO as GPIO

import rclpy
from rclpy.node            import Node
from rclpy.action          import ActionServer, CancelResponse, GoalResponse
from rclpy.executors       import MultiThreadedExecutor
from rclpy.callback_groups import ReentrantCallbackGroup
from std_msgs.msg          import Header

from lora_receiver.msg    import LoraSequence
from lora_receiver.action import ReceiveSequence


# PIN CONFIG (BCM)
PIN_RST  = 17
PIN_DIO0 = 25
SPI_BUS  = 0
SPI_DEV  = 0

# LORA PARAMS — harus sama dengan ESP32 TX!
BAND             = 433e6
SPREADING_FACTOR = 9
SIGNAL_BANDWIDTH = 125e3
CODING_RATE      = 5

LOCAL_ADDR = 0xFF   # Jetson RX
DEST_ADDR  = 0xBB   # ESP32 TX

COLORS = {0: 'RED', 1: 'GREEN', 2: 'BLUE'}

# SX1278 REGISTERS
REG_FIFO                = 0x00
REG_OP_MODE             = 0x01
REG_FRF_MSB             = 0x06
REG_FRF_MID             = 0x07
REG_FRF_LSB             = 0x08
REG_PA_CONFIG           = 0x09
REG_LNA                 = 0x0C
REG_FIFO_ADDR_PTR       = 0x0D
REG_FIFO_TX_BASE_ADDR   = 0x0E
REG_FIFO_RX_BASE_ADDR   = 0x0F
REG_FIFO_RX_CURRENT     = 0x10
REG_IRQ_FLAGS           = 0x12
REG_RX_NB_BYTES         = 0x13
REG_PKT_RSSI_VALUE      = 0x1A
REG_PKT_SNR_VALUE       = 0x1B
REG_MODEM_CONFIG_1      = 0x1D
REG_MODEM_CONFIG_2      = 0x1E
REG_PAYLOAD_LENGTH      = 0x22
REG_MODEM_CONFIG_3      = 0x26
REG_DETECTION_OPTIMIZE  = 0x31
REG_DETECTION_THRESHOLD = 0x37
REG_SYNC_WORD           = 0x39
REG_VERSION             = 0x42

MODE_LONG_RANGE = 0x80
MODE_SLEEP      = 0x00
MODE_STDBY      = 0x01
MODE_TX         = 0x03
MODE_RX_CONT    = 0x05

IRQ_TX_DONE   = 0x08
IRQ_RX_DONE   = 0x40
IRQ_CRC_ERROR = 0x20


class SX1278Driver:
    def __init__(self):
        self.spi   = None
        self._lock = threading.Lock()

    def init(self):
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        GPIO.setup(PIN_RST,  GPIO.OUT)
        GPIO.setup(PIN_DIO0, GPIO.IN)

        self.spi = spidev.SpiDev()
        self.spi.open(SPI_BUS, SPI_DEV)
        self.spi.max_speed_hz = 5_000_000
        self.spi.mode = 0b00

        self._reset()

        version = self._read_reg(REG_VERSION)
        if version != 0x12:
            raise RuntimeError(
                f'SX1278 tidak terdeteksi! Version=0x{version:02X} (expect 0x12). Cek wiring!'
            )

        self._write_reg(REG_OP_MODE, MODE_LONG_RANGE | MODE_SLEEP)
        time.sleep(0.01)

        self._set_frequency(BAND)
        self._write_reg(REG_FIFO_TX_BASE_ADDR, 0x00)
        self._write_reg(REG_FIFO_RX_BASE_ADDR, 0x00)
        self._write_reg(REG_LNA, self._read_reg(REG_LNA) | 0x03)
        self._write_reg(REG_MODEM_CONFIG_3, 0x04)
        self._write_reg(REG_PA_CONFIG, 0x8F)
        self._set_modem_config()
        self._write_reg(REG_MODEM_CONFIG_2, self._read_reg(REG_MODEM_CONFIG_2) | 0x04)
        self._write_reg(REG_SYNC_WORD, 0x12)
        self._write_reg(REG_OP_MODE, MODE_LONG_RANGE | MODE_RX_CONT)

    def _reset(self):
        GPIO.output(PIN_RST, GPIO.LOW)
        time.sleep(0.01)
        GPIO.output(PIN_RST, GPIO.HIGH)
        time.sleep(0.01)

    def _write_reg(self, reg, value):
        with self._lock:
            self.spi.xfer2([reg | 0x80, value & 0xFF])

    def _read_reg(self, reg):
        with self._lock:
            return self.spi.xfer2([reg & 0x7F, 0x00])[1]

    def _set_frequency(self, freq):
        frf = int((freq / 32e6) * (1 << 19))
        self._write_reg(REG_FRF_MSB, (frf >> 16) & 0xFF)
        self._write_reg(REG_FRF_MID, (frf >> 8)  & 0xFF)
        self._write_reg(REG_FRF_LSB, frf & 0xFF)

    def _set_modem_config(self):
        bw_map = {
            7.8e3:  0x00, 10.4e3: 0x10, 15.6e3: 0x20,
            20.8e3: 0x30, 31.25e3:0x40, 41.7e3: 0x50,
            62.5e3: 0x60, 125e3:  0x70, 250e3:  0x80, 500e3: 0x90
        }
        bw_val = bw_map.get(SIGNAL_BANDWIDTH, 0x70)
        cr_val = (CODING_RATE - 4) << 1
        self._write_reg(REG_MODEM_CONFIG_1, bw_val | cr_val)
        sf_val = (SPREADING_FACTOR << 4) | 0x04
        self._write_reg(REG_MODEM_CONFIG_2, sf_val)
        if SPREADING_FACTOR == 6:
            self._write_reg(REG_DETECTION_OPTIMIZE,  0xC5)
            self._write_reg(REG_DETECTION_THRESHOLD, 0x0C)
        else:
            self._write_reg(REG_DETECTION_OPTIMIZE,  0xC3)
            self._write_reg(REG_DETECTION_THRESHOLD, 0x0A)

    def get_rssi(self):
        return float(self._read_reg(REG_PKT_RSSI_VALUE) - 164)

    def get_snr(self):
        raw = self._read_reg(REG_PKT_SNR_VALUE)
        return (raw if raw < 128 else raw - 256) / 4.0

    def check_irq(self):
        return self._read_reg(REG_IRQ_FLAGS)

    def clear_irq(self):
        self._write_reg(REG_IRQ_FLAGS, 0xFF)

    def read_packet(self):
        nb_bytes     = self._read_reg(REG_RX_NB_BYTES)
        current_addr = self._read_reg(REG_FIFO_RX_CURRENT)
        self._write_reg(REG_FIFO_ADDR_PTR, current_addr)
        return [self._read_reg(REG_FIFO) for _ in range(nb_bytes)]

    def send_ack(self, dest, msg_id):
        self._write_reg(REG_OP_MODE, MODE_LONG_RANGE | MODE_STDBY)
        time.sleep(0.05)
        self._write_reg(REG_FIFO_ADDR_PTR, 0x00)
        ack = [dest, LOCAL_ADDR, msg_id & 0xFF, 1, ord('A')]
        for b in ack:
            self._write_reg(REG_FIFO, b)
        self._write_reg(REG_PAYLOAD_LENGTH, len(ack))
        self._write_reg(REG_OP_MODE, MODE_LONG_RANGE | MODE_TX)
        start = time.time()
        while time.time() - start < 3.0:
            if self._read_reg(REG_IRQ_FLAGS) & IRQ_TX_DONE:
                self._write_reg(REG_IRQ_FLAGS, IRQ_TX_DONE)
                break
            time.sleep(0.005)
        self._write_reg(REG_OP_MODE, MODE_LONG_RANGE | MODE_RX_CONT)

    def close(self):
        if self.spi:
            self.spi.close()
        GPIO.cleanup()


class LoRaReceiverNode(Node):

    def __init__(self):
        super().__init__('lora_receiver_node')

        self.declare_parameter('poll_rate_hz', 50.0)
        self.declare_parameter('frame_id', 'lora')

        poll_hz        = self.get_parameter('poll_rate_hz').value
        self._frame_id = self.get_parameter('frame_id').value

        self._driver = SX1278Driver()
        try:
            self._driver.init()
            self.get_logger().info(
                f'SX1278 OK @ {BAND/1e6:.0f}MHz SF{SPREADING_FACTOR} '
                f'BW{SIGNAL_BANDWIDTH/1e3:.0f}kHz CR4/{CODING_RATE}'
            )
        except RuntimeError as e:
            self.get_logger().fatal(str(e))
            raise

        self._last_msg_id = 0xFF
        self._total_recv  = 0
        self._total_dup   = 0

        self._active_goal      = None
        self._goal_lock        = threading.Lock()
        self._goal_recv_count  = 0
        self._goal_rssi_sum    = 0.0
        self._goal_snr_sum     = 0.0

        cb = ReentrantCallbackGroup()

        self._pub = self.create_publisher(LoraSequence, '/lora/sequence', 10)

        self._action_server = ActionServer(
            self, ReceiveSequence, '/lora/receive_sequence',
            goal_callback    = self._goal_callback,
            cancel_callback  = self._cancel_callback,
            execute_callback = self._execute_callback,
            callback_group   = cb,
        )

        self._timer = self.create_timer(1.0 / poll_hz, self._poll_lora, callback_group=cb)

        self.get_logger().info(
            f'Node aktif | poll={poll_hz:.0f}Hz | '
            f'topic=/lora/sequence | action=/lora/receive_sequence'
        )

    def _poll_lora(self):
        irq = self._driver.check_irq()
        if not (irq & IRQ_RX_DONE):
            return

        self._driver.clear_irq()

        if irq & IRQ_CRC_ERROR:
            self.get_logger().warn('CRC error — paket dibuang.')
            return

        raw = self._driver.read_packet()

        if len(raw) < 4:
            self.get_logger().warn(f'Paket terlalu kecil ({len(raw)} bytes)')
            return

        recipient = raw[0]
        sender    = raw[1]
        msg_id    = raw[2]
        length    = raw[3]
        payload   = raw[4:]

        if recipient not in (LOCAL_ADDR, 0xFF):
            return

        if length == 0 or length > 10 or len(payload) != length:
            self.get_logger().warn(f'Payload tidak valid: declared={length}, got={len(payload)}')
            return

        rssi = self._driver.get_rssi()
        snr  = self._driver.get_snr()

        time.sleep(0.1)
        self._driver.send_ack(sender, msg_id)
        self.get_logger().info(f'[ACK] -> 0x{sender:02X} Msg#{msg_id}')

        is_dup = (msg_id == self._last_msg_id)
        self._last_msg_id = msg_id

        if is_dup:
            self._total_dup += 1
            self.get_logger().info(f'Duplikat Msg#{msg_id} diabaikan')
            return

        self._total_recv += 1
        colors = [COLORS.get(v, 'UNKNOWN') for v in payload]

        msg             = LoraSequence()
        msg.header      = self._make_header()
        msg.sender_addr = sender
        msg.msg_id      = msg_id
        msg.sequence    = list(payload)
        msg.colors      = colors
        msg.rssi        = rssi
        msg.snr         = snr
        msg.is_duplicate = False

        self._pub.publish(msg)

        self.get_logger().info(
            f'[RX] Msg#{msg_id} | {" -> ".join(colors)} | '
            f'RSSI={rssi:.0f}dBm | SNR={snr:.1f}dB | total={self._total_recv}'
        )

        self._notify_active_goal(msg, rssi, snr)

    def _goal_callback(self, goal_request):
        if goal_request.target_count <= 0:
            return GoalResponse.REJECT
        with self._goal_lock:
            if self._active_goal is not None:
                self.get_logger().warn('Goal ditolak: sudah ada goal aktif.')
                return GoalResponse.REJECT
        self.get_logger().info(f'[ACTION] Goal diterima: target={goal_request.target_count}')
        return GoalResponse.ACCEPT

    def _cancel_callback(self, goal_handle):
        self.get_logger().info('[ACTION] Cancel diterima.')
        return CancelResponse.ACCEPT

    def _execute_callback(self, goal_handle):
        target = goal_handle.request.target_count
        self.get_logger().info(f'[ACTION] Mulai kumpulkan {target} paket...')

        with self._goal_lock:
            self._active_goal     = goal_handle
            self._goal_recv_count = 0
            self._goal_rssi_sum   = 0.0
            self._goal_snr_sum    = 0.0

        while rclpy.ok():
            with self._goal_lock:
                done = self._goal_recv_count >= target

            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
                with self._goal_lock:
                    self._active_goal = None
                return ReceiveSequence.Result()

            if done:
                break
            time.sleep(0.05)

        with self._goal_lock:
            n        = self._goal_recv_count
            rssi_sum = self._goal_rssi_sum
            snr_sum  = self._goal_snr_sum
            self._active_goal = None

        avg_rssi = rssi_sum / n if n > 0 else 0.0
        avg_snr  = snr_sum  / n if n > 0 else 0.0

        result                 = ReceiveSequence.Result()
        result.total_received  = n
        result.total_duplicate = self._total_dup
        result.avg_rssi        = avg_rssi
        result.avg_snr         = avg_snr
        result.summary         = (
            f'{n}/{target} paket diterima | '
            f'avg RSSI={avg_rssi:.1f}dBm | avg SNR={avg_snr:.1f}dB'
        )

        goal_handle.succeed()
        self.get_logger().info(f'[ACTION] Selesai: {result.summary}')
        return result

    def _notify_active_goal(self, msg, rssi, snr):
        with self._goal_lock:
            if self._active_goal is None or not self._active_goal.is_active:
                self._active_goal = None
                return

            self._goal_recv_count += 1
            self._goal_rssi_sum   += rssi
            self._goal_snr_sum    += snr

            fb                 = ReceiveSequence.Feedback()
            fb.received_so_far = self._goal_recv_count
            fb.target_count    = self._active_goal.request.target_count
            fb.last_sequence   = msg.sequence
            fb.last_colors     = msg.colors
            fb.last_rssi       = rssi
            fb.last_snr        = snr
            fb.last_msg_id     = msg.msg_id

            self._active_goal.publish_feedback(fb)
            self.get_logger().info(
                f'[ACTION] Feedback {self._goal_recv_count}/{fb.target_count}'
            )

    def _make_header(self):
        h          = Header()
        h.frame_id = self._frame_id
        h.stamp    = self.get_clock().now().to_msg()
        return h

    def destroy_node(self):
        self._driver.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = LoRaReceiverNode()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
