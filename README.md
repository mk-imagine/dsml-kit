# dsml-kit

Helpers for course notebooks that run in Google Colab or on your own computer.

## Install

In a notebook cell:

```python
%pip install -q "git+https://github.com/mk-imagine/dsml-kit"
```

This installs the newest version. To keep one release, add its tag: `dsml-kit@v0.2.0`.

## Use

```python
from dsml_kit import show_image, show_video, show_youtube

show_image("<Drive file id>", width=960)
show_video("<Drive file id>")
show_image("<Drive file id>", local="figures/plan.svg")
show_youtube("https://youtu.be/<video id>?t=1m30s")
```

| Function | Shows | `width`, in pixels |
|---|---|---|
| `show_image` | An SVG, GIF, PNG or JPEG file on Google Drive. The format is read from the file itself. | The image's width. Without it, the image keeps its own size. |
| `show_video` | An MP4 file on Google Drive, in the browser's own player: play and pause, scrubber, fullscreen, looping. | The largest width. Without it, the video fills the cell. |
| `show_youtube` | A YouTube video in YouTube's player. Takes an id or any YouTube link; `t=` or `start=` on the link sets the start time. | The player's width. Without it, the player fills the cell. |

Drive files must be shared as "Anyone with the link". The functions take the file id or the share link.

### Files on your own computer

`show_image` and `show_video` take `local`, the path of a file. A relative path starts at the notebook's folder. If the file exists, it is shown and nothing is fetched. If it does not, the Drive file is used. So one cell shows your working copy while you write and review a notebook, and the shared Drive file in Colab. Leave the id empty until the file is on Drive:

```python
show_video("", width=960, local="videos/loop.mp4")
```

An empty id prints a note instead of failing, so a notebook still runs while a figure is a placeholder. A file that cannot be fetched, or is not the expected kind, also prints a one-line note.

## Versions

A notebook that names no tag gets whatever is on `main`, so `main` must always work with every notebook already in use. Release tags are never moved or deleted. Versions follow [semantic versioning](https://semver.org): a new function is a minor release, and a change that breaks an existing call is a major release.

## Development

```sh
pip install -e ".[test]"
pytest
```
