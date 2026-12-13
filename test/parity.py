"""Python side of test/parity.test.mjs: run the Python library on the same inputs.

Reads {"metadata": [...], "numbers": [...]} as JSON on stdin and writes, for each
metadata object, the issues and (when valid) the canonical metadata.json, final
description and youtube.txt; and the JSON text of the numbers list.
"""

import json
import sys

from serendipity_format import Metadata, final_description, youtube_txt
from serendipity_format._json import dumps
from serendipity_format.metadata import check

cases = json.load(sys.stdin)
results = []
for data in cases["metadata"]:
    issues = check(data)
    valid = not issues
    results.append({
        "issues": [[i.code, i.path] for i in issues],
        "json": Metadata.from_dict(data).to_json() if valid else None,
        "final_description": final_description(data) if valid else None,
        "youtube_txt": youtube_txt(data) if valid else None,
    })
json.dump({"metadata": results, "numbers": dumps(cases["numbers"])}, sys.stdout)
