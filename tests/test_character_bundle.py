import json, struct, tempfile, unittest, hashlib
from pathlib import Path
from mingforge.character_pipeline.bundle import write_vrm_bundle

class CharacterBundleTests(unittest.TestCase):
 def glb(self):
  doc={"asset":{"version":"2.0"},"extensions":{"VRMC_vrm":{"meta":{"name":"Fixture","authors":["Test"]}}},"buffers":[{"byteLength":4}],"nodes":[],"skins":[],"meshes":[],"materials":[],"textures":[],"images":[],"animations":[],"accessors":[],"bufferViews":[]}
  js=json.dumps(doc,separators=(",",":")).encode();js+=b" "*((-len(js))%4);bin_data=b"\0"*4
  total=12+8+len(js)+8+len(bin_data)
  return struct.pack("<III",0x46546c67,2,total)+struct.pack("<II",len(js),0x4e4f534a)+js+struct.pack("<II",len(bin_data),0x004e4942)+bin_data
 def test_bundle_preserves_source_and_hash(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/"input.vrm";source.write_bytes(self.glb());dest=root/"bundle"
   report=write_vrm_bundle(source,dest)
   self.assertEqual((dest/"source.vrm").read_bytes(),source.read_bytes())
   cif=json.loads((dest/"character.cif.json").read_text())
   self.assertEqual(cif["provenance"]["source_sha256"],hashlib.sha256(source.read_bytes()).hexdigest())
   self.assertEqual(report["status"],"PARTIAL")
 def test_refuses_nonempty_destination(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/"input.vrm";source.write_bytes(self.glb());dest=root/"bundle";dest.mkdir();(dest/"keep").write_text("x")
   with self.assertRaises(FileExistsError): write_vrm_bundle(source,dest)

if __name__=="__main__":unittest.main()
