"""Checks the Drive adapter's folder and file handling against a fake Drive service."""

import itertools
import json

from contact_manager.sync import drive
from contact_manager.sync.service import build_document


class _Call:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class FakeFiles:
    def __init__(self, items, ids):
        self.items = items
        self.ids = ids

    def list(self, q, fields):
        if f"'{drive.FILE_NAME}'" in q:
            folder_id = q.split("'")[3]
            matches = [
                i
                for i in self.items
                if i["name"] == drive.FILE_NAME and folder_id in i["parents"]
            ]
        else:
            matches = [
                i
                for i in self.items
                if i["name"] == drive.FOLDER_NAME and i["mimeType"] == drive.FOLDER_MIME
            ]
        return _Call({"files": [{"id": i["id"]} for i in matches]})

    def create(self, body, fields, media_body=None):
        item = {
            "id": f"id{next(self.ids)}",
            "name": body["name"],
            "mimeType": body.get("mimeType"),
            "parents": body.get("parents", []),
            "content": media_body.getbytes(0, media_body.size()) if media_body else b"",
        }
        self.items.append(item)
        return _Call({"id": item["id"]})

    def update(self, fileId, media_body, fields):
        for item in self.items:
            if item["id"] == fileId:
                item["content"] = media_body.getbytes(0, media_body.size())
        return _Call({"id": fileId})

    def get_media(self, fileId):
        content = next(i["content"] for i in self.items if i["id"] == fileId)
        return _Call(content)


class FakeService:
    def __init__(self):
        self.items = []
        self.ids = itertools.count(1)
        self._files = FakeFiles(self.items, self.ids)

    def files(self):
        return self._files


def test_creates_folder_and_file_then_updates_in_place():
    service = FakeService()
    store = drive.GoogleDriveStore(service)
    assert store.read() is None

    document = build_document({}, {"x": "2026-01-01T00:00:00+00:00"})
    store.write(document)
    folders = [i for i in service.items if i["mimeType"] == drive.FOLDER_MIME]
    files = [i for i in service.items if i["name"] == drive.FILE_NAME]
    assert len(folders) == 1 and len(files) == 1
    assert files[0]["parents"] == [folders[0]["id"]]
    assert store.read() == json.loads(json.dumps(document))

    store.write(build_document({}, {}))
    assert len([i for i in service.items if i["name"] == drive.FILE_NAME]) == 1
    assert store.read()["tombstones"] == {}


def test_reuses_existing_folder():
    service = FakeService()
    drive.GoogleDriveStore(service).write(build_document({}, {}))
    second = drive.GoogleDriveStore(service)
    second.write(build_document({}, {}))
    folders = [i for i in service.items if i["mimeType"] == drive.FOLDER_MIME]
    assert len(folders) == 1
