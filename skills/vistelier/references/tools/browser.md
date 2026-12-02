# Browser (Playwright)

Tested here: Playwright 1.64.1 (`playwright --version` prints `Version 1.64.1`), Chromium, Linux,
headless. Detected as tool `browser`, command `playwright`. It serves two capabilities: `web`
(look at a page or prototype) and `capture` (screenshot or PDF of an HTML file or a local page).
It is also the fallback for `ui` when FigCraft is missing.

The CLI is always headless. Local files are opened with a `file://` URL and an absolute path.
Vistelier's `vst.py capture` accepts a local file or a loopback URL (`localhost`, `127.0.0.1`,
`::1`) and renders at an exact viewport size; remote URLs are refused.

```sh
# screenshot of the visible viewport
playwright screenshot --viewport-size=1280,800 file:///abs/path/page.html out.png

# the whole scrollable page
playwright screenshot --full-page --viewport-size=1280,800 file:///abs/path/page.html out.png

# wait for a selector or a pause (milliseconds) before capturing
playwright screenshot --wait-for-selector "#ready" file:///abs/path/page.html out.png
playwright screenshot --wait-for-timeout 500 file:///abs/path/page.html out.png

# dark mode, or a phone (Chromium device; iPhone devices need WebKit: `playwright install webkit`)
playwright screenshot --color-scheme dark file:///abs/path/page.html dark.png
playwright screenshot --device "Pixel 7" file:///abs/path/page.html phone.png

# PDF of a page
playwright pdf file:///abs/path/page.html out.pdf
```

Notes
- Every command above was run on a one-heading page here and wrote its file (the `Pixel 7` shot is 1081 x 2202 px).
- The first run needs the browser binary installed (`playwright install chromium`); give the
  client that command to run in their own terminal, never run it yourself.
- Pages that load fonts or images from the network need the network: use local files.
- Check the result: open the PNG (size, not blank) before showing it to the client.
