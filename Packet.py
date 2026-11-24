import ipaddress # packet to convert to IP address object so can check if it's a global (internet) address
from scapy.all import sniff, IP, TCP, UDP, ICMP, DNS, Raw # packet sniffing and protocol layers


def is_internet_ip(addr): # func to check if the IP address is a global (internet) address
    try:
        ip_obj = ipaddress.ip_address(addr) # convert the string to an IP address object
        return ip_obj.is_global # return True if it's a global (internet) address, False otherwise
    except ValueError: # if the string is not a valid IP address, return False
        return False


def extract_payload(packet, max_bytes=256): # func to extract the payload from a packet and return it in hex and ASCII format
    if not packet.haslayer(Raw): # if the packet does not have a Raw layer (payload), return empty strings
        return "", "(אין תוכן Raw / Payload)"

    raw_bytes = bytes(packet[Raw].load)[:max_bytes] # get the raw bytes of the payload, up to max_bytes (default 256)
    hex_view = " ".join(f"{b:02x}" for b in raw_bytes) # convert raw bytes to hex format of 2 digits each, separated by spaces
    ascii_view = "".join(chr(b) if 32 <= b <= 126 else "." for b in raw_bytes) # convert raw bytes to ASCII format, replacing non-printable characters with a dot (.)
    return hex_view, ascii_view # return both views


def analyze_packet(packet): # 
    if not packet.haslayer(IP):# if the packet does not have an IP layer, return (ignore it)
        return

    src_ip = packet[IP].src # source IP address of the packet
    dst_ip = packet[IP].dst # destination IP address of the packet

    if not (is_internet_ip(src_ip) or is_internet_ip(dst_ip)): # if neither the source nor destination IP address is a global (internet) address, return (ignore it)
        return

    if packet.haslayer(TCP): # if the packet has a TCP layer, set the protocol to TCP and get the source and destination ports
        proto = "TCP" # set the protocol to TCP
        details = f"{packet[TCP].sport} -> {packet[TCP].dport}" # get the source and destination ports
    elif packet.haslayer(UDP):
        proto = "UDP"
        details = f"{packet[UDP].sport} -> {packet[UDP].dport}"
    elif packet.haslayer(ICMP):
        proto = "ICMP"
        details = f"type={packet[ICMP].type}"
    else:
        proto = f"IP({packet[IP].proto})"
        details = ""

    dns_name = "" # initialize the DNS name variable to an empty string
    if packet.haslayer(DNS) and packet[DNS].qd:
        qname = packet[DNS].qd.qname # get the DNS query name from the packet
        dns_name = qname.decode(errors="ignore").rstrip(".") # remove the trailing dot from the DNS query name and decode it to a string, ignoring any errors

    hex_payload, ascii_payload = extract_payload(packet) # extract the payload from the packet and get it in hex and ASCII format

    line = f"{src_ip} -> {dst_ip} | {proto} | len={len(packet)}" # create a line of text with the source and destination IP addresses, protocol, and length of the packet
    if details: # if there are details about the packet (e.g., ports or ICMP type), add them to the line of text
        line += f" | {details}" 
    if dns_name: # if there is a DNS name, add it to the line of text
        line += f" | dns={dns_name}"
    print(line) # print the line of text to the console
    if hex_payload: # if there is a hex payload, print it to the console
        print(f"  HEX  : {hex_payload}")
        print(f"  ASCII: {ascii_payload}")


sniff(filter="ip", prn=analyze_packet, store=False) # run the sniff function to capture packets with an IP layer, call the analyze_packet function for each packet, and do not store the packets in memory