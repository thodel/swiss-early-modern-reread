from smr import iiif

V2 = {"label": "Band 1", "sequences": [{"canvases": [
    {"label": "[1]", "width": 2000, "height": 3000,
     "images": [{"resource": {"@id": "https://x/i3f/v20/111/full/full/0/default.jpg",
                              "service": {"@id": "https://x/i3f/v20/111"}}}]}]}]}
V3 = {"label": {"none": ["Urkundenbuch"]}, "items": [
    {"label": {"none": ["p. 1"]}, "width": 1800, "height": 2600,
     "items": [{"items": [{"body": {"id": "https://iiif.archive.org/image/iiif/3/a%2fb.jp2/full/max/0/default.jpg",
                                    "service": [{"id": "https://iiif.archive.org/image/iiif/3/a%2fb.jp2"}]}}]}]}]}


def test_pages_v2():
    p = iiif.pages(V2)
    assert p == [iiif.Page("[1]", 2000, 3000, "https://x/i3f/v20/111")]
    assert iiif.image_url(p[0], 1600) == "https://x/i3f/v20/111/full/1600,/0/default.jpg"
    assert iiif.title(V2) == "Band 1"


def test_pages_v3():
    p = iiif.pages(V3)
    assert p[0].service == "https://iiif.archive.org/image/iiif/3/a%2fb.jp2" and p[0].width == 1800
    assert p[0].label == "p. 1" and iiif.title(V3) == "Urkundenbuch"


def test_manifest_urls():
    assert iiif.manifest_url("erara", "123") == "https://www.e-rara.ch/i3f/v20/123/manifest"
    assert iiif.manifest_url("archive", "x").endswith("/iiif/3/x/manifest.json")
