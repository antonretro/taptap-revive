"""FPP bridge-mode DDP output. Hardware configuration/testing still required.

Each Studio channel is one configured pixel run; channel order must match FPP.
This driver controls whole-run colours/levels, not arbitrary per-pixel effects.
"""
from .wled import WledDriver


def packets(data, sequence=1):
    for offset in range(0, len(data), 1440):
        block = data[offset:offset+1440]
        flags = 0x41 if offset+len(block) == len(data) else 0x40
        yield bytes((flags, sequence, 1, 1))+offset.to_bytes(4, 'big')+len(block).to_bytes(2, 'big')+block


class KulpDriver(WledDriver):
    kind = 'kulp'

    async def send_changes(self, changes):
        for channel, value in changes:
            self.levels[channel-1] = value
        cap = max(0, min(100, float(self.opts.get('brightness_cap', 50))))/100
        data = bytearray()
        for i, value in enumerate(self.levels):
            rgb = self.colors[i]
            data.extend(bytes(int(c*value/10*cap) for c in rgb)*self.per)
        self.seq = self.seq % 15+1
        for packet in packets(data, self.seq):
            self.sock.sendto(packet, (self.ip, 4048))
