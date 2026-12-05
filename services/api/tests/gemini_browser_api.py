"""Run the live API with a deterministic Gemini stub for the browser smoke test."""

import sys
from pathlib import Path

import uvicorn

from p04 import gemini


def main():
    outage = Path(sys.argv[1])

    def generate(model, _key, _prompt, _data, schema, _timeout):
        assert model == gemini.DEFAULT_MODEL
        if outage.exists():
            raise gemini.Unavailable
        if "accept" in schema["properties"]:
            return {"accept": True}, {}
        return {"ids": [1]}, {}

    gemini._generate = generate
    uvicorn.run("main:app", host="127.0.0.1", port=15649)


if __name__ == "__main__":
    main()
