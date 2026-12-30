"""Sends frames to a WLED controller over its realtime UDP protocol."""

import socket

_COLOR_ORDERS = {"RGB": (0, 1, 2), "GRB": (1, 0, 2), "BRG": (2, 0, 1),
                 "BGR": (2, 1, 0), "GBR": (1, 2, 0), "RBG": (0, 2, 1)}


def dnrgb_packets(pixels, color_order="RGB", timeout_secs=2, leds_per_chunk=480):
    """Yield DNRGB-framed UDP packets covering the full strip.

    DNRGB (protocol 4) is WLED's realtime UDP format for long strips:

        byte 0:    4                  (protocol = DNRGB)
        byte 1:    timeout_secs       (WLED reverts when no packets arrive for this long)
        byte 2-3:  start LED index, big-endian uint16
        byte 4+:   RGB triples

    Splitting at 480 LEDs/chunk keeps each packet's payload under the safe
    UDP-over-Ethernet MTU (~1472 bytes) so nothing relies on IP fragmentation.
    """
    order = _COLOR_ORDERS[color_order]
    n = len(pixels)
    for start in range(0, n, leds_per_chunk):
        chunk = pixels[start:start + leds_per_chunk]
        header = bytes([4, timeout_secs, (start >> 8) & 0xFF, start & 0xFF])
        body = bytearray(len(chunk) * 3)
        for i, px in enumerate(chunk):
            body[i*3 + 0] = px[order[0]]
            body[i*3 + 1] = px[order[1]]
            body[i*3 + 2] = px[order[2]]
        yield header + bytes(body)


class WledSender:
    """Streams frames to one WLED controller."""

    def __init__(self, host, port, color_order="RGB"):
        # Look the name up once: mDNS is too slow to repeat for every packet.
        self._address = (socket.gethostbyname(host), port)
        self._color_order = color_order
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, pixels):
        for packet in dnrgb_packets(pixels, self._color_order):
            self._sock.sendto(packet, self._address)
