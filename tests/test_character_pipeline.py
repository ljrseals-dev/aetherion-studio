import json
import struct
import unittest
from mingforge.character_pipeline.schema import canonical_bytes, content_sha256, validate_character
from mingforge.character_pipeline.vrm import inspect_vrm

class CharacterPipelineTests(unittest.TestCase):
    def test_canonical_serialization_is_deterministic(self):
        doc = {"format":"CIF","version":"1.0.0","id":"test:1","metadata":{"name":"Test"},
          "coordinate_system":{"handedness":"right","up":"Y","forward":"Z"},
          "units":{"length":"meter","meters_per_unit":1.0},"meshes":[],"skeleton":{"bones":[]},
          "materials":[],"textures":[],"animations":[],"provenance":{"source_sha256":"a"*64},
          "license":{"status":"unknown"}}
        self.assertEqual(canonical_bytes(doc), canonical_bytes(dict(reversed(list(doc.items())))))
        self.assertEqual(content_sha256(doc), content_sha256(doc))
        self.assertEqual(validate_character(doc)["id"], "test:1")

    def test_rejects_missing_parent(self):
        doc = {"format":"CIF","version":"1.0.0","id":"test:1","metadata":{"name":"Test"},
          "coordinate_system":{"handedness":"right","up":"Y","forward":"Z"},
          "units":{"length":"meter","meters_per_unit":1.0},"meshes":[],"skeleton":{"bones":[
          {"id":"bone:child","name":"child","parent":"bone:missing","translation":[0,0,0],"rotation":[0,0,0,1],"scale":[1,1,1]}]},
          "materials":[],"textures":[],"animations":[],"provenance":{"source_sha256":"a"*64},"license":{"status":"unknown"}}
        with self.assertRaises(ValueError): validate_character(doc)

    def test_rejects_invalid_glb_header(self):
        with self.assertRaises(ValueError): inspect_vrm(b"not a vrm")

if __name__ == "__main__":
    unittest.main()
