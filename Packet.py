from datetime import datetime
import threading
from PySide6.QtCore import QObject, Signal
from scapy.all import sniff, conf, IP, IPv6, TCP, UDP, ICMP, ICMPv6EchoRequest, ICMPv6EchoReply, DNS, Raw


def resolve_iface(iface=None):
    target = iface or "Wi-Fi 3"
    try:
        for item in conf.ifaces.values():
            alias = getattr(item, "alias", "") or ""
            name = getattr(item, "name", "") or ""
            desc = getattr(item, "description", "") or ""
            if (
                target.lower() in alias.lower()
                or target.lower() in name.lower()
                or target.lower() in desc.lower()
            ):
                return item
    except Exception:
        pass
    if iface:
        return iface
    try:
        if conf.iface:
            return conf.iface
    except Exception:
        pass
    return None


def extract_payload(packet, max_bytes=256):
    if not packet.haslayer(Raw):
        return "", "(אין תוכן Raw / Payload)"

    raw_bytes = bytes(packet[Raw].load)[:max_bytes]
    hex_view = " ".join(f"{b:02x}" for b in raw_bytes)
    ascii_view = "".join(chr(b) if 32 <= b <= 126 else "." for b in raw_bytes)
    return hex_view, ascii_view


def build_packet_dict(packet):
    if packet.haslayer(IP):
        src_ip = packet[IP].src
        dst_ip = packet[IP].dst
        fallback_proto = f"IP({packet[IP].proto})"
    elif packet.haslayer(IPv6):
        src_ip = packet[IPv6].src
        dst_ip = packet[IPv6].dst
        fallback_proto = f"IPv6({packet[IPv6].nh})"
    else:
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
    elif packet.haslayer(ICMPv6EchoRequest) or packet.haslayer(ICMPv6EchoReply):
        proto = "ICMPv6"
        details = "Echo"
    else:
        proto = fallback_proto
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


class _SnifferEmitter(QObject):
    packet_captured = Signal(dict)


class PacketSnifferThread:
    def __init__(self, iface="Wi-Fi 3", parent=None):
        self.iface = resolve_iface(iface)
        self._emitter = _SnifferEmitter()
        self.packet_captured = self._emitter.packet_captured
        self._running = False
        self._thread = None

    def _handle_packet(self, packet):
        if not self._running:
            return
        data = build_packet_dict(packet)
        if data is not None:
            self._emitter.packet_captured.emit(data)

    def _should_stop(self, _packet):
        return not self._running

    def _sniff_loop(self):
        sniff(
            iface=self.iface,
            prn=self._handle_packet,
            stop_filter=self._should_stop,
            store=False,
        )

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._sniff_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False