import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
import subprocess
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import artifact
from database_tools import DatabaseError, PostgresClient, file_digest
from restore_drill import metadata_for


class SchemaCompatibilityTests(unittest.TestCase):
    def test_cold_compatibility_receiver_imports_without_repository_or_pythonpath(self):
        scripts=Path(__file__).resolve().parents[1]/'scripts'
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in ('artifact.py','schema.py','receive.py','flow_host.py','verify_flow.py'):
                (target/name).write_bytes((scripts/name).read_bytes())
            program="import sys;sys.path.insert(0,sys.argv[1]);import artifact,receive;assert artifact.RELEASE_SCHEMAS==('0003','0004')"
            result=subprocess.run([sys.executable,'-I','-c',program,str(target)],cwd=target,capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_database_revision_accepts_old_and_new_but_rejects_unknown(self):
        client = PostgresClient([], 'fixture', 'fixture')
        for revision in ('0003','0004'):
            client.query = Mock(side_effect=['alembic_version', revision])
            self.assertEqual(client.revision(), revision)
        client.query = Mock(side_effect=['alembic_version', '0005'])
        with self.assertRaises(DatabaseError): client.revision()

    def test_restore_metadata_accepts_0003_and_0004(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory).resolve() / 'fixture.dump'; archive.write_bytes(b'fixture archive bytes')
            for revision in ('0003','0004'):
                record = {'format':1,'archive':archive.name,'bytes':archive.stat().st_size,
                          'sha256':file_digest(archive),'schema':revision}
                archive.with_suffix('.dump.json').write_text(json.dumps(record))
                self.assertEqual(metadata_for(archive)['schema'], revision)

    def test_artifact_accepts_real_0003_inventory_and_current_0004(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source'
            for name in artifact.ROOTS: (root/name).mkdir(parents=True)
            for name in (*artifact.FILES,*artifact.REQUIRED):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# fixture')
            output=artifact.package(root,'a'*40,Path(directory)/'artifacts')
            self.assertEqual(artifact.verify(output,'a'*40)['schema_revision'],'0004')
            archive=output/('blog-'+'a'*40+'.tar.gz')
            with tarfile.open(archive) as source:
                members=[(member,source.extractfile(member).read()) for member in source if member.name!=artifact.PROFILE_MIGRATION]
            with tarfile.open(archive,'w:gz') as target:
                for member,content in members: target.addfile(member,io.BytesIO(content))
            manifest=json.loads((output/'manifest.json').read_text())
            manifest.update(schema_revision='0003',sha256=file_digest(archive))
            (output/'manifest.json').write_text(json.dumps(manifest))
            (output/(archive.name+'.sha256')).write_text(manifest['sha256']+'  '+archive.name+'\n')
            self.assertEqual(artifact.verify(output,'a'*40)['schema_revision'],'0003')
            manifest['schema_revision']='0004';(output/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(artifact.ArtifactError): artifact.verify(output,'a'*40)


if __name__ == '__main__': unittest.main()
