# serendipity-marketing

Improves the texts of a serendipity-format folder before it is uploaded. It is a separate
package beside the format library: the library never talks to outside services, this tool
does. Python 3.11+; it needs only the format library.

It does one thing today: it rewrites the description with an AI model, for viewers and for
search. The design is in [`docs/MARKETING.md`](../docs/MARKETING.md).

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

## Use

```bash
serendipity-marketing improve FOLDER --dry-run   # print a suggestion, change nothing
serendipity-marketing improve FOLDER             # change the description
# read youtube.txt, then:
python -m serendipity_format seal FOLDER
serendipity-marketing restore FOLDER             # put the original text back
```

- A sealed folder is reopened, and must be sealed again before it can be uploaded. If
  anything fails before that, the folder stays as it was, still sealed.
- A folder that has errors is refused.
- The original text is kept in `source/marketing/`. Running `improve` again starts from
  that original, not from the improved text, unless you edited the text in between.
- An answer is used only if it follows the format's limits, keeps every link, hashtag and
  number of the original, and adds no new ones. Otherwise the model is asked again, three times at
  most. **Other facts are not checked: read the result before you seal.**
- Only the description changes. Chapters are not sent and stay as they are.

## Development

```bash
PYTHONPATH=python/src:marketing/src python3 -m unittest discover -s marketing/tests
```

The tests use a fake AI server on this machine.
