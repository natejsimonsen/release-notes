# Shipping and verifying

## Before upload

1. Build with the final render; check the embedded audio is that render:
   decode the `MUSIC` base64 from the page and compare its md5 with `renders/final/music.mp3`
   (fixed-bitrate MP3s of equal length make identical page sizes, so size proves nothing).
2. Browser tests with real Chrome (`channel: 'chrome'`; bundled Chromium cannot play H.264 or AAC):
   - default load: count `AudioBufferSourceNode.start` calls (patch the prototype in an init script):
     one ~tour-length start for the bed at 0:00, then one short start per click at the right times.
   - `node scripts/test_player.mjs out/index.html` (autoplay allowed) and `--locked` (Chrome's real block,
     headless default policy): expect the pill visible, then the first click on the video starts sound and
     does NOT pause the video. Do not fake the block with a resume() that resolves; Chrome's stays pending.
   - seek across a chapter: only one bed start (no restart at natural chapter changes).
3. Make the preview MP4 and get the owner's "upload".

## Upload

Upload to your host (an internal doc portal, S3 + CDN, GitHub Pages). Note the previous version number
so you can roll back, and record each version and what changed in NOTES.md.

## After upload

- Load the live page in headless Chrome (with the host's auth cookie), find the frame holding the player,
  and check for page errors and that the bed starts.
- If the host embeds documents in an iframe, sound before a click inside the frame needs the parent to
  delegate it: `<iframe allow="autoplay" ...>`. Check the live attribute. With it, Chrome plays sound as
  soon as the tour opens if the reader already clicked somewhere in the host app (in-app navigation).
  A fresh tab from a chat link still needs one click; Safari may always need one.
- Page scripts cannot fake that click: synthetic events are untrusted and grant no user activation.
  The only way to get sound on a cold load is browser policy (Chrome `AutoplayAllowlist` pushed by IT).
- Automated browsers sometimes count as "already interacted"; treat cold-load autoplay results from
  automation as inconclusive and ask the owner to try a fresh tab.
- Verify a host-side change on the live system after deploy (served attribute, running build), not from
  the merge.
