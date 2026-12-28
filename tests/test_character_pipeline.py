import json
import struct
import unittest
from pathlib import Path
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

    def test_schema_is_valid_json_schema_document(self):
        schema = json.loads(Path("schemas/character-intermediate-format-1.0.schema.json").read_text("utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["format"]["const"], "CIF")

    def test_rejects_resource_path_traversal(self):
        doc = {"format":"CIF","version":"1.0.0","id":"test:1","metadata":{"name":"Test"},
          "coordinate_system":{"handedness":"right","up":"Y","forward":"Z"},
          "units":{"length":"meter","meters_per_unit":1.0},"meshes":[],"skeleton":{"bones":[]},
          "materials":[],"textures":[],"animations":[],"provenance":{"source_sha256":"a"*64},
          "license":{"status":"unknown"},"resources":[{"id":"res:1","kind":"buffer","byte_length":1,"uri":"../outside.bin"}]}
        with self.assertRaises(ValueError): validate_character(doc)

    def test_rejects_missing_parent(self):
        doc = {"format":"CIF","version":"1.0.0","id":"test:1","metadata":{"name":"Test"},
          "coordinate_system":{"handedness":"right","up":"Y","forward":"Z"},
          "units":{"length":"meter","meters_per_unit":1.0},"meshes":[],"skeleton":{"bones":[
          {"id":"bone:child","name":"child","parent":"bone:missing","translation":[0,0,0],"rotation":[0,0,0,1],"scale":[1,1,1]}]},
          "materials":[],"textures":[],"animations":[],"provenance":{"source_sha256":"a"*64},"license":{"status":"unknown"}}
        with self.assertRaises(ValueError): validate_character(doc)

    def test_rejects_invalid_glb_header(self):
        with self.assertRaises(ValueError): inspect_vrm(b"not a vrm")

    def test_rejects_buffer_view_past_declared_buffer_length(self):
        doc = {"asset":{"version":"2.0"},
          "extensions":{"VRMC_vrm":{"meta":{"name":"Test"}}},
          "buffers":[{"byteLength":4}],
          "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":8}],
          "nodes":[],"skins":[],"meshes":[],"materials":[],"textures":[],"images":[],
          "animations":[],"accessors":[]}
        encoded = json.dumps(doc,separators=(",",":")).encode("utf-8")
        encoded += b" " * ((-len(encoded)) % 4)
        binary = bytes(8)
        total = 12 + 8 + len(encoded) + 8 + len(binary)
        glb = (struct.pack("<III",0x46546c67,2,total)
          + struct.pack("<II",len(encoded),0x4e4f534a) + encoded
          + struct.pack("<II",len(binary),0x004e4942) + binary)
        with self.assertRaises(ValueError): inspect_vrm(glb)

if __name__ == "__main__":
    unittest.main()
