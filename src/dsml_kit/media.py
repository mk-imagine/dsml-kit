"""Show figures and videos in a notebook cell.

Images and videos are files shared on Google Drive as "Anyone with the link",
fetched by their file id, or files on this computer, named by ``local``. YouTube
videos play in YouTube's own player.
"""

import base64
import re
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import gdown
from gdown.exceptions import FileURLRetrievalError
from IPython.display import HTML, Image, display

__all__ = ["show_image", "show_video", "show_youtube"]

_ID = re.compile(r"[A-Za-z0-9_-]+")
_RASTER = ("gif", "png", "jpeg")


def show_image(file_id="", width=None, local=None):
    """Show an image from Google Drive or this computer: SVG, GIF, PNG or JPEG.

    Parameters
    ----------
    file_id : str
        The Drive file id, or the file's share link. The file must be shared
        as "Anyone with the link". An empty id prints a note instead of
        failing, so a notebook still runs while a figure is a placeholder.
    width : int, optional
        Width in pixels. Without it the image keeps its own size.
    local : str or Path, optional
        A file on this computer, such as ``"figures/plan.svg"``; a relative path
        starts at the notebook's folder. When the file exists it is shown and
        nothing is fetched; when it does not, as in Colab, the Drive file is.

    The format is read from the file's contents, not from its name.
    """
    _check_width(width, "show_image")
    data, name = _load(file_id, local, "show_image")
    if data is None:
        return
    fmt = _detect_format(data)
    if fmt == "svg":
        _show_svg(data, width)
    elif fmt in _RASTER:
        _show_raster(data, fmt, width)
    elif fmt == "mp4":
        print(f"show_image: {name!r} is an MP4 video; use show_video.")
    else:
        print(f"show_image: {name!r} is not a GIF, PNG, JPEG or SVG file.")


def show_video(file_id="", width=None, local=None):
    """Show an MP4 video from Google Drive or this computer, in the browser's own player.

    The player has play and pause, a scrubber and fullscreen, and loops.

    Parameters
    ----------
    file_id : str
        The Drive file id, or the file's share link. The file must be shared
        as "Anyone with the link". An empty id prints a note instead of
        failing.
    width : int, optional
        Largest width in pixels. Without it the video fills the width of the
        cell; either way it shrinks to fit a narrower cell.
    local : str or Path, optional
        A file on this computer, such as ``"videos/loop.mp4"``; a relative path
        starts at the notebook's folder. When the file exists it is shown and
        nothing is fetched; when it does not, as in Colab, the Drive file is.
    """
    _check_width(width, "show_video")
    data, name = _load(file_id, local, "show_video")
    if data is None:
        return
    fmt = _detect_format(data)
    if fmt == "mp4":
        _show_mp4(data, width)
    elif fmt in (*_RASTER, "svg"):
        print(f"show_video: {name!r} is an image; use show_image.")
    else:
        print(f"show_video: {name!r} is not an MP4 file.")


def show_youtube(video, width=None):
    """Show a YouTube video in YouTube's own player.

    Parameters
    ----------
    video : str
        A video id, or a YouTube link (watch, youtu.be, embed or shorts). A
        ``t=`` or ``start=`` on the link, such as ``t=90`` or ``t=1m30s``,
        sets the start time. An empty value prints a note instead of failing.
    width : int, optional
        Width in pixels. Without it the player fills the width of the cell;
        either way it shrinks to fit a narrower cell and stays 16:9.
    """
    _check_width(width, "show_youtube")
    if not video:
        print("show_youtube: no video id set yet.")
        return
    vid, start = _youtube_id(video)
    if vid is None:
        print(f"show_youtube: {video!r} is not a YouTube video id or link.")
        return
    src = f"https://www.youtube.com/embed/{vid}" + (f"?start={start}" if start else "")
    size = f"{width}px" if width else "100%"
    # An unlisted video plays in an embedded player only when a referrer
    # reaches YouTube; without `referrerpolicy` Colab's output frame sends none
    # and the player shows "Video player configuration error, Error 153".
    display(HTML(
        f'<div style="width:{size};max-width:100%;margin:0 auto">'
        '<div style="position:relative;width:100%;height:0;padding-bottom:56.25%">'
        f'<iframe src="{src}"'
        ' style="position:absolute;top:0;left:0;width:100%;height:100%" frameborder="0"'
        ' allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope;'
        ' picture-in-picture; web-share"'
        ' referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>'
        '</div>'
        '<div style="padding-top:6px;font-family:sans-serif;font-size:13px">'
        f'<a href="https://www.youtube.com/watch?v={vid}" target="_blank"'
        ' rel="noopener">Watch on YouTube</a></div></div>'
    ))


