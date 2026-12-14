# Browser capture: mock traversal and page screenshots

How to drive the Cursor IDE browser and get usable screenshots, for Stage 2's mock traversal and for Stage 6 and 7 screenshots of local Synapse. From the first Stage 2 run (2026-10-13) and Locations run 01's Stage 7 (incident IN-5). Live OneStream has its own procedure: [live-replay.md](live-replay.md).

## Serving a local mock file

The Cursor browser blocks `file://`. Copy the mock folder **without `uploads/`** to a temporary folder, serve it with `python -m http.server <port> --bind 127.0.0.1 --directory <absolute path of the copy>`, check that the directory listing has no `uploads/` before opening the page, and stop the server when done. Leaving out `uploads/` also keeps the shipped-UI screenshots out of reach, so Stage 2's blindness holds by construction. Never start the server from the current directory: in run 02 a `cd` that did not take served the original folder (IN-1).

## Capturing

| Tool | What happens | Use |
| --- | --- | --- |
| `browser_take_screenshot` | Captures only the visible panel (1024 x 407 in run 01); element captures are cropped; an absolute output path fails (it writes under Cursor's temp screenshots folder) | A quick look, not evidence |
| `Emulation.setDeviceMetricsOverride` | Above about 730 px tall, Electron repaints the top of the page into the bottom band (tiled capture) | Keep the height at 720 or less |
| `Page.captureScreenshot` with a `clip.scale` other than 1 | Tiled, like the above | Do not use |
| **Default, mock and local Synapse:** `document.documentElement.style.zoom = innerWidth / 1440`, then a plain `Page.captureScreenshot` | A 1440 px layout without emulation | Stage 2 renders, Stage 6 checkpoints, Stage 7 evidence |
| Local Synapse: emulate 1440 x 720, then `Page.captureScreenshot` with `clip: {x: 0, y: 0, width: 1440, height: 720, scale: 1}` | Clean in Locations run 01; tiled on local Synapse in run 02 | Only if the zoom recipe misbehaves |

- **Take each capture twice** after an action. The first can still show the previous frame.
- The browser saves large CDP responses as JSON files under `~\.cursor\browser-logs\`. Decode the newest capture with [`scripts/cdp_png.py`](../scripts/cdp_png.py) `<out.png>`.
- Clear device emulation (`Emulation.clearDeviceMetricsOverride`) before the turn ends.

## Interacting

- Under document zoom, ref clicks miss. Use DOM `.click()` through `Runtime.evaluate`, and for inputs the native value setter followed by an `input` event.
- The tab can close with no error (twice in the first Stage 2 run). Check `browser_tabs` before each batch and reopen the URL.
- On the Aether v2 export, the app instance was reachable through the React fiber's `stateNode.logic`, so the mock's own `go(screen, extra)` jumped straight to a screen. Use the mock's own navigation function when it exists; record the call in `00-mock.md`.

## Known artifacts

- **False hydration warning.** The browser tool adds `data-cursor-ref` attributes to the DOM, and Next reports them as a hydration mismatch ("1 Issue" overlay). It is a harness artifact, not a page defect; note it once in the evidence and do not fix the page for it.
## Time

The first Stage 2 traversal took about 25 minutes, most of it these workarounds; with this recipe the second session captured seven states in about 5. Stage 7's capture workaround cost about 6 minutes in run 01.
