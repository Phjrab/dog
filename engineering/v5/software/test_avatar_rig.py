"""Revision-bound GLB landmarks. All reconstruction responses are local fixtures."""
import json
from pathlib import Path
import sqlite3
import struct
import sys
import time
from unittest.mock import patch

import avatar
from server import create_app, DEFAULT_ORIGIN
from store import connect, put
from test_gallery import Local, SECRET, TASK, filedata, triangle

HERE=Path(__file__).resolve().parent
DOG=HERE.parent/'universal'/'Maltese-display.glb'
RIG=dict(front='+z',neck=[.5,.69,.77],tail=[.49,.28,.11],headSize=1.05,tailSize=.9)


class AvatarRig(Local):
    def load(self,raw=None,status=200):
        return self.call('avatar/import',status,'post',
                         data={'model':filedata(raw if raw is not None else triangle(),'dog.glb')}).json

    def save(self,revision,rig,status=200):
        return self.call('avatar/rig',status,'post',json=dict(revision=revision,rig=rig)).json

    def metadata(self):
        with connect(self.db) as db:
            return avatar.summary(db)

    def test_legacy_model_safely_migrates_once(self):
        # Rebuild just the legacy schema with an existing authenticated household.
        original=triangle(textured=True)
        with connect(self.db,True) as db:
            db.execute('DROP TABLE avatar_rig')
            db.execute('INSERT INTO avatar(id,model) VALUES(1,?)',(original,))
            put(db,avatar_state='ready',avatar_progress=100)
        create_app(self.home,DEFAULT_ORIGIN)
        status=self.call('avatar').json
        revision=status['revision']
        self.assertRegex(revision,r'^[a-f0-9]{24}$')
        self.assertIsNone(status['rig'])
        self.assertTrue(status['ready'])
        self.save(revision,RIG)
        create_app(self.home,DEFAULT_ORIGIN)
        self.assertEqual(self.metadata(),{'revision':revision,'rig':RIG})
        self.assertEqual(self.call('avatar/model?v='+revision).data,original)
        self.assertEqual(self.call('avatar/model').data,original)
        with connect(self.db) as db:
            # Periodic status reads must not access model bytes.
            db.set_authorizer(lambda op,table,col,*args: sqlite3.SQLITE_DENY
                              if op==sqlite3.SQLITE_READ and table=='avatar' and col=='model'
                              else sqlite3.SQLITE_OK)
            self.assertEqual(avatar.summary(db)['rig'],RIG)

    def test_revision_lifecycle_and_stale_tabs(self):
        none={'revision':'','rig':None}
        self.assertEqual(self.metadata(),none)
        first=self.load()['revision']
        saved=self.save(first,RIG)
        self.assertEqual(saved,self.call('avatar').json)
        self.assertEqual(saved['revision'],first)
        self.assertEqual(saved['rig'],RIG)
        self.load(b'bad',400)
        self.assertEqual(self.metadata(),{'revision':first,'rig':RIG})
        second=self.load()  # Even identical bytes start with fresh landmark defaults.
        self.assertNotEqual(second['revision'],first)
        self.assertIsNone(second['rig'])
        self.save(first,RIG,409)
        self.call('avatar/model?v='+first,409)
        self.call('avatar/model?v='+second['revision']+'&v='+first,409)
        self.assertEqual(self.call('avatar/model?v='+second['revision']).data,triangle())
        self.save(second['revision'],RIG)
        self.save(first,None,409)
        self.assertEqual(self.metadata()['rig'],RIG)
        self.assertIsNone(self.save(second['revision'],None)['rig'])
        self.save(second['revision'],RIG)
        cleared=self.call('avatar/delete',method='post').json
        self.assertFalse(cleared['ready'])
        self.assertEqual(self.metadata(),none)
        self.call('avatar/model?v='+second['revision'],404)
        self.save(second['revision'],RIG,409)
        self.assertIsNone(self.load()['rig'])
        self.https.assert_not_called()

    def test_allowed_boundaries_and_invalid_landmarks(self):
        revision=self.load()['revision']
        for front in ('+x','-x','+z','-z'):
            rig=dict(RIG,front=front,tail=None,neck=[0,.5,1],headSize=.4,tailSize=2.5)
            self.assertEqual(self.save(revision,rig)['rig'],rig)
        self.save(revision,RIG)
        for bad in [False,[],{},'other',dict(RIG,front='+y'),dict(RIG,front=['+x']),
                    dict(RIG,neck=None),dict(RIG,neck=[0,1]),dict(RIG,tail=[0,1,1.001]),
                    dict(RIG,neck=[-.01,0,0]),dict(RIG,tail=[True,1,0]),
                    dict(RIG,headSize='1'),dict(RIG,headSize=float('nan')),
                    dict(RIG,tailSize=float('inf')),dict(RIG,tailSize=.39),
                    dict(RIG,headSize=2.51),dict(RIG,action='greet')]:
            with self.subTest(bad=bad):
                self.save(revision,bad,400)
        for invalid in [{},dict(rig=RIG),dict(revision=revision),dict(revision=revision,rig=RIG,action='wag')]:
            self.call('avatar/rig',400,'post',json=invalid)
        self.call('avatar/rig',413,'post',json={'revision':revision,'rig':'x'*4097})
        self.assertEqual(self.metadata()['rig'],RIG)

    def test_authority_bound_to_session_and_origin(self):
        revision=self.load()['revision']
        fields=dict(revision=revision,rig=RIG)
        self.call('avatar/rig',401,'post',client=self.other,json=fields)
        self.call('avatar/rig',403,'post',json=fields,headers={'Origin':'https://example.invalid'})
        self.call('avatar/rig',403,'post',json=fields,headers={'X-Maltese-UI':''})
        self.assertIsNone(self.metadata()['rig'])
        self.https.assert_not_called()

    def test_simulated_multi_photo_reconstruction_replaces_import_atomically(self):
        previous=self.load()['revision']
        self.save(previous,RIG)
        with connect(self.db,True) as db:
            put(db,avatar_until=int(time.time())+120)
        dog=(HERE/'examples'/'Tricolor.glb').read_bytes()
        photos=[filedata((HERE/'examples'/f'dog{i}.jpg').read_bytes()) for i in (0,1)]
        responses=[dict(result=TASK),dict(id=TASK,status='SUCCEEDED',
                   model_urls={'glb':'https://assets.meshy.ai/test.glb?token=local'}),dog]
        with patch.object(avatar,'read_key',return_value=SECRET), \
                patch.object(avatar,'exchange',side_effect=responses) as exchange:
            pending=self.call('avatar/create',method='post',
                              data={'views':photos,'consent':'meshy-paid'}).json
            self.assertEqual(pending['state'],'running')
            self.assertEqual(self.metadata(),dict(revision=previous,rig=RIG))
            payload=exchange.call_args.args[3]
            self.assertEqual(len(payload['image_urls']),2)
            self.assertEqual(payload['target_formats'],['glb'])
            ready=self.call('avatar/refresh',method='post').json
            self.assertEqual(exchange.call_count,3)
            self.assertEqual(exchange.call_args.args,(avatar.CDN,'/test.glb?token=local'))
        self.assertTrue(ready['ready'])
        self.assertNotEqual(ready['revision'],previous)
        self.assertIsNone(ready['rig'])
        self.save(previous,RIG,409)
        self.save(ready['revision'],RIG)
        self.assertEqual(self.call('avatar/model?v='+ready['revision']).data,dog)
        self.https.assert_not_called()

    def test_large_float_and_index_checks_with_and_without_numpy(self):
        raw=DOG.read_bytes()
        json_bytes=struct.unpack_from('<I',raw,12)[0]
        doc=json.loads(raw[20:20+json_bytes])
        prim=doc['meshes'][0]['primitives'][0]
        for ref in (prim['attributes']['POSITION'],prim['indices']):
            accessor=doc['accessors'][ref]
            view=doc['bufferViews'][accessor['bufferView']]
            start=28+json_bytes+view.get('byteOffset',0)+accessor.get('byteOffset',0)
            code={5126:'f',5125:'I',5123:'H'}[accessor['componentType']]
            invalid=float('nan') if code=='f' else 2**(8*struct.calcsize('<'+code))-1
            damaged=bytearray(raw)
            struct.pack_into('<'+code,damaged,start,invalid)
            with self.assertRaises(avatar.ModelError):
                avatar.validate_glb(damaged)
            with patch.dict(sys.modules,{'numpy':None}), self.assertRaises(avatar.ModelError):
                avatar.validate_glb(damaged)
        with patch.dict(sys.modules,{'numpy':None}):
            self.assertIs(avatar.validate_glb(raw),raw)

    def test_bound_expanded_geometry(self):
        def instances(doc):
            doc['nodes']=[dict(mesh=0) for _ in range(100)]
            doc['scenes'][0]['nodes']=list(range(100))
            doc['meshes'][0]['primitives']*=42
        self.load(triangle(instances),400)
        self.load(triangle(lambda d:d['scenes'][0].update(nodes=[0,0])),400)
        self.load(triangle(lambda d:d['scenes'][0].update(nodes=[])),400)
        self.load(triangle(lambda d:d['nodes'][0].update(extensions={'EXT_mesh_gpu_instancing':{}})),400)
