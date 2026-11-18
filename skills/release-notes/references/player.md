# The player

`player/template.html` is a single page: a contents list (one row per chapter, New/Changed tag), a
browser-chrome frame whose URL bar follows the clip, the video stage with pop-in captions, one seek bar
for the whole tour (chapter segments, caption marks, drag to scrub, click a chapter name to jump), and an
"also new" list. Keys: Space pause, J/L back/ahead 3 s, arrows previous/next chapter, M sound.
Clips are base64 in the page and decoded to Blob URLs, so the file works offline and in sandboxed iframes.

## tour.json

```json
{
  "title": "What's new in Example since March 3",
  "heading_html": "What's new in <b>Example</b>",
  "host": "app.example.com",
  "chapters": [
    {
      "key": "star", "title": "Star documents", "subtitle": "From the table or the document", "tag": "New",
      "clip": "clips/star.mp4", "url": "/docs/demo",
      "notes": [[0.3, "Star a document from the table"], [4.05, "Or star it from the document page"]],
      "bar": [[4.05, "/docs/d/…"], [9.4, "/docs/starred"]],
      "clicks": [1.13, 4.33, 5.5]
    }
  ],
  "also_heading": "Also new", "also_intro": "Smaller changes that did not get a clip.",
  "also": [{ "title": "Edit in place.", "text": "Edit markdown right in the page." }],
  "audio": {
    "motif_intervals": [-2, 0, -5], "motif_name": "chorus hook",
    "reference_wav": "audio/reference_instrumental.wav",
    "clap_good": ["smooth funk background music with clean jazz guitar"],
    "clap_bad": ["cheesy elevator music"]
  }
}
```

- `notes`: caption text from that second of the clip. Notes before 1 s get no seek-bar mark.
- `bar`: URL-bar text from that second; a leading `~` replaces the host (e.g. `"~Claude Code"`).
- `clicks`: seconds from the clip start where a click sound plays.
- Chapter lengths come from ffprobe. Paths are relative to tour.json.
- `audio` is optional; the analysis tools use it.

## Size

Six 4K clips plus a 93 s 128 kbps MP3 made a 9.2 MB page. If the host caps uploads, lower the clip
scale (2x) or CRF before cutting content.
