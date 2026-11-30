import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
import subprocess
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import artifact
from database_tools import DatabaseError,PostgresClient,file_digest
from restore_drill import metadata_for


class SchemaCompatibilityTests(unittest.TestCase):
    def test_cold_compatibility_receiver_imports_without_repository_or_pythonpath(self):
        scripts=Path(__file__).resolve().parents[1]/'scripts'
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in ('artifact.py','schema.py','receive.py','flow_host.py','verify_flow.py'):(target/name).write_bytes((scripts/name).read_bytes())
            program="import sys;sys.path.insert(0,sys.argv[1]);import artifact,receive;assert artifact.RELEASE_SCHEMAS==('0003','0004','0005','0006','0007')"
            result=subprocess.run([sys.executable,'-I','-c',program,str(target)],cwd=target,capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_database_revision_accepts_old_and_new_but_rejects_unknown(self):
        client=PostgresClient([],'fixture','fixture')
        for revision in ('0001','0002','0003','0004','0005','0006','0007'):
            client.query=Mock(side_effect=['alembic_version',revision]);self.assertEqual(client.revision(),revision)
        client.query=Mock(side_effect=['alembic_version','9999'])
        with self.assertRaises(DatabaseError):client.revision()

    def test_restore_metadata_accepts_0003_0004_and_0005(self):
        with tempfile.TemporaryDirectory() as directory:
            archive=Path(directory).resolve()/'fixture.dump';archive.write_bytes(b'fixture archive bytes')
            for revision in ('0003','0004','0005','0006','0007'):
                record={'format':1,'archive':archive.name,'bytes':archive.stat().st_size,'sha256':file_digest(archive),'schema':revision}
                archive.with_suffix('.dump.json').write_text(json.dumps(record));self.assertEqual(metadata_for(archive)['schema'],revision)

    def test_all_migration_inventories_and_schema_mismatch_rejections(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'source'
            for name in artifact.ROOTS:(root/name).mkdir(parents=True)
            for name in (*artifact.FILES,*artifact.REQUIRED):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# fixture')
            output=artifact.package(root,'a'*40,Path(directory)/'artifacts')
            self.assertEqual(artifact.verify(output,'a'*40)['schema_revision'],'0007')
            archive=output/('blog-'+'a'*40+'.tar.gz')
            with tarfile.open(archive) as source: all_members=[(member,source.extractfile(member).read()) for member in source]
            for inventory_revision in ('0003','0004','0005','0006','0007'):
                exclusions=set()
                if inventory_revision!='0007':exclusions.add(artifact.TAGS_MIGRATION)
                if inventory_revision not in ('0006','0007'):exclusions.add(artifact.INTERACTION_MIGRATION)
                if inventory_revision in ('0003','0004'):exclusions.add(artifact.ADMIN_CORE_MIGRATION)
                if inventory_revision=='0003':exclusions.add(artifact.PROFILE_MIGRATION)
                with tarfile.open(archive,'w:gz') as target:
                    for member,content in all_members:
                        if member.name not in exclusions:target.addfile(member,io.BytesIO(content))
                manifest=json.loads((output/'manifest.json').read_text());manifest['sha256']=file_digest(archive)
                (output/(archive.name+'.sha256')).write_text(manifest['sha256']+'  '+archive.name+'\n')
                for declared in ('0003','0004','0005','0006','0007'):
                    manifest['schema_revision']=declared;(output/'manifest.json').write_text(json.dumps(manifest))
                    if declared==inventory_revision:self.assertEqual(artifact.verify(output,'a'*40)['schema_revision'],declared)
                    else:
                        with self.assertRaises(artifact.ArtifactError):artifact.verify(output,'a'*40)

    def test_fingerprint_table_selection_is_revision_aware(self):
        # No psql process is spawned: an empty canonical stream is enough to
        # assert both full recovery coverage and historical projection rules.
        client=PostgresClient([],'fixture','fixture')
        commands=[]
        class Empty:
            def __init__(self,*args,**kwargs):self.stdout=io.BytesIO();self.args=args[0];commands.append(self.args[-1])
            def wait(self,**kwargs):return 0
            def poll(self):return 0
            def kill(self):pass
        for revision in ('0003','0004','0005','0006','0007'):
            client.revision=Mock(return_value=revision)
            with patch('database_tools.subprocess.Popen',side_effect=Empty):
                tables=client.fingerprint();legacy=client.fingerprint(legacy_data=True)
            self.assertEqual('categories' in tables,revision in ('0005','0006','0007'))
            self.assertEqual('site_settings' in tables,revision in ('0005','0006','0007'))
            self.assertEqual('comments' in tables,revision in ('0006','0007'))
            self.assertEqual('tags' in tables,revision=='0007');self.assertEqual('post_tags' in tables,revision=='0007')
            self.assertNotIn('tags',legacy);self.assertNotIn('post_tags',legacy)
            self.assertNotIn('categories',legacy);self.assertNotIn('site_settings',legacy);self.assertNotIn('comments',legacy)
        self.assertTrue(any('public."post_tags"' in command and 'ORDER BY "post_id","tag_id"' in command for command in commands))
        self.assertTrue(any("'is_pinned'" in command for command in commands))


if __name__=='__main__':unittest.main()
