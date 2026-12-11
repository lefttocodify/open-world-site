"""Tests for the upload to Cloudflare Pages, against a made-up Cloudflare that takes no network."""

from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

import support
from sitelib import blake3, upload

VECTORS = Path(__file__).resolve().parent / "blake3_vectors.json"
ACCOUNT = "account-1"
TOKEN = "api-token"  # noqa: S105  (a made-up token for the made-up Cloudflare)
PROJECT = "a-project"
BASE = f"{upload.API}/accounts/{ACCOUNT}/pages/projects/{PROJECT}"


class Hash(unittest.TestCase):
    def test_the_published_vectors(self) -> None:
        cases = support.read(VECTORS)["cases"]
        self.assertGreater(len(cases), 30)
        self.assertGreater(max(case["input_len"] for case in cases), 100_000)
        for case in cases:
            data = bytes(index % 251 for index in range(case["input_len"]))
            self.assertEqual(blake3.hexdigest(data), case["hash"], case["input_len"])

    def test_a_file_s_key_is_the_hash_of_its_base64_and_its_extension(self) -> None:
        content = b"<!doctype html>"
        wanted = blake3.hexdigest(base64.b64encode(content) + b"html")[:32]
        self.assertEqual(upload.key_of(content, "index.html"), wanted)
        self.assertNotEqual(upload.key_of(content, "index.txt"), wanted)
        self.assertEqual(upload.key_of(b"x", "LICENSE"), blake3.hexdigest(b"eA==")[:32])


def folder(files: dict[str, bytes]) -> Path:
    site = Path(tempfile.mkdtemp(dir=support.scratch()))
    for name, content in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return site


SITE: dict[str, bytes] = {
    "index.html": b"<!doctype html><title>home</title>",
    "a/index.html": b"<!doctype html><title>a</title>",
    "assets/site.css": b"body{}",
    "data/board.json": b'{"schema":"board/1"}',
    "copy-of-css.css": b"body{}",
}


class Listing(unittest.TestCase):
    def test_every_file_has_a_path_from_the_root_and_a_key(self) -> None:
        found = upload.assets(folder(SITE))
        self.assertEqual(
            [asset.path for asset in found],
            [
                "/a/index.html",
                "/assets/site.css",
                "/copy-of-css.css",
                "/data/board.json",
                "/index.html",
            ],
        )
        self.assertEqual(found[1].key, found[2].key)
        self.assertEqual(found[1].type, "text/css")
        self.assertEqual(found[3].type, "application/json")

    def test_a_setting_and_a_computer_s_own_file_are_not_files_of_the_site(self) -> None:
        site = folder(SITE | {"_headers": b"x", ".DS_Store": b"x", "a/.DS_Store": b"x"})
        self.assertEqual(len(upload.assets(site)), len(SITE))

    def test_a_name_cloudflare_s_tool_leaves_out_is_refused_and_never_skipped(self) -> None:
        for name in (
            "functions/a.js",
            "_worker.js",
            "_redirects",
            "_routes.json",
            ".wrangler/state.json",
            "node_modules/a/index.js",
            "a/node_modules/b.js",
            "a/b/.git/config",
        ):
            with self.subTest(name=name), self.assertRaisesRegex(upload.UploadError, "left out"):
                upload.assets(folder(SITE | {name: b"x"}))

    def test_a_name_kept_for_the_root_is_a_file_like_any_other_below_it(self) -> None:
        deeper = {"a/functions/index.html": b"x", "a/_redirects": b"x", "a/_headers": b"x"}
        found = {asset.path for asset in upload.assets(folder(SITE | deeper))}
        self.assertLessEqual({"/" + name for name in deeper}, found)

    def test_a_folder_that_is_no_site_is_refused(self) -> None:
        with self.assertRaises(upload.UploadError):
            upload.assets(folder({"a.txt": b"x"}))

    def test_a_site_over_the_limits_is_refused_whole(self) -> None:
        site = folder(SITE)
        with self.assertRaisesRegex(upload.UploadError, "5 files"):
            upload.assets(site, most_files=4)
        with self.assertRaisesRegex(upload.UploadError, "bytes"):
            upload.assets(site, most_bytes=10)

    def test_a_link_is_refused(self) -> None:
        site = folder(SITE)
        (site / "link.html").symlink_to(site / "index.html")
        with self.assertRaises(upload.UploadError):
            upload.assets(site)

    def test_requests_are_split_by_count_and_by_size(self) -> None:
        found = upload.assets(folder(SITE))
        self.assertEqual([len(batch) for batch in upload.batches(found, files=2)], [2, 2, 1])
        self.assertEqual(sum(len(batch) for batch in upload.batches(found, size=40)), len(found))
        self.assertTrue(all(len(batch) == 1 for batch in upload.batches(found, size=1)))


HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'
/assets/*
  Cache-Control: public, max-age=31536000, immutable
"""
POLICY = "default-src 'none'; script-src 'self'"


class Cloudflare:
    """A made-up Cloudflare Pages: it keeps what it is sent, and serves a deployment by its keys.

    It serves a deployment with the headers of the `_headers` that came with it,
    read with a few lines of its own and not with the code under test.
    """

    def __init__(self, held: set[str] | None = None, *, forget: bool = False) -> None:
        self.files: dict[str, bytes] = {}
        self.held = set(held or ())
        self.recorded: set[str] = set()
        self.deployments: list[dict[str, Any]] = []
        self.asked: list[str] = []
        self.tokens = 0
        self.forget = forget
        """Whether an upload token stops working after one use."""
        self.spent: set[str] = set()
        self.deaf = False
        """Whether it drops the `_headers` that comes with a deployment."""
        self.blind = False
        """Whether it overlooks a site's `404.html`, and answers as if the site had none."""

    def send(self, request: upload.Request) -> upload.Reply:  # noqa: PLR0911  (one answer for each call)
        self.asked.append(f"{request.method} {request.url}")
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if request.url.startswith("https://deployment-"):
            return self.serve(request.url)
        if request.url == BASE:
            return self.answer({"production_branch": "main"}) if token == TOKEN else self.refuse()
        if request.url == BASE + "/upload-token":
            if token != TOKEN:
                return self.refuse()
            self.tokens += 1
            return self.answer({"jwt": f"jwt-{self.tokens}"})
        if request.url == BASE + "/deployments":
            return self.deploy(request) if token == TOKEN else self.refuse()
        if request.url.startswith(upload.API + "/pages/assets/"):
            if not token.startswith("jwt-") or token in self.spent:
                return self.refuse()
            if self.forget:
                self.spent.add(token)
            return self.assets(request.url.rsplit("/", 1)[1], json.loads(request.body or b""))
        return upload.Reply(404, b"{}")

    def answer(self, result: object) -> upload.Reply:
        body = json.dumps({"success": True, "result": result, "errors": []}).encode()
        return upload.Reply(200, body)

    def refuse(self) -> upload.Reply:
        body = {"success": False, "result": None, "errors": [{"message": "not allowed"}]}
        return upload.Reply(403, json.dumps(body).encode())

    def assets(self, call: str, payload: Any) -> upload.Reply:  # noqa: ANN401
        if call == "check-missing":
            known = self.held | set(self.files)
            return self.answer([key for key in payload["hashes"] if key not in known])
        if call == "upload":
            for item in payload:
                assert item["base64"] is True
                assert item["metadata"]["contentType"]
                self.files[item["key"]] = base64.b64decode(item["value"])
            return self.answer(None)
        self.recorded = set(payload["hashes"])
        return self.answer(None)

    def deploy(self, request: upload.Request) -> upload.Reply:
        kind = request.headers["Content-Type"]
        boundary = kind.split("boundary=")[1]
        fields: dict[str, Any] = {"files": {}}
        for part in (request.body or b"").decode().split(f"--{boundary}")[1:-1]:
            head, _, value = part.strip("\r\n").partition("\r\n\r\n")
            name = head.split('name="')[1].split('"')[0]
            fields[name] = value
            if "filename=" in head:
                fields["files"][name] = head.split('filename="')[1].split('"')[0]
        fields["manifest"] = json.loads(fields["manifest"])
        if self.deaf:
            fields.pop("_headers", None)
        self.deployments.append(fields)
        return self.answer(
            {"id": "d", "url": f"https://deployment-{len(self.deployments)}.example"}
        )

    def headers(self, written: str, path: str) -> dict[str, str]:
        """Return the headers that a `_headers` file gives a path: `/*`, or a folder's `*`."""
        found: dict[str, str] = {}
        applies = False
        for line in written.splitlines():
            if not line.startswith(" "):
                applies = line == "/*" or (line.endswith("/*") and path.startswith(line[:-1]))
            elif applies:
                name, _, value = line.strip().partition(": ")
                found[name.lower()] = value
        return found

    def serve(self, url: str) -> upload.Reply:
        number = int(url.partition("deployment-")[2].partition(".")[0])
        path = "/" + url.split("/", 3)[3]
        deployment = self.deployments[number - 1]
        manifest = deployment["manifest"]
        sent = self.headers(deployment.get("_headers", ""), path)
        key = manifest.get(path + "index.html" if path.endswith("/") else path)
        if key is None:
            # No file is at the address. Pages answers with the site's own page and
            # 404, and with the first page and 200 for a site that has no such page.
            page = None if self.blind else manifest.get(upload.NOT_FOUND_PAGE)
            if page is not None:
                return upload.Reply(404, self.files[page], sent)
            return upload.Reply(200, self.files[manifest["/index.html"]], sent)
        if key not in self.files:
            return upload.Reply(404, b"not found")
        return upload.Reply(200, self.files[key], sent)


class Publishing(unittest.TestCase):
    site: ClassVar[list[upload.Asset]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.site = upload.assets(folder(SITE))

    def publish(self, cloudflare: Cloudflare, settings: str | None = None) -> str:
        pages = upload.Pages(ACCOUNT, TOKEN, PROJECT, cloudflare.send)
        self.said: list[str] = []

        def reader(url: str, site: Any, policy: str | None) -> None:  # noqa: ANN401
            upload.read_back(url, site, policy, cloudflare.send, lambda _seconds: None)

        return upload.publish(self.site, pages, "abc123", self.said.append, reader, settings)

    def test_the_site_goes_to_the_check_branch_and_then_to_production(self) -> None:
        cloudflare = Cloudflare()
        live = self.publish(cloudflare)
        self.assertEqual(live, "https://deployment-2.example")
        self.assertEqual([each["branch"] for each in cloudflare.deployments], ["check", "main"])
        manifest = cloudflare.deployments[1]["manifest"]
        self.assertEqual(set(manifest), {asset.path for asset in self.site})
        self.assertEqual(cloudflare.deployments[1]["commit_hash"], "abc123")
        self.assertEqual(cloudflare.recorded, set(manifest.values()))
        self.assertEqual(set(cloudflare.files), set(manifest.values()))
        for asset in self.site:
            self.assertEqual(cloudflare.files[asset.key], asset.file.read_bytes())

    def test_only_what_pages_does_not_hold_is_sent(self) -> None:
        css = next(asset.key for asset in self.site if asset.path == "/assets/site.css")
        cloudflare = Cloudflare(held={css})
        with self.assertRaisesRegex(upload.UploadError, "does not serve"):
            self.publish(cloudflare)
        self.assertNotIn(css, cloudflare.files)
        self.assertEqual(len(cloudflare.files), 3)

    def test_a_deployment_that_serves_something_else_never_reaches_production(self) -> None:
        cloudflare = Cloudflare()
        original = cloudflare.serve
        cloudflare.serve = lambda url: (  # type: ignore[method-assign]
            upload.Reply(200, b"other") if url.endswith(".css") else original(url)
        )
        with self.assertRaisesRegex(upload.UploadError, "does not serve"):
            self.publish(cloudflare)
        self.assertEqual([each["branch"] for each in cloudflare.deployments], ["check"])

    def test_an_address_with_no_file_must_be_answered_with_the_site_s_own_page(self) -> None:
        site = upload.assets(folder({**SITE, "404.html": b"<!doctype html><title>no</title>"}))
        pages = upload.Pages(ACCOUNT, TOKEN, PROJECT, (cloudflare := Cloudflare()).send)

        def reader(url: str, sent: Any, policy: str | None) -> None:  # noqa: ANN401
            upload.read_back(url, sent, policy, cloudflare.send, lambda _seconds: None)

        upload.publish(site, pages, "abc123", lambda _line: None, reader)
        asked = [
            line.partition(".example")[2] for line in cloudflare.asked if "deployment-" in line
        ]
        self.assertEqual(asked.count(upload.NO_FILE), 2)
        self.assertNotIn(upload.NOT_FOUND_PAGE, asked)
        self.assertIn(upload.NOT_FOUND_PAGE, cloudflare.deployments[1]["manifest"])

        pages = upload.Pages(ACCOUNT, TOKEN, PROJECT, (cloudflare := Cloudflare()).send)
        cloudflare.blind = True
        with self.assertRaisesRegex(upload.UploadError, "is not answered with /404.html"):
            upload.publish(site, pages, "abc123", lambda _line: None, reader)
        self.assertEqual([each["branch"] for each in cloudflare.deployments], ["check"])

    def test_a_site_without_such_a_page_is_not_asked_for_one(self) -> None:
        cloudflare = Cloudflare()
        self.publish(cloudflare)
        self.assertFalse(any(upload.NO_FILE in line for line in cloudflare.asked))
        self.assertNotIn(upload.NOT_FOUND_PAGE, {asset.path for asset in self.site})

    def test_the_headers_file_goes_with_each_deployment_as_a_file_of_the_form(self) -> None:
        cloudflare = Cloudflare()
        self.publish(cloudflare, HEADERS)
        self.assertEqual(len(cloudflare.deployments), 2)
        for deployment in cloudflare.deployments:
            self.assertEqual(deployment["_headers"], HEADERS.rstrip("\n"))
            self.assertEqual(deployment["files"], {"_headers": "_headers"})
            self.assertNotIn("/_headers", deployment["manifest"])
        self.assertTrue(any("carries the policy" in line for line in self.said))

    def test_a_site_without_the_file_sends_none_and_checks_no_policy(self) -> None:
        cloudflare = Cloudflare()
        self.publish(cloudflare)
        self.assertNotIn("_headers", cloudflare.deployments[0])
        self.assertFalse(any("policy" in line for line in self.said))

    def test_a_first_page_without_the_policy_never_reaches_production(self) -> None:
        cloudflare = Cloudflare()
        cloudflare.deaf = True
        with self.assertRaisesRegex(upload.UploadError, "without the content security policy"):
            self.publish(cloudflare, HEADERS)
        self.assertEqual([each["branch"] for each in cloudflare.deployments], ["check"])

    def test_the_policy_is_read_from_the_file_for_the_first_page(self) -> None:
        self.assertEqual(upload.policy_of(HEADERS), POLICY)
        self.assertIsNone(upload.policy_of(None))
        self.assertIsNone(upload.policy_of("/assets/*\n  Cache-Control: no-store\n"))

    def test_an_upload_token_that_ran_out_is_asked_for_again(self) -> None:
        cloudflare = Cloudflare(forget=True)
        self.publish(cloudflare)
        self.assertGreater(cloudflare.tokens, 1)
        self.assertEqual(len(cloudflare.deployments), 2)

    def test_a_refusal_is_said_in_cloudflare_s_words_and_without_the_token(self) -> None:
        cloudflare = Cloudflare()
        pages = upload.Pages(ACCOUNT, "wrong", PROJECT, cloudflare.send)
        with self.assertRaises(upload.UploadError) as raised:
            upload.publish(self.site, pages, None, lambda _line: None)
        self.assertIn("not allowed", str(raised.exception))
        self.assertNotIn("wrong", str(raised.exception))
        self.assertEqual(cloudflare.deployments, [])

    def test_the_real_site_fits_the_limits_and_a_plan_sends_nothing(self) -> None:
        site = upload.assets(support.real_site())
        settings = upload.settings(support.real_site())
        self.assertIn(f"{len(site)} files", upload.plan(site, settings))
        self.assertIn(
            "_headers goes with the deployment, with 3 rules", upload.plan(site, settings)
        )
        self.assertIn("holds no _headers", upload.plan(site))
        self.assertLess(len(site), upload.MOST_FILES)
        self.assertNotIn("/_headers", {asset.path for asset in site})

    def test_a_headers_file_that_pages_would_not_take_is_refused(self) -> None:
        self.assertIsNone(upload.settings(folder(SITE)))
        for written in (b"  X: y\n", b"/*\n  no colon\n", b"/*\n  X: " + b"y" * 2000 + b"\n"):
            with self.subTest(written=written[:20]), self.assertRaises(upload.UploadError):
                upload.settings(folder(SITE | {"_headers": written}))
        many = "".join(f"/{number}\n  X: y\n" for number in range(101)).encode()
        with self.assertRaisesRegex(upload.UploadError, "101 rules"):
            upload.settings(folder(SITE | {"_headers": many}))


if __name__ == "__main__":
    unittest.main()
