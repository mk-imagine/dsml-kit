import base64
import importlib.metadata
import re

import pytest
from gdown.exceptions import FileURLRetrievalError
from IPython.display import HTML, Image

import dsml_kit
from dsml_kit import media, show_image, show_video, show_youtube

GIF = b"GIF89a" + bytes(20)
PNG = b"\x89PNG\r\n\x1a\n" + bytes(20)
JPEG = b"\xff\xd8\xff\xe0" + bytes(20)
MP4 = b"\x00\x00\x00\x20ftypisom" + bytes(20)
MOV = b"\x00\x00\x00\x14ftypqt  " + bytes(20)
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
SVG_XML = b'\xef\xbb\xbf<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"></svg>'
VID = "dQw4w9WgXcQ"


class FakeDrive:
    def __init__(self):
        self.files = {}
        self.urls = []

    def download(self, url, output, quiet=False):
        self.urls.append(url)
        fid = url.rsplit("=", 1)[1]
        if fid not in self.files:
            raise FileURLRetrievalError("Cannot retrieve the public link of the file.")
        with open(output, "wb") as fh:
            fh.write(self.files[fid])
        return output


@pytest.fixture
def drive(monkeypatch):
    fake = FakeDrive()
    monkeypatch.setattr(media.gdown, "download", fake.download)
    return fake


@pytest.fixture
def shown(monkeypatch):
    out = []
    monkeypatch.setattr(media, "display", out.append)
    return out


def data_uri(html, mime):
    return base64.b64decode(re.search(rf'src="data:{mime};base64,([^"]+)"', html).group(1))


def test_public_api():
    assert dsml_kit.__all__ == ["show_image", "show_video", "show_youtube"]
    assert importlib.metadata.version("dsml-kit") == dsml_kit.__version__


@pytest.mark.parametrize(
    "data, fmt",
    [(GIF, "gif"), (b"GIF87a" + bytes(4), "gif"), (PNG, "png"), (JPEG, "jpeg"), (MP4, "mp4"),
     (MOV, None), (SVG, "svg"), (SVG_XML, "svg"), (b"<!-- figure -->\n<svg></svg>", "svg"),
     (b"<!DOCTYPE html><html></html>", None), (b"", None)],
)
def test_detect_format(data, fmt):
    assert media._detect_format(data) == fmt


def test_show_image_svg(drive, shown):
    drive.files["abc"] = SVG
    show_image("abc", width=960)
    [out] = shown
    assert isinstance(out, HTML)
    assert data_uri(out.data, "image/svg\\+xml") == SVG
    assert 'width="960"' in out.data


def test_show_image_svg_own_size(drive, shown):
    drive.files["abc"] = SVG_XML
    show_image("abc")
    assert "width=" not in shown[0].data


@pytest.mark.parametrize("data, fmt", [(GIF, "gif"), (PNG, "png"), (JPEG, "jpeg")])
def test_show_image_raster(drive, shown, data, fmt):
    drive.files["abc"] = data
    show_image("abc", width=500)
    [out] = shown
    assert isinstance(out, Image)
    assert (out.data, out.format, out.width) == (data, fmt, 500)


@pytest.mark.parametrize(
    "link",
    ["https://drive.google.com/file/d/abc_-1/view?usp=sharing",
     "drive.google.com/file/d/abc_-1/view",
     "https://drive.google.com/open?id=abc_-1",
     "  abc_-1  "],
)
def test_drive_share_links(drive, shown, link):
    drive.files["abc_-1"] = PNG
    show_image(link)
    assert drive.urls == ["https://drive.google.com/uc?id=abc_-1"]
    assert len(shown) == 1


@pytest.mark.parametrize("show", [show_image, show_video])
def test_no_id_yet(drive, shown, capsys, show):
    show("")
    assert capsys.readouterr().out == f"{show.__name__}: no file id set yet.\n"
    assert drive.urls == [] and shown == []


@pytest.mark.parametrize("show", [show_image, show_video])
def test_not_shared(drive, shown, capsys, show):
    show("missing")
    assert 'could not fetch \'missing\'' in capsys.readouterr().out
    assert shown == []


@pytest.mark.parametrize("bad", ["a b", "<script>", "https://drive.google.com/drive/my-drive"])
def test_not_a_drive_id(drive, shown, capsys, bad):
    show_image(bad)
    assert "is not a Drive file id or share link" in capsys.readouterr().out
    assert drive.urls == [] and shown == []


def test_show_image_given_a_video(drive, shown, capsys):
    drive.files["abc"] = MP4
    show_image("abc")
    assert "use show_video" in capsys.readouterr().out
    assert shown == []


