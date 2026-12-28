"""Three-level typography over photos, exported as PNG, OpenRaster and a Photoshop script.

Levels are headline, subhead and body (sizes step down by the golden ratio). Each can sit
in front of the subject or behind it (depth="behind" needs a subject mask, white = subject).
"""
from __future__ import annotations
import json, struct
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat, features
from .export import export_openraster

PHI = 1.6180339887
EYE = 1 / (1 + PHI ** 2)
LEVELS = ("headline", "subhead", "body")
# tracking is in 1/1000 em (as in Photoshop); leading is a multiple of size.
DEFAULTS = {"tracking": 0, "leading": 1.25, "align": "left", "case": "none", "features": [],
            "color": None, "opacity": 1.0, "stroke": 0, "stroke_color": "#000000",
            "shadow": True, "depth": "front", "font": None, "ps_font": None}

def _around(x, y, w=.46, h=.46):
    l, t = min(max(x - w/2, .05), .95 - w), min(max(y - h/2, .05), .95 - h)
    return (l, t, l + w, t + h)

LAYOUTS = {"spiral": [_around(x, y) for x in (EYE, 1-EYE) for y in (EYE, 1-EYE)],
           "lower_third": [(.06, .58, .94, .95)], "banner": [(.06, .05, .94, .42)],
           "column": [(.05, .15, .43, .85), (.57, .15, .95, .85)]}

def find_font(name=None):
    if name and Path(name).is_file():
        return str(name)
    wanted = [name] if name else ["LiberationSans-Regular", "DejaVuSans", "arial"]
    dirs = ["fonts", "/usr/share/fonts", "/Library/Fonts", "C:/Windows/Fonts"]
    files = [p for d in dirs if Path(d).is_dir() for p in Path(d).rglob("*")
             if p.suffix.lower() in (".ttf", ".otf")]
    for want in wanted:
        for p in sorted(files, key=lambda p: len(p.stem)):
            if p.stem.lower().startswith(want.lower()):
                return str(p)
    raise FileNotFoundError(f"font not found: {name or 'default'}")

def postscript_name(path):
    """Read name ID 6 from a TTF/OTF, which is what Photoshop uses to select a font."""
    data = Path(path).read_bytes()
    for i in range(struct.unpack(">H", data[4:6])[0]):
        tag, _, off, _ = struct.unpack(">4sIII", data[12+16*i:28+16*i])
        if tag == b"name":
            _, count, strings = struct.unpack(">HHH", data[off:off+6])
            for j in range(count):
                pid, _, _, nid, length, pos = struct.unpack(">6H", data[off+6+12*j:off+18+12*j])
                if nid == 6:
                    raw = data[off+strings+pos:off+strings+pos+length]
                    return raw.decode("utf-16-be" if pid in (0, 3) else "latin-1")
    return Path(path).stem

def _width(font, line, track, feats):
    kw = {"features": feats} if feats else {}
    return font.getlength(line, **kw) + track * max(len(line) - 1, 0)

def _wrap(font, text, width, track, feats):
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if line and _width(font, trial, track, feats) > width:
                out.append((line, False))
                line = word
            else:
                line = trial
        out.append((line, True))      # True marks a paragraph's last line
    return out

def _layout(specs, box_w, box_h, top_size):
    for size in range(top_size, 7, -2):
        blocks, y, ok = [], 0, True
        for i, (name, s) in enumerate(specs):
            px = max(8, round(size / PHI ** i))
            font = ImageFont.truetype(s["font"], px)
            track = s["tracking"] * px / 1000
            feats = list(s["features"]) + (["smcp"] if s["case"] == "smallcaps" else [])
            text = s["text"].upper() if s["case"] == "upper" else s["text"]
            lines = []
            for line, last in _wrap(font, text, box_w, track, feats):
                w = _width(font, line, track, feats)
                ok &= w <= box_w
                lines.append((line, last, y, w))
                y += round(px * s["leading"])
            blocks.append((name, s, font, px, track, feats, lines))
            y += round(px / PHI)
        if ok and y <= box_h:
            return blocks, y
    raise ValueError("text is too long for this layout")

def _draw_line(draw, x, y, line, font, track, feats, gap, **style):
    if features.check("raqm") and feats:
        style["features"] = feats
    if not track and not gap:          # whole line keeps kerning and ligatures
        draw.text((x, y), line, font=font, **style)
        return
    for i, ch in enumerate(line):      # tracked or justified: place each glyph
        dx = font.getlength(line[:i]) + track * i + gap * line[:i].count(" ")
        draw.text((x + dx, y), ch, font=font, **style)

