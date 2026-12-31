# serendipity-marketing

Improves the texts of a serendipity-format folder before it is uploaded. It is a separate
package beside the format library: the library never talks to outside services, this tool
does. Python 3.11+; it needs only the format library.

With an AI model, it rewrites the description and suggests titles and tags, for viewers and
for search. A person always chooses and reads the result: there is no automatic mode. The design is in [`docs/MARKETING.md`](../docs/MARKETING.md).

## Install

Pin a tag that contains this folder:

```bash
pip install "serendipity-marketing @ git+https://github.com/alessioricco/serendipity-format@vX.Y.Z#subdirectory=marketing"
```

## Settings

Copy `.env.example` to `.env` in the folder you run the command from (or pass
`--env-file FILE`). Environment variables with the same names win over the file.

| Name | Meaning |
|---|---|
| `SERENDIPITY_AI_URL` | Address of the server, up to and including `/v1` |
| `SERENDIPITY_AI_MODEL` | Name of the model; leave it empty if the server chooses it |
| `SERENDIPITY_AI_KEY` | API key, only if the server needs one |

Any server with the OpenAI-style chat interface (`/chat/completions`) works. It receives
the title, language, tags and description of the video. Never commit the `.env` file.

## Description

```bash
serendipity-marketing improve FOLDER --dry-run   # print a suggestion, change nothing
serendipity-marketing improve FOLDER             # change the description
# read youtube.txt, then:
python -m serendipity_format seal FOLDER
```

An answer is used only if it follows the format's limits, keeps every link, hashtag and
number of the original, and adds no new ones. Otherwise the model is asked again, three times
at most. Chapters are not sent and stay as they are.

## Title and tags

```bash
serendipity-marketing suggest FOLDER                     # five titles and a list of tags
serendipity-marketing apply FOLDER --title 2 --tags      # use title 2 and the tags
serendipity-marketing apply FOLDER --own-title "My title"
```

- `suggest` changes nothing: it saves the suggestions in `source/marketing/`, so that
  `apply` uses exactly what you read. The folder stays sealed.
- `apply` takes a title, the tags, or both. Run it for one folder at a time.
- Titles and tags with numbers, links or hashtags that are not in the video's own texts are
  dropped, and so are those over the limits.

## For all of them

- **Other facts are not checked: read the result before you seal.** A title can still say a
  little more than the video does.
- A sealed folder is reopened by a change, and must be sealed again before it can be
  uploaded. If anything fails before that, the folder stays as it was, still sealed.
- A folder that has errors is refused.
- The original texts are kept in `source/marketing/`.
  `serendipity-marketing restore FOLDER` puts them all back; `--only title`,
  `--only description` or `--only tags` puts back one.
- Asking again starts from the original, not from the improved text, unless you edited the
  text in between.

## Development

```bash
PYTHONPATH=python/src:marketing/src python3 -m unittest discover -s marketing/tests
```

The tests use a fake AI server on this machine.
