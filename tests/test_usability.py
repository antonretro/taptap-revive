import importlib.util
import json
import os
import tempfile
import unittest
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from studio_support import inspect_show, write_show, versions
from drivers.taptap import TapTapDriver

ROOT=Path(__file__).resolve().parents[1]


class StorageTests(unittest.TestCase):
    def test_each_save_is_recoverable_even_in_same_second(self):
        with tempfile.TemporaryDirectory() as tmp:
            show={'lanes':[],'stepMs':25,'song':'song.mp3'}
            for value in (1,2,3):write_show(tmp,'Test',{**show,'value':value})
            history=versions(tmp,'Test')
            self.assertEqual(len(history),2)
            self.assertEqual(json.loads((Path(tmp)/'Test.json').read_text())['value'],3)
            previous=json.loads((Path(tmp)/'.backup'/history[0]['id']).read_text())
            write_show(tmp,'Test',previous)
            self.assertEqual(json.loads((Path(tmp)/'Test.json').read_text())['value'],2)

    def test_missing_music_bad_channel_and_unmapped_pixels_are_distinguished(self):
        d=SimpleNamespace(kind='taptap',channels=6,name='TapTap',connected=True,opts={'ip':'1.2.3.4'})
        report=inspect_show({'song':'missing.mp3','lanes':[{'device':'tap','channel':7,'levels':[]},{'device':'pixel_visualizer','levels':[]}]},{'tap':d},ROOT/'missing')
        self.assertEqual(sum(c['level']=='error' for c in report),2)
        self.assertTrue(any(c['level']=='warning' and 'Kulp' in c['message'] for c in report))


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnected_taptap_retains_latest_frame_for_recovery(self):
        d=TapTapDriver('tap','TapTap')
        await d.set_levels([10,0,0,0,0,0])
        await d.set_levels([0,0,0,0,0,8])
        self.assertEqual(d._live_levels,[0,0,0,0,0,8])
        self.assertEqual(d.last,[None]*6)

    async def test_failed_send_is_not_reported_as_a_sent_command(self):
        from drivers.base import Driver
        d=Driver('test','Test',1)
        d.send_changes=AsyncMock()
        await d.set_levels([10]);self.assertEqual(d.last,[None])
        d.connected=True
        await d.set_levels([10]);self.assertEqual(d.last,[10])
        d.send_changes.side_effect=RuntimeError('Connection lost')
        await d.set_levels([0])
        self.assertEqual(d.last,[None]);self.assertFalse(d.connected)

    async def test_long_pause_does_not_exhaust_song_timeout(self):
        from showbox_player import ShowBoxPlayer
        engine=SimpleNamespace(live={},sync=lambda *a:None,now_ms=lambda:0)
        player=ShowBoxPlayer(SimpleNamespace(devs={}),engine,ROOT)
        count=0;now=0
        async def soap(action,**kw):
            nonlocal count
            count+=1
            if count==1:return {'CurrentTransportState':'PLAYING','RelTime':'00:00:00'}
            if count<402:return {'CurrentTransportState':'PAUSED_PLAYBACK'}
            if count==402:return {'CurrentTransportState':'PLAYING','RelTime':'00:00:01'}
            return {'CurrentTransportState':'STOPPED'}
        async def sleep(seconds):
            nonlocal now
            now+=seconds
        player.soap=soap
        with patch('showbox_player.time',SimpleNamespace(monotonic=lambda:now)),patch('showbox_player.asyncio.sleep',sleep):
            await player._sync_loop({'durationMs':5000})
        self.assertEqual(player.state,'stopped');self.assertFalse(player.error)


class APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        with patch.dict(os.environ,{'ALS_DATA_DIR':self.temp.name}):
            spec=importlib.util.spec_from_file_location('studio_test_server',ROOT/'server.py')
            self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        m=self.module;m.SHOWS.mkdir();m.SONGS.mkdir()
        m.showbox_player.soap=AsyncMock(return_value={'CurrentTransportState':'STOPPED'})
        self.show={'name':'Test','song':'song.mp3','stepMs':25,'lanes':[]}
        (m.SONGS/'song.mp3').write_bytes(b'test')
        write_show(m.SHOWS,'Test',self.show)
        app=web.Application(middlewares=[m.cors_middleware]);app.add_routes(m.routes)
        self.client=TestClient(TestServer(app));await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.module.logging.getLogger('als').removeHandler(self.module.recent_events)
        self.temp.cleanup()

    async def test_readiness_history_restore_and_diagnostics(self):
        response=await self.client.post('/api/system/check',json={'show':'Test','mode':'live'})
        self.assertEqual(response.status,200);self.assertTrue((await response.json())['ready'])
        await self.client.put('/api/shows/Test',json={**self.show,'value':2})
        history=await (await self.client.get('/api/shows/Test/versions')).json()
        self.assertEqual(len(history),1)
        response=await self.client.post('/api/shows/Test/restore',json={'id':history[0]['id']})
        self.assertEqual(response.status,200)
        restored=await (await self.client.get('/api/shows/Test')).json()
        self.assertNotIn('value',restored)
        invalid=await self.client.post('/api/shows/Test/restore',json={'id':'../../devices.json'})
        self.assertEqual(invalid.status,404)
        response=await self.client.get('/api/diagnostics')
        self.assertIn('devices',await response.json())
        self.assertEqual(response.headers['Cache-Control'],'no-store')

    async def test_names_and_timing_update_without_disconnecting(self):
        d=self.module.rig.devs['taptap1'];d.connected=True
        response=await self.client.patch('/api/devices/taptap1/preferences',json={'channel_names':['Roof']*6,'latency_ms':150})
        self.assertEqual(response.status,200);self.assertTrue(d.connected);self.assertEqual(d.latency_ms,150)
        bad=await self.client.patch('/api/devices/taptap1/preferences',json={'latency_ms':float('nan')})
        self.assertEqual(bad.status,400)

    async def test_cleanup_keeps_different_sequences_and_updates_playlist(self):
        m=self.module
        write_show(m.SHOWS,'Test copy',self.show)
        write_show(m.SHOWS,'Different',{**self.show,'lanes':[{'levels':[1]}]})
        (m.DATA/'playlist.json').write_text(json.dumps({'items':['Test copy']}))
        result=await (await self.client.post('/api/shows/cleanup-identical')).json()
        self.assertEqual(result['archived'],{'Test copy':'Test'})
        self.assertTrue((m.SHOWS/'Different.json').exists())
        self.assertEqual(json.loads((m.DATA/'playlist.json').read_text())['items'],['Test'])

    async def test_slow_device_does_not_delay_other_device_frames(self):
        m=self.module
        blocked=asyncio.Event();fast_sent=asyncio.Event();calls=[]
        async def slow(_):await blocked.wait()
        async def fast(values):
            calls.append(values)
            if len(calls)>=3:fast_sent.set()
        m.rig.devs={
            'slow':SimpleNamespace(id='slow',channels=1,set_levels=slow),
            'fast':SimpleNamespace(id='fast',channels=1,set_levels=fast)}
        m.engine.preview=False
        task=asyncio.create_task(m.engine.run())
        try:await asyncio.wait_for(fast_sent.wait(),1)
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
        self.assertGreaterEqual(len(calls),3)

    async def test_pause_and_resume_use_speaker_commands(self):
        m=self.module;m.engine.preview=False;m.showbox_player.is_playing=True
        m.showbox_player.state='playing'
        for d in m.rig.devs.values():d.blackout=AsyncMock()
        response=await self.client.post('/api/playback/pause')
        self.assertEqual(response.status,200)
        self.assertEqual((await response.json())['state'],'paused')
        m.showbox_player.soap.assert_awaited_with('Pause')
        response=await self.client.post('/api/playback/pause')
        self.assertEqual((await response.json())['state'],'buffering')
        m.showbox_player.soap.assert_awaited_with('Play',Speed=1)
