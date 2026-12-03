import ast
import asyncio
import json
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from drivers.kulp import packets
from showbox_player import ShowBoxPlayer

ROOT = Path(__file__).resolve().parents[1]


class EngineTests(unittest.IsolatedAsyncioTestCase):
    async def test_preview_never_sends_hardware_and_manual_off_overrides_cue(self):
        device = SimpleNamespace(id='tap', kind='taptap', channels=1, opts={}, latency_ms=0,
                                 set_levels=AsyncMock())
        env = {'asyncio':asyncio, 'time':time, 'uuid':uuid, 'STEP_MS':25,
               'rig':SimpleNamespace(devs={'tap':device})}
        tree = ast.parse((ROOT/'server.py').read_text(encoding='utf-8'))
        engine_class = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Engine')
        exec(compile(ast.Module(body=[engine_class],type_ignores=[]),'<engine>','exec'),env)
        engine = env['Engine']()
        engine.show = {'lanes':[{'device':'tap','channel':1,'levels':[10]*10}]}
        engine.sync(0,True)
        task=asyncio.create_task(engine.run())
        await asyncio.sleep(.055)
        device.set_levels.assert_not_awaited()
        engine.preview=False
        sent = asyncio.Event()
        device.set_levels.side_effect = lambda *_: sent.set()
        await asyncio.wait_for(sent.wait(), 1)
        self.assertGreater(device.set_levels.await_count,0)
        engine.sync(0,True);engine.live[('tap',1)]=0
        self.assertEqual(engine.frame()['tap'],[0])
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task


class SpeakerTests(unittest.IsolatedAsyncioTestCase):
    def make_player(self):
        class Engine:
            def __init__(self):self.live={};self.pos=0;self.records=[]
            def sync(self,pos,playing):self.pos=pos;self.records.append((pos,playing))
            def now_ms(self):return self.pos
        engine=Engine()
        player=ShowBoxPlayer(SimpleNamespace(devs={}),engine,ROOT/'data/shows')
        return player,engine

    async def test_starts_at_zero_without_waiting_for_a_whole_second(self):
        player,engine=self.make_player();player.is_playing=True
        positions=iter(['00:00:00','00:00:00','00:00:01','00:00:02'])
        count=0
        async def soap(action,**kwargs):
            nonlocal count
            self.assertEqual(action,'GetInfoEx')
            count+=1
            if count==2:self.assertTrue(any(playing for _,playing in engine.records))
            if count==5:return {'CurrentTransportState':'STOPPED'}
            return {'CurrentTransportState':'PLAYING','RelTime':next(positions)}
        player.soap=soap
        real_sleep=asyncio.sleep
        async def fast_sleep(_):
            await real_sleep(0)
        with patch('showbox_player.asyncio.sleep',side_effect=fast_sleep):
            await player._sync_loop({'durationMs':5000})
        self.assertTrue(any(playing and pos>=1000 for pos,playing in engine.records))
        self.assertFalse(engine.records[-1][1])
        self.assertEqual(player.state,'stopped')

    async def test_speaker_failure_does_not_invent_playback(self):
        player,engine=self.make_player();player.is_playing=True
        player.soap=AsyncMock(side_effect=RuntimeError('Speaker rejected command'))
        await player._sync_loop({'durationMs':5000})
        self.assertEqual(player.state,'error')
        self.assertFalse(any(playing for _,playing in engine.records))

    async def test_required_light_device_must_connect_before_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'shows').mkdir();(root/'songs').mkdir()
            (root/'songs/song.mp3').write_bytes(b'test')
            (root/'shows/test.json').write_text(json.dumps({'song':'song.mp3','lanes':[{'device':'tap'}]}))
            player,engine=self.make_player();player.shows_dir=root/'shows'
            device=SimpleNamespace(id='tap',kind='taptap',opts={},connected=False,
                                   connect=AsyncMock(),blackout=AsyncMock(),name='TapTap',error='offline')
            player.rig.devs={'tap':device};player.soap=AsyncMock(return_value={})
            with self.assertRaises(RuntimeError):await player.play('test')
            self.assertEqual([c.args[0] for c in player.soap.await_args_list],['Stop'])


class DDPTests(unittest.TestCase):
    def test_pixel_data_chunks_reassemble_and_only_last_pushes(self):
        data=bytes(range(256))*20
        chunks=list(packets(data,3));rebuilt=bytearray()
        for i,p in enumerate(chunks):
            self.assertLessEqual(len(p),1450)
            self.assertEqual(int.from_bytes(p[4:8],'big'),len(rebuilt))
            self.assertEqual(int.from_bytes(p[8:10],'big'),len(p)-10)
            self.assertEqual(bool(p[0]&1),i==len(chunks)-1)
            rebuilt.extend(p[10:])
        self.assertEqual(rebuilt,data)

class TimingTests(unittest.IsolatedAsyncioTestCase):
    async def test_preparation_counts_toward_gap_and_precedes_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'shows').mkdir();(root/'songs').mkdir()
            (root/'songs/song.mp3').write_bytes(b'test')
            (root/'shows/test.json').write_text(json.dumps({'song':'song.mp3','lanes':[{'device':'tap'}]}))
            order=[]
            async def prepare():order.append('ready')
            d=SimpleNamespace(id='tap',kind='taptap',opts={},connected=True,prepare_for_play=prepare,blackout=AsyncMock())
            engine=SimpleNamespace(sync=lambda *a:None,live={})
            player=ShowBoxPlayer(SimpleNamespace(devs={'tap':d}),engine,root/'shows')
            async def soap(action,**kw):order.append(action);return {}
            player.soap=soap;player._sync_loop=AsyncMock()
            with patch('showbox_player.asyncio.sleep',new_callable=AsyncMock) as sleep:
                await player.play('test',not_before=time.monotonic()+1)
                self.assertGreater(sleep.await_args_list[-1].args[0],.9)
                self.assertLessEqual(sleep.await_args_list[-1].args[0],1)
            await player.task
            self.assertLess(order.index('ready'),order.index('Play'))

class ClockTests(unittest.TestCase):
    def test_coarse_reports_remain_smooth_and_stalls_are_detected(self):
        from audio_clock import AudioClock
        c=AudioClock();self.assertEqual(c.observe(0,10),0)
        self.assertAlmostEqual(c.observe(0,10.7),.7)
        self.assertAlmostEqual(c.observe(1,11.1),1.1)
        self.assertFalse(c.stalled(12));self.assertTrue(c.stalled(14))
        self.assertEqual(c.observe(0,15),0)
