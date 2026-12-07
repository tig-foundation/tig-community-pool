from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from openpool.api import Settings,create_app
from openpool import releases
from openpool.money import FundsError
from openpool import runtime_images
from funds_helpers import DatabaseCase


INSTALLER=b'#!/usr/bin/env python3\n# Browser fixture only; never a production installer.\n'


def release_fixture(installer=INSTALLER):
    return {'manifest_version':1,'api_version':'2.0',
        'pool':{'repository':releases.POOL_REPOSITORY,'commit':'a'*40,'tag':'v2-pool-fixture'},
        'worker':{'repository':releases.WORKER_REPOSITORY,'commit':'b'*40,'tag':'v2-worker-fixture','state_version':1,
            'installer_sha256':hashlib.sha256(installer).hexdigest()},
        'runtime_version':'0.0.8'}


class ReleaseValidationTests(unittest.TestCase):
    def test_build_checksum_repository_tag_and_runtime_must_match(self):
        manifest=release_fixture()
        self.assertEqual(releases.validate(manifest,'a'*40,INSTALLER),manifest)
        with self.assertRaises(ValueError):releases.validate(manifest,'d'*40,INSTALLER)
        with self.assertRaises(ValueError):releases.validate(manifest,'a'*40,INSTALLER+b'changed')
        for change in ('repository','commit','tag','state','version','images'):
            invalid=deepcopy(manifest)
            if change=='repository':invalid['worker']['repository']='https://github.com/example/other-worker.git'
            elif change=='commit':invalid['worker']['commit']='main'
            elif change=='tag':invalid['worker']['tag']='../branch'
            elif change=='state':invalid['worker']['state_version']=2
            elif change=='version':invalid['runtime_version']='latest'
            # The pool pins images itself; a manifest that still carries a hand-pinned map is stale.
            else:invalid['runtime_images']={'c001':'ghcr.io/tig-foundation/tig-monorepo/satisfiability/runtime@sha256:'+'c'*64}
            with self.subTest(change=change),self.assertRaises(ValueError):releases.validate(invalid,'a'*40,INSTALLER)

    def test_install_commands_are_scoped_to_one_resource_and_quote_the_configured_origin(self):
        guide=releases.installation(release_fixture(),"https://pool.example;literal",'GPU','aws_g4dn',3)
        self.assertIn("--pool 'https://pool.example;literal'",guide['command'])
        self.assertIn('--resource GPU --compute-type aws_g4dn --workers 3',guide['command'])
        self.assertIn('"$HOME/innopool-v2-member"',guide['command'])
        self.assertNotIn('curl',guide['command'])
        for resource,compute,workers in [('CPU','aws_g4dn',1),('GPU','aws_c7a',1),('CPU','aws_c7a',0),('CPU','aws_c7a',True)]:
            with self.assertRaises(FundsError):releases.installation(release_fixture(),'https://pool.example',resource,compute,workers)


