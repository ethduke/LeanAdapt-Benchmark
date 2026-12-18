"""Read only checksum-bound public files. Never execute code from a data archive."""

import csv
import gzip
import hashlib
import io
import json
import zipfile
from pathlib import Path

GRADE = Path(__file__).parent / "assets"
ARCHIVE = "c696324486aec9449d3d821ad09b474eabbcc45374c08db3474c9164a4205561"
ORIGIN = "2c38e75ddd473d99ad77eeb2aa56697c1b4d5fc7aa8f4fb4e557d0a21be9528a"
PIN = "0df444a360eaa60ab8c11dca51a86af692955474"
LEVELS = tuple(f"L{i}" for i in range(5))
TRACKS = ("full", "step", "reconstruction")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assets():
    pins = json.loads((GRADE / "hashes.json").read_bytes())
    require(pins["GradeOrigin.lean"] == ORIGIN, "wrong grader")
    for path, h in pins.items():
        require(sha((GRADE / path).read_bytes()) == h, "changed asset " + path)
    return json.loads((GRADE / "protocol.json").read_bytes())


def observations():
    with gzip.open(GRADE / "observations.csv.gz", "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


class Dataset:
    pin = PIN

    def __init__(self, path, split="baseline", track=None, limit=None):
        self.protocol = assets()
        self.grader = (GRADE / "GradeOrigin.lean").read_text(encoding="utf-8")
        self.tasks = {}
        self.sample = {}
        with Path(path).open("rb") as f:
            h = hashlib.sha256()
            for block in iter(lambda: f.read(1048576), b""):
                h.update(block)
            require(h.hexdigest() == ARCHIVE, "Expected the unchanged DECEMBER 1.0.0 ZIP")
            with zipfile.ZipFile(f) as z:
                m = json.loads(z.read("manifest.json"))
                require((m["mathlib"], m["grader_sha256"]) == (PIN, ORIGIN), "pin mismatch")
                with io.TextIOWrapper(z.open("splits/" + split + ".csv"), encoding="utf-8") as fp:
                    sample = [r for r in csv.DictReader(fp) if not track or r["track"] == track]
                require(
                    limit is None or 0 < limit <= len(sample),
                    "limit exceeds selection or is not positive",
                )
                self.sample = {r["name"]: r for r in sample[:limit]}
                with z.open("data/screened.jsonl.gz") as raw, gzip.GzipFile(fileobj=raw) as fp:
                    for line in fp:
                        x = json.loads(line)
                        if x["name"] in self.sample:
                            self.add(x)
                            if len(self.tasks) == len(self.sample):
                                break
        require(self.sample.keys() == self.tasks.keys(), "missing screened goal")
        self.keys = [(n, l) for n in self.sample for l in LEVELS]
        self.full = len(self.sample) == 500

    def add(self, x):
        n = x["name"]
        sample = self.sample[n]
        for l in LEVELS:
            require(sha(x[l].encode()) == sample[l + "_sha256"] == x[l + "_sha256"], (n, l))
        header = x["L0"].split("\nnamespace ", 1)[1].removesuffix("\n" + x["statement"] + " :=")
        x["namespace"], _, x["context"] = header.partition("\n")
        self.tasks[n] = x

    @staticmethod
    def allowed(t, level):
        prefix = "The elaborated proof may directly reference only these constants: "
        _, start, rest = t[f"L{level}"].partition(prefix)
        names, end, _ = rest.partition(".\n\nimport Mathlib")
        require(start and end and names, "invalid symbol list")
        return names.split(", ")

    def prompt(self, n, l):
        x = self.tasks[n]
        return {"task": n, "level": l, "attempt": 1, "sha256": x[l + "_sha256"], "prompt": x[l]}

    def requests(self, alias):
        model = self.protocol["models"][alias]
        for r in observations():
            if r["alias"] != alias or r["task"] not in self.sample:
                continue
            prompt = self.prompt(r["task"], r["level"])
            body = {
                "messages": [{"role": "user", "content": prompt.pop("prompt")}],
                "max_tokens": 16384,
                "temperature": 0,
                "reasoning_effort": "high",
            }
            if alias != "deep":
                body["model"] = model["id"]
                if alias == "ink":
                    body["provider"] = {
                        "only": [model["provider"]],
                        "allow_fallbacks": False,
                        "require_parameters": True,
                    }
            yield dict(
                **prompt,
                model=model["id"],
                route=model["provider"],
                custom_id="c" + r["index"],
                body=body,
            )
