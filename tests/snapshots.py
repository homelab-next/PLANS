"""Catalogue snapshots (library-catalogue/1) for the tests: valid, with the hash that recomputes."""

from planslib.canon import sha256


def doc(library="goals", version="1.0.0", items=(("OBJ-0001", "11" * 32),), **over):
    found = {"schema": "library-catalogue/1", "library": library, "version": version,
             "items": [{"id": i, "kind": "record", "title": i, "sections": [], "status": "drafted", "sha256": s}
                       for i, s in items], "vocab": {}}
    found.update(over)
    found["content_sha256"] = sha256({k: v for k, v in found.items() if k != "content_sha256"})
    return found