class ReleaseApiTests(DatabaseCase):
    def settings(self):
        return Settings(self.db.dsn,'https://pool.example',8453,'0'*64,release_manifest=release_fixture(),
            build_commit='a'*40,worker_installer=INSTALLER)

    def test_public_metadata_and_download_match_without_enabling_work_or_funds(self):
        settings=self.settings();app=create_app(settings);client=TestClient(app)
        # The served release is the validated pair plus the images the pool has pinned so far: none yet.
        expected={**deepcopy(settings.release_manifest),'runtime_images':{}}
        settings.release_manifest['worker']['commit']='c'*40
        self.assertEqual(client.get('/api/release').json(),expected)
        capabilities=client.get('/api/capabilities').json()
        self.assertFalse(capabilities['funds_enabled']);self.assertFalse(capabilities['work_enabled'])
        self.assertEqual(capabilities['pool_commit'],'a'*40)
        self.assertEqual(capabilities['release_digest'],hashlib.sha256(releases.canonical(expected).encode()).hexdigest())
        self.assertEqual(capabilities['offered_challenges'],[])
        image='ghcr.io/tig-foundation/tig-monorepo/satisfiability/runtime@sha256:'+'c'*64
        runtime_images.record(self.db,'c001','satisfiability','0.0.8',image)
        runtime_images.record(self.db,'c003','knapsack','0.0.9',image.replace('satisfiability','knapsack'))  # another version: not served
        expected['runtime_images']={'c001':image}
        self.assertEqual(client.get('/api/release').json(),expected)
        capabilities=client.get('/api/capabilities').json()
        self.assertEqual(capabilities['release_digest'],hashlib.sha256(releases.canonical(expected).encode()).hexdigest())
        self.assertEqual(capabilities['offered_challenges'],['c001'])
        listed=client.get('/api/runtime-images').json()
        self.assertEqual(listed['runtime_version'],'0.0.8')
        self.assertEqual([(row['challenge_id'],row['challenge_name'],row['image']) for row in listed['images']],[('c001','satisfiability',image)])
        script=client.get('/api/install-worker')
        self.assertEqual(script.content,INSTALLER)
        self.assertEqual(script.headers['content-disposition'],'attachment; filename="install_worker_v2.py"')
        self.assertEqual(script.headers['cache-control'],'no-store')
        guide=client.get('/api/worker-installation',params={'resource':'CPU','compute_type':'aws_c7g','workers':4})
        self.assertEqual(guide.status_code,200,guide.text)
        self.assertEqual(guide.json()['installer_sha256'],expected['worker']['installer_sha256'])
        self.assertEqual(client.get('/api/worker-installation',params={'resource':'CPU','compute_type':'aws_g4dn'}).status_code,400)
        self.assertEqual(capabilities['offered_resources'],['CPU'])
        hidden=client.get('/api/worker-installation',params={'resource':'GPU','compute_type':'aws_g4dn'})
        self.assertEqual(hidden.status_code,400,hidden.text);self.assertIn('not offered',hidden.json()['detail'])

    def test_gpu_installation_is_served_only_once_the_operator_offers_gpu(self):
        client=TestClient(create_app(replace(self.settings(),offered_resources=('CPU','GPU'))))
        self.assertEqual(client.get('/api/capabilities').json()['offered_resources'],['CPU','GPU'])
        guide=client.get('/api/worker-installation',params={'resource':'GPU','compute_type':'aws_g4dn','workers':2})
        self.assertEqual(guide.status_code,200,guide.text);self.assertIn('--resource GPU --compute-type aws_g4dn --workers 2',guide.json()['command'])
        with self.assertRaises(ValueError):create_app(replace(self.settings(),offered_resources=('CPU','CPU')))
        with self.assertRaises(ValueError):create_app(replace(self.settings(),offered_resources=()))
        with self.assertRaises(FundsError):releases.installation(release_fixture(),'https://pool.example','GPU','aws_g4dn',1,offered=('CPU',))

    def test_unreleased_pool_cannot_serve_an_installer_or_claim_a_pair(self):
        client=TestClient(create_app(replace(self.settings(),release_manifest=None,worker_installer=None,build_commit=None)))
        for path in ('release','runtime-images','install-worker','worker-installation?resource=CPU&compute_type=aws_c7a'):
            self.assertEqual(client.get('/api/'+path).status_code,503)
        self.assertIsNone(client.get('/api/capabilities').json()['release_digest'])

    def test_paired_worker_bootstrap_accepts_the_actual_pool_metadata_and_its_served_bytes(self):
        checkout=os.environ.get('OPENPOOL_WORKER_CHECKOUT')
        if not checkout:self.skipTest('set OPENPOOL_WORKER_CHECKOUT to the paired worker revision')
        from worker_pairing import NOT_PAIRED, speaks_current_api
        if not speaks_current_api(checkout):self.skipTest(NOT_PAIRED)
        source=Path(checkout)/'tools/install_worker_v2.py'
        self.assertTrue(source.is_file(),'paired worker must include its pinned installer')
        script=source.read_bytes()
        settings=replace(self.settings(),worker_installer=script,release_manifest=release_fixture(script))
        client=TestClient(create_app(settings))
        spec=importlib.util.spec_from_file_location('paired_worker_installer',source)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        def fetch(pool,path):
            self.assertEqual(pool,settings.origin)
            response=client.get(path);self.assertEqual(response.status_code,200,response.text)
            return response.json()
        with patch.object(module,'fetch',side_effect=fetch):
            self.assertEqual(module.release_from_pool(settings.origin),{**settings.release_manifest,'runtime_images':{}})
        self.assertEqual(hashlib.sha256(client.get('/api/install-worker').content).hexdigest(),
            settings.release_manifest['worker']['installer_sha256'])
