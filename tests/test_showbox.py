import asyncio
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from drivers.showbox import ShowBoxDriver

spec = importlib.util.spec_from_file_location('lor_showbox', ROOT/'tools/lor_showbox.py')
lor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lor)


class ImportTests(unittest.TestCase):
    def test_fade_grouping_and_shimmer_envelope(self):
        xml = '''<sequence><channels>
        <channel name="Fade" centiseconds="20"><effect type="intensity"
        startCentisecond="0" endCentisecond="10" startIntensity="0" endIntensity="100"/></channel>
        <channel name="Flicker" centiseconds="20"><effect type="shimmer"
        startCentisecond="10" endCentisecond="20" intensity="100"/></channel>
        </channels></sequence>'''
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'show.lms'; p.write_text(xml)
            show = lor.convert_lms(p, {'Fade': 1, 'Flicker': 1}, 3, 50)
            show = lor.retarget(show, 'showbox1', 3, 50)
        self.assertEqual(show['lanes'][0]['levels'], [0, 0, 10, 10, 10, 10, 10, 10])
        self.assertEqual(show['lanes'][1]['levels'], [0]*8)
        self.assertTrue(all(l['device']=='showbox1' for l in show['lanes']))

    def test_reject_out_of_range_and_wrong_timing(self):
        with self.assertRaises(ValueError):
            lor.retarget({'lanes':[{'channel':6, 'levels':[10]}]}, 'box', 3, 1)
        with self.assertRaises(ValueError):
            lor.retarget({'stepMs':50}, 'box', 6, 1)


class DeviceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.received = bytearray()
        async def tcp(reader, writer):
            try:
                while data := await reader.read(4096):
                    self.received.extend(data)
            finally:
                writer.close()
                await writer.wait_closed()
        self.tcp = await asyncio.start_server(tcp, '127.0.0.1', 0)
        self.port = self.tcp.sockets[0].getsockname()[1]
        self.firmware = '4.2.0'
        async def status(request):
            self.assertEqual(request.query['command'], 'getStatus')
            return web.json_response({'firmware':self.firmware, 'uart_pass_port':self.port})
        app=web.Application(); app.router.add_get('/httpapi.asp', status)
        self.runner=web.AppRunner(app); await self.runner.setup()
        self.site=web.TCPSite(self.runner, '127.0.0.1', 0); await self.site.start()
        http_port=self.site._server.sockets[0].getsockname()[1]
        self.box=ShowBoxDriver('showbox1', 'test', 6,
                              {'ip':f'127.0.0.1:{http_port}', 'min_switch_ms':250})
        real_open=asyncio.open_connection
        async def redirect(host, port):
            self.requested_port=port
            return await real_open('127.0.0.1',self.port)
        self.patch=patch('drivers.showbox.asyncio.open_connection',redirect)
        self.patch.start()

    async def asyncTearDown(self):
        await self.box.close()
        self.patch.stop()
        self.tcp.close(); await self.tcp.wait_closed()
        await self.runner.cleanup()

    async def test_new_framing_dwell_and_immediate_blackout(self):
        await self.box.connect()
        self.assertTrue(self.box.connected)
        await self.box.set_levels([10,0,0,0,0,0])
        await self.box.set_levels([0,0,0,0,0,0])
        self.assertEqual(self.box.last[0],10)
        self.box._switched[0]-=1
        await self.box.set_levels([0,0,0,0,0,0])
        self.assertEqual(self.box.last[0],0)
        await self.box.blackout()
        await asyncio.sleep(.02)
        frames=[]; data=bytes(self.received)
        while data:
            magic,n,zero=struct.unpack_from('<III',data)
            self.assertEqual(magic,0x20189618)
            self.assertEqual(data[8:20],bytes(12))
            frames.append(data[20:20+n].decode()); data=data[20+n:]
        self.assertEqual(frames[0],'MCU+PAS+SET+MODE+START&')
        self.assertIn('MCU+PAS+SET+RELAY+01+ON&',frames)
        self.assertEqual(frames[-1],'MCU+PAS+SET+RELAY+03+OFF&')

    async def test_old_firmware_raw_six_outlets(self):
        self.firmware='2.9.1'
        await self.box.connect()
        self.assertEqual(self.requested_port,959)
        self.assertEqual(self.box.channels,6)
        await self.box.set_levels([10]*6)
        await asyncio.sleep(.02)
        self.assertEqual(bytes(self.received), b'FFAA MODE START BB'+b''.join(f'FFAA RELAY {n:02d} ON BB'.encode() for n in range(1,7)))


if __name__=='__main__':
    unittest.main()