def typeset(photo, levels, out_dir, layout="spiral", subject_mask=None):
    base = ImageOps.exif_transpose(Image.open(photo)).convert("RGBA")
    W, H = base.size
    specs = []
    for name in LEVELS:
        if levels.get(name, {}).get("text"):
            s = {**DEFAULTS, **levels[name]}
            s["font"] = find_font(s["font"])
            specs.append((name, s))
    if not specs:
        raise ValueError("give text for at least one of: " + ", ".join(LEVELS))
    if any(s["depth"] == "behind" for _, s in specs) and not subject_mask:
        raise ValueError("depth='behind' needs a subject mask")

    edges = base.convert("L").filter(ImageFilter.FIND_EDGES)
    boxes = [(int(a*W), int(b*H), int(c*W), int(d*H)) for a, b, c, d in LAYOUTS[layout]]
    l, t, r, b = min(boxes, key=lambda bx: ImageStat.Stat(edges.crop(bx)).mean[0])
    blocks, total = _layout(specs, r - l, b - t, int(H * .14))
    y0 = t + (b - t - total) // 2
    light = ImageStat.Stat(base.crop((l, t, r, b)).convert("L")).mean[0] > 140

    text_layers, records = {}, []
    for name, s, font, px, track, feats, lines in blocks:
        layer = Image.new("RGBA", base.size)
        draw = ImageDraw.Draw(layer)
        color = s["color"] or ("#111111" if light else "#ffffff")
        for line, last, y, w in lines:
            spare, gap, x = (r - l) - w, 0, l
            if s["align"] == "center": x = l + spare / 2
            elif s["align"] == "right": x = l + spare
            elif s["align"] == "justify" and not last and line.count(" "):
                gap = spare / line.count(" ")
            _draw_line(draw, x, y0 + y, line, font, track, feats, gap,
                       fill=color, stroke_width=s["stroke"], stroke_fill=s["stroke_color"])
            records.append({"level": name, "text": line, "x": round(x, 1),
                            "y": y0 + y + font.getmetrics()[0], "size": px,
                            "tracking": s["tracking"], "color": color.lstrip("#"),
                            "font": s["ps_font"] or postscript_name(s["font"]),
                            "case": s["case"], "opacity": round(s["opacity"] * 100),
                            "depth": s["depth"]})
        if s["shadow"]:
            alpha = ImageChops.offset(layer.getchannel("A"), max(1, px//30), max(1, px//30))
            shade = Image.new("RGBA", base.size, "#ffffff" if light else "#000000")
            shade.putalpha(alpha.filter(ImageFilter.GaussianBlur(max(1, px//18))))
            layer = Image.alpha_composite(shade, layer)
        layer.putalpha(layer.getchannel("A").point(lambda v: round(v * s["opacity"])))
        text_layers[name] = (s["depth"], layer)

    stack = [("photo", base)]
    stack += [(n, im) for n, (d, im) in text_layers.items() if d == "behind"]
    if subject_mask:
        mask = Image.open(subject_mask).convert("L")
        if mask.size != base.size:
            raise ValueError("mask must match the photo's size")
        cut = base.copy()
        cut.putalpha(mask)
        stack.append(("subject", cut))
    stack += [(n, im) for n, (d, im) in text_layers.items() if d != "behind"]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    merged, items = Image.new("RGBA", base.size), []
    for name, image in stack:
        image.save(out / f"{name}.png")
        items.append({"name": name, "path": out / f"{name}.png"})
        merged = Image.alpha_composite(merged, image)
    merged.convert("RGB").save(out / "final.png")
    export_openraster(items, out / "project.ora")
    (out / "photoshop.jsx").write_text(_jsx(records, bool(subject_mask)), encoding="utf-8")
    return out

def _jsx(records, has_subject):
    """ExtendScript that rebuilds the design with editable Photoshop text layers."""
    return """var recs=%s, hasSubject=%s;
app.preferences.rulerUnits=Units.PIXELS; app.preferences.typeUnits=TypeUnits.PIXELS;
var dir=new File($.fileName).parent;
var doc=app.open(new File(dir+"/photo.png"));
doc.resizeImage(undefined,undefined,72,ResampleMethod.NONE);
function addText(depth){ for(var i=0;i<recs.length;i++){ var r=recs[i];
  if(r.depth!=depth||r.text=="") continue;
  var layer=doc.artLayers.add(); layer.kind=LayerKind.TEXT; layer.name=r.level;
  var t=layer.textItem; t.contents=r.text; t.font=r.font; t.size=new UnitValue(r.size,"px");
  t.position=[r.x,r.y]; t.tracking=r.tracking;
  if(r["case"]=="smallcaps") t.capitalization=TextCase.SMALLCAPS;
  var c=new SolidColor(); c.rgb.hexValue=r.color; t.color=c; layer.opacity=r.opacity; }}
addText("behind");
if(hasSubject){ var s=app.open(new File(dir+"/subject.png"));
  s.activeLayer.duplicate(doc,ElementPlacement.PLACEATBEGINNING);
  s.close(SaveOptions.DONOTSAVECHANGES); app.activeDocument=doc;
  doc.activeLayer=doc.layers[0]; }
addText("front");
""" % (json.dumps(records), "true" if has_subject else "false")
