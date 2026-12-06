# Lexi Anime poster library

This repository is the canonical source for poster files used by the Search website and Telegram Mini App.

## Current library

- 140 anime poster files and 140 matching entries in `posters.json`.
- Original JPEG/PNG files are retained; this repository does not recompress or alter artwork.
- The website reads `posters.json` and uses the immutable jsDelivr URL in `base_url`.

## How the website resolves a poster

1. The website fetches the anime catalogue from the existing Search API.
2. It fetches `posters.json` from this repository.
3. It normalizes each anime title to a lowercase ASCII slug (non-alphanumeric runs become `-`) and looks up that slug in `posters`.
4. When a match exists, the manifest URL overrides the catalogue poster URL for the card image. If no match exists, the catalogue artwork remains available as fallback.

Keep the JSON manifest at version 1 until the website consumer is deliberately migrated.

## Adding or replacing a poster

1. Add the image under `posters/` using a stable, descriptive filename.
2. Add exactly one slug-to-filename entry to `posters.json`.
3. Add the same entry to `POSTERS` in `posters.py`.
4. When publishing a new asset snapshot, update both `base_url` values to a 40-character commit SHA that contains the complete `posters/` directory. Do not point production URLs at the moving `main` branch.
5. Open a pull request. The validation workflow checks image signatures, missing/orphan files, duplicate mappings, Python/JSON parity, and the pinned CDN snapshot.

## Image delivery and performance

- Production URLs stay pinned to an immutable commit so CDN caches cannot silently serve different bytes after a later push.
- Keep lazy loading and responsive card dimensions in the website.
- Do not replace original files in bulk with WebP/AVIF until a verified conversion pipeline, visual comparison, and fallback strategy are in place. Existing JPEG/PNG URLs remain supported.
- Cloudflare R2 is intentionally not required. Add object storage only if GitHub/jsDelivr bandwidth or operational limits justify migration.

## Validation

Run locally from the repository root:

```bash
python scripts/validate_manifest.py
```
