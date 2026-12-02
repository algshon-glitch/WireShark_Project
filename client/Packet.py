from datetime import datetime
import ipaddress
from PySide6.QtCore import QThread, Signal
from scapy.all import sniff, IP, TCP, UDP, ICMP, DNS, Raw


def is_internet_ip(addr):
    try:
        ip_obj = ipaddress.ip_address(addr)
        return ip_obj.is_global
    except ValueError:
        return False


def extract_payload(packet, max_bytes=256):
    if not packet.haslayer(Raw):
        return "", "(××™×Ÿ ×ª×•×›×Ÿ Raw / Payload)"

    raw_bytes = bytes(packet[Raw].load)[:max_bytes]
    hex_view = " ".join(f"{b:02x}" for b in raw_bytes)
    ascii_view = "".join(chr(b) if 32 <= b <= 126 else "." for b in raw_bytes)
    return hex_view, ascii_view


def build_packet_dict(packet):
    if not packet.haslayer(IP):
        return None

    src_ip = packet[IP].src
    dst_ip = packet[IP].dst

    if not (is_internet_ip(src_ip) or is_internet_ip(dst_ip)):
        return None

    if packet.haslayer(TCP):
        proto = "TCP"
        details = f"{packet[TCP].sport} -> {packet[TCP].dport}"
    elif packet.haslayer(UDP):
        proto = "UDP"
        details = f"{packet[UDP].sport} -> {packet[UDP].dport}"
    elif packet.haslayer(ICMP):
        proto = "ICMP"
        details = f"type={packet[ICMP].type}"
    else:
        proto = f"IP({packet[IP].proto})"
        details = ""

    dns_name = ""
    if packet.haslayer(DNS) and packet[DNS].qd:
        qname = packet[DNS].qd.qname
        dns_name = qname.decode(errors="ignore").rstrip(".")

    hex_payload, ascii_payload = extract_payload(packet)

    return {
        "time": datetime.now().strftime("%H:%M:%S.%f")[:-3],
        "src_ip": src_ip,
        "dst_ip": dst_ip,
        "proto": proto,
        "length": len(packet),
        "details": details,
        "dns_name": dns_name,
        "hex_payload": hex_payload,
        "ascii_payload": ascii_payload,
    }


class PacketSnifferThread(QThread):
    packet_captured = Signal(dict)

    def _init_(self, iface=None, parent=None):
        super()._init_(parent)
        self.iface = iface
        self._running = False

    def _handle_packet(self, packet):
        if not self._running:
            return
        data = build_packet_dict(packet)
        if data is not None:
            self.packet_captured.emit(data)

    def _should_stop(self, _packet):
        return not self._running

    def run(self):
        self._running = True
        sniff(
            iface=None,
            filter="ip",
            prn=self._handle_packet,
            stop_filter=self._should_stop,
            store=False,
        )

    def stop(self):
        self._running = False
