# Marketing layer: design note

Status: improving the description, suggesting titles and tags, and words on the thumbnail
are built in `marketing/` (see its README). The rest is a proposal. The open decisions are listed at the end and in `TODO.md`.

## Goal

Better titles, descriptions, tags and thumbnails for every video, from every app, without
each app building its own tools.

## Where it lives

A separate package, `serendipity-marketing`, in the `marketing/` folder of this repository
(owner, 2026-12-31), run as its own step between the producer and the seal:

```
producer ──► folder (unsealed) ──► marketing tool ──► seal ──► uploader
             video, metadata.json   SEO text, thumbnail     ready.json
```

Not in the format library:

- It will need dependencies (an image library, fonts). The library has none,
  and must stay that way (Farbound runs stdlib-only Python).
- It talks to outside services. The library never does.
- It will change often. The format should almost never change.

Not in the uploader:

- The uploader sends `metadata.json` exactly as written. Changing text or thumbnails at
  upload time would make YouTube differ from the sealed folder.
- Updating videos that are already live is a different job (the YouTube API's update
  calls). If it is wanted, that part belongs in the uploader.

## How it works on a folder

The marketing tool is an editor of the folder, on the producer's side. It is not a
consumer, so it may read and write `source/`.

1. Read `metadata.json` with the format library. Refuse a folder that is sealed, unless
   asked to reopen it (see "Seal point").
2. Write suggestions to `source/marketing/`, for example `suggestions.json` with title
   options and ranked tags. Nothing else changes yet. (`improve` is simpler: it changes the
   description directly, keeps the original there, and has `--dry-run` and `restore`.)
3. Apply the chosen suggestions: write `metadata.json` and `youtube.txt` with the format
   library (`write_metadata` / `writeMetadata`). The library's checks still apply: title
   1–100, total tags 500, chapters valid.
4. Thumbnail: draw a phrase on a base frame. Keep the clean frame as
   `source/marketing/thumbnail.original.*` so the text can be redrawn. Write the result as the
   folder's one `thumbnail.{jpg,png}`, within YouTube's size limits.
5. Validate the folder, then seal it (or leave sealing to the producer's existing step).

No format change is needed for any of this: drafts live in `source/`, which consumers
ignore and the seal does not cover.

## Choice, not overwrite

The producer's text is the default. The tool suggests; a person picks and reads the result.
What it replaces is kept in `source/marketing/`.

There is no automatic mode for now (owner, 2026-12-31): the model can add a small claim that
no check catches. Look at it again after about ten real videos. If nearly all texts were
approved unchanged, it could be allowed per app, ambient music first, never for explainers.

The tool never changes `made_for_kids` or `contains_synthetic_media`. Those stay the
producer app's settings.

## Seal point

Decided (owner, 2026-12-28): **B**. Producers keep sealing as their last step. The
marketing tool reopens a sealed folder, changes it, and seals it again, following SPEC 5.1.

The two options that were weighed:

- **A. The marketing step seals.** Producers get a setting to deliver unsealed, and the
  marketing tool seals after it runs. Clean, but each producer changes.
- **B. Reopen and reseal.** The tool removes `ready.json`, edits, validates and seals
  again. No producer change. A change made after upload does not reach the video that is
  already online. The uploader recognises an uploaded folder by its path as well as by the
  hash of `ready.json`, so a folder sealed again in place is not uploaded twice; a folder
  that is moved or renamed would be.

## Features, in a likely order

1. SEO text: the description, title options and tags ranked to fit 500 characters (built).
2. Thumbnail text overlay and size checks (built, with one look). Per-brand looks are open.
3. Frame scoring for the base frame (like Farbound's).
4. Translated titles and descriptions. This needs a new optional field in
   `metadata.json` (a minor, compatible change to format v1) and uploader support.
5. A queue file: which sealed folders to upload, when, and to which channel.

## Language and packaging

Python 3.11+, installed from git and pinned to a tag like the format library. The AI server
is any one with the OpenAI-style chat interface, self-hosted ones included. API keys stay in the tool's local
configuration, never in folders and never in a repository.

## Open decisions

- A second look for the thumbnail text of explainer videos. The first look (owner,
  2026-12-31) is Roman capitals with a warm glow and an italic line below.
- One tool for every brand, or brand settings per app.