def test_show_image_unknown_format(drive, shown, capsys):
    drive.files["abc"] = b"<!DOCTYPE html><html></html>"
    show_image("abc")
    assert "is not a GIF, PNG, JPEG or SVG file" in capsys.readouterr().out
    assert shown == []


def test_show_video(drive, shown):
    drive.files["abc"] = MP4
    show_video("abc", width=800)
    [out] = shown
    assert out.data.startswith("<video controls loop muted playsinline")
    assert data_uri(out.data, "video/mp4") == MP4
    assert "width:100%;max-width:800px;" in out.data


def test_show_video_fills_cell(drive, shown):
    drive.files["abc"] = MP4
    show_video("abc")
    assert "max-width" not in shown[0].data


@pytest.mark.parametrize("data, says", [(GIF, "use show_image"), (SVG, "use show_image"), (MOV, "is not an MP4 file")])
def test_show_video_given_other_files(drive, shown, capsys, data, says):
    drive.files["abc"] = data
    show_video("abc")
    assert says in capsys.readouterr().out
    assert shown == []


@pytest.mark.parametrize("show, data, name", [(show_image, SVG, "a b.svg"), (show_image, PNG, "a.png"), (show_video, MP4, "a.mp4")])
@pytest.mark.parametrize("file_id", ["", "abc"])
def test_local_file_is_shown_without_drive(drive, shown, tmp_path, monkeypatch, show, data, name, file_id):
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / name).write_bytes(data)
    monkeypatch.chdir(tmp_path)
    show(file_id, width=960, local=f"media/{name}")
    show(file_id, width=960, local=tmp_path / "media" / name)
    assert len(shown) == 2 and drive.urls == []


def test_local_shows_the_same_output_as_drive(drive, shown, tmp_path):
    drive.files["abc"] = MP4
    (tmp_path / "a.mp4").write_bytes(MP4)
    show_video("abc")
    show_video(local=tmp_path / "a.mp4")
    assert shown[0].data == shown[1].data


def test_missing_local_file_falls_back_to_drive(drive, shown):
    drive.files["abc"] = PNG
    show_image("abc", local="figures/none.png")
    assert drive.urls == ["https://drive.google.com/uc?id=abc"]
    assert len(shown) == 1


@pytest.mark.parametrize("show", [show_image, show_video])
def test_missing_local_file_and_no_id(drive, shown, capsys, show):
    show("", local="figures/none.svg")
    assert capsys.readouterr().out == f"{show.__name__}: no file at 'figures/none.svg', and no file id set yet.\n"
    assert drive.urls == [] and shown == []


def test_local_file_of_the_wrong_kind_is_named(drive, shown, tmp_path, capsys):
    (tmp_path / "a.mp4").write_bytes(MP4)
    show_image(local=tmp_path / "a.mp4")
    out = capsys.readouterr().out
    assert "a.mp4" in out and "use show_video" in out
    assert shown == []


@pytest.mark.parametrize(
    "value, start",
    [(VID, None),
     (f"https://www.youtube.com/watch?v={VID}", None),
     (f"https://www.youtube.com/watch?v={VID}&t=90", 90),
     (f"https://youtu.be/{VID}?t=1m30s", 90),
     (f"youtu.be/{VID}?t=1h2m3s", 3723),
     (f"https://www.youtube.com/embed/{VID}?start=15", 15),
     (f"https://www.youtube.com/shorts/{VID}", None),
     (f"https://youtu.be/{VID}?t=0", None)],
)
def test_show_youtube(shown, value, start):
    show_youtube(value)
    [out] = shown
    want = f'src="https://www.youtube.com/embed/{VID}' + (f"?start={start}" if start else "") + '"'
    assert want in out.data
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in out.data
    assert f'href="https://www.youtube.com/watch?v={VID}"' in out.data


def test_show_youtube_width(shown):
    show_youtube(VID, width=640)
    show_youtube(VID)
    assert "width:640px;max-width:100%" in shown[0].data
    assert "width:100%;max-width:100%" in shown[1].data


def test_show_youtube_no_id_yet(shown, capsys):
    show_youtube("")
    assert capsys.readouterr().out == "show_youtube: no video id set yet.\n"
    assert shown == []


@pytest.mark.parametrize("bad", ["not a link!", "https://www.youtube.com/watch?v=<x>"])
def test_show_youtube_bad_value(shown, capsys, bad):
    show_youtube(bad)
    assert "is not a YouTube video id or link" in capsys.readouterr().out
    assert shown == []


@pytest.mark.parametrize("show", [show_image, show_video, show_youtube])
@pytest.mark.parametrize("width, error", [("960px", TypeError), (960.0, TypeError), (True, TypeError), (0, ValueError)])
def test_width_must_be_pixels(drive, shown, show, width, error):
    with pytest.raises(error):
        show("", width=width)
