from zipfile import ZipFile
from xml.etree import ElementTree
from PIL import Image
import pytest
from mingforge.export import export_openraster

def test_openraster_export_has_editable_layers_and_merged_preview(tmp_path):
    bottom = tmp_path / "bottom.png"; top = tmp_path / "top.png"
    Image.new("RGBA", (16, 16), (20, 40, 80, 255)).save(bottom)
    Image.new("RGBA", (16, 16), (220, 30, 20, 128)).save(top)
    target = export_openraster([
        {"path": bottom, "name": "Background"},
        {"path": top, "name": "Foreground"}
    ], tmp_path / "project.ora")
    with ZipFile(target) as archive:
        assert archive.namelist()[0] == "mimetype"
        assert archive.read("mimetype") == b"image/openraster"
        assert "data/layer_001.png" in archive.namelist()
        root = ElementTree.fromstring(archive.read("stack.xml"))
        names = [node.attrib["name"] for node in root.find("stack")]
        assert names == ["Foreground", "Background"]
        with Image.open(archive.open("mergedimage.png")) as merged:
            assert merged.size == (16, 16)

def test_openraster_rejects_mismatched_dimensions(tmp_path):
    a = tmp_path / "a.png"; b = tmp_path / "b.png"
    Image.new("RGBA", (8, 8)).save(a); Image.new("RGBA", (9, 8)).save(b)
    with pytest.raises(ValueError):
        export_openraster([{"path": a}, {"path": b}], tmp_path / "bad.ora")
