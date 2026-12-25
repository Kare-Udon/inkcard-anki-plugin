# InkCards Anki Add-on

## Release compatibility

- Starting with 0.3.0, any device and Anki add-on releases sharing MAJOR.MINOR must interoperate in both directions. Never gate pairing, core sync, review upload, or offline study on a patch match.
- Negotiate optional features by capability. Preserve existing wire formats and safe fallbacks. If a feature needs a newer peer, prompt at point of use and name the side to update. Keep unrelated operations available.
- Test newer and older peers in both directions, including missing capabilities. Ship macOS Apple Silicon and Windows x64 add-on packages with the same release version.