def _check_width(width, caller):
    if width is None:
        return
    if isinstance(width, bool) or not isinstance(width, int):
        raise TypeError(f"{caller}: width is a whole number of pixels, not {width!r}")
    if width <= 0:
        raise ValueError(f"{caller}: width must be positive, not {width!r}")


def _drive_id(value):
    """The file id in a Drive id or share link, or None."""
    raw = str(value).strip()
    if "/" in raw:
        parts = urlparse(raw if "://" in raw else "https://" + raw)
        found = re.search(r"/d/([^/]+)", parts.path)
        raw = found.group(1) if found else (parse_qs(parts.query).get("id") or [""])[0]
    return raw if _ID.fullmatch(raw) else None


def _load(file_id, local, caller):
    """(bytes, name for messages): the local file if it exists, else the Drive file."""
    if local is not None:
        path = Path(local).expanduser()
        if path.is_file():
            return path.read_bytes(), str(local)
        if not file_id:
            print(f"{caller}: no file at {str(local)!r}, and no file id set yet.")
            return None, str(local)
    return _fetch(file_id, caller), file_id


def _fetch(file_id, caller):
    """The bytes of a Drive file, or None after printing why there are none."""
    if not file_id:
        print(f"{caller}: no file id set yet.")
        return None
    fid = _drive_id(file_id)
    if fid is None:
        print(f"{caller}: {file_id!r} is not a Drive file id or share link.")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "download"
        try:
            gdown.download(f"https://drive.google.com/uc?id={fid}", str(path), quiet=True)
        except FileURLRetrievalError:
            print(
                f"{caller}: could not fetch {file_id!r}. Check the id, and that the file"
                ' is shared as "Anyone with the link".'
            )
            return None
        return path.read_bytes()


def _detect_format(data):
    """'gif', 'png', 'jpeg', 'svg' or 'mp4', read from the file's first bytes; else None."""
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[4:8] == b"ftyp":
        return None if data[8:12] == b"qt  " else "mp4"
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.startswith(b"<svg") or (
        head.startswith((b"<?xml", b"<!--", b"<!DOCTYPE")) and b"<svg" in head
    ):
        return "svg"
    return None


def _youtube_id(value):
    """(video id, start in seconds or None) from a YouTube id or link; (None, None) if neither."""
    raw = str(value).strip()
    start = None
    if "/" in raw:
        parts = urlparse(raw if "://" in raw else "https://" + raw)
        query = parse_qs(parts.query)
        raw = query["v"][0] if "v" in query else parts.path.rstrip("/").rsplit("/", 1)[-1]
        start = _seconds((query.get("t") or query.get("start") or [""])[0])
    return (raw, start) if _ID.fullmatch(raw) else (None, None)


def _seconds(value):
    """Seconds in a YouTube time such as '90', '90s' or '1h2m3s'; None when absent or zero."""
    found = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?", value)
    if not value or found is None:
        return None
    hours, minutes, seconds = (int(g) if g else 0 for g in found.groups())
    return hours * 3600 + minutes * 60 + seconds or None


def _show_raster(data, fmt, width):
    display(Image(data=data, format=fmt, width=width))


def _show_svg(data, width):
    b64 = base64.b64encode(data).decode("ascii")
    size = f' width="{width}"' if width else ""
    display(HTML(f'<img src="data:image/svg+xml;base64,{b64}"{size}>'))


def _show_mp4(data, width):
    b64 = base64.b64encode(data).decode("ascii")
    limit = f"max-width:{width}px;" if width else ""
    display(HTML(
        '<video controls loop muted playsinline preload="auto"'
        ' controlslist="nodownload noremoteplayback" disablepictureinpicture'
        f' style="width:100%;{limit}display:block;margin:0 auto"'
        f' src="data:video/mp4;base64,{b64}"></video>'
    ))
