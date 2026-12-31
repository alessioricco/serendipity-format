"""The improve and restore commands, with a fake AI server on this machine."""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from serendipity_format import seal, validate, write_metadata, youtube_txt
from serendipity_marketing import (
    AIError,
    ImproveError,
    Settings,
    SettingsError,
    chat,
    improve,
    load_settings,
    restore,
)
from serendipity_marketing.cli import main

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "valid" / "full-video"
LINK = "https://alien.serendipity.here"
GOOD = f"Ambient space music under a red sun.\nCorundel's long nights.\n\nExplore: {LINK}"


class FakeChat:
    """Gives the answers in turn and remembers what it was asked."""

    def __init__(self, *answers: str):
        self.answers = list(answers)
        self.asked: list[list[dict]] = []

    def __call__(self, messages):
        self.asked.append([dict(m) for m in messages])
        return self.answers.pop(0)


class FolderCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.folder = self.tmp / "full-video"
        shutil.copytree(EXAMPLE, self.folder, ignore=shutil.ignore_patterns("expected-*"))
        self.notes = self.folder / "source" / "marketing"
        self.original = self.metadata()["description"]

    def metadata(self) -> dict:
        return json.loads((self.folder / "metadata.json").read_text("utf-8"))

    def set_description(self, text: str) -> None:
        write_metadata(self.folder, self.metadata() | {"description": text})

    def snapshot(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.folder)): p.read_bytes()
                for p in self.folder.rglob("*") if p.is_file()}

    def codes(self) -> list[str]:
        return [i.code for i in validate(self.folder)]


class TestImprove(FolderCase):
    def test_sealed_folder_is_reopened_and_can_be_sealed_again(self) -> None:
        self.assertEqual(self.codes(), [])
        before = self.metadata()
        result = improve(self.folder, FakeChat(GOOD))
        self.assertTrue(result.changed and result.reopened)
        # Only the description differs: audience and AI disclosure above all.
        self.assertEqual(self.metadata(), before | {"description": GOOD})
        self.assertEqual((self.folder / "youtube.txt").read_text("utf-8"), youtube_txt(self.metadata()))
        self.assertEqual((self.notes / "description.original.txt").read_text("utf-8"), self.original)
        self.assertEqual(self.codes(), ["not_ready"])
        seal(self.folder)
        self.assertEqual(self.codes(), [])

    def test_unsealed_folder(self) -> None:
        (self.folder / "ready.json").unlink()
        result = improve(self.folder, FakeChat(GOOD))
        self.assertTrue(result.changed)
        self.assertFalse(result.reopened)

    def test_chapters_are_not_sent(self) -> None:
        fake = FakeChat(GOOD)
        improve(self.folder, fake)
        sent = json.dumps(fake.asked)
        for chapter in self.metadata()["chapters"]:
            self.assertNotIn(chapter["title"], sent)
        self.assertEqual(json.loads(fake.asked[0][1]["content"])["description"], self.original)

    def test_the_limit_leaves_room_for_chapter_lines(self) -> None:
        room = 5000 - (len(youtube_txt(self.metadata()).split("DESCRIPTION\n")[1].split("\n\nTAGS\n")[0])
                       - len(self.original))
        fits = LINK + "\n" + "a" * (room - len(LINK) - 1)
        fake = FakeChat(fits + "a", fits)
        improve(self.folder, fake)
        self.assertIn(f"at most {room} characters", fake.asked[0][0]["content"])
        self.assertIn("over 5000", fake.asked[1][-1]["content"])
        self.assertEqual(self.metadata()["description"], fits)

    def test_unusable_answers_are_sent_back(self) -> None:
        cases = {
            "": "empty",
            "No link here.": "links are missing",
            GOOD + "\nhttps://example.com": "links are not in the material",
            GOOD + "\nA 432 Hz tone.": "numbers are not in the material",
            GOOD + "\n#ambient": "hashtags are not in the material",
            GOOD + " <b>": "< or >",
        }
        for bad, reason in cases.items():
            with self.subTest(reason):
                fake = FakeChat(bad, GOOD)
                self.assertEqual(improve(self.folder, fake, dry_run=True).after, GOOD)
                self.assertIn(reason, fake.asked[1][-1]["content"])

    def test_a_lost_number_is_sent_back(self) -> None:
        self.set_description("6 Hz theta, use headphones.")
        fake = FakeChat("Theta waves, use headphones.", "Use headphones: 6 Hz theta.")
        improve(self.folder, fake)
        self.assertIn("numbers are missing: 6", fake.asked[1][-1]["content"])

    def test_thinking_and_fences_are_removed(self) -> None:
        for answer in (f"<think>6 < 7\nhm</think>\n\n{GOOD}", f"```text\n{GOOD}\n```", f"\n{GOOD}  \n"):
            with self.subTest(answer[:8]):
                self.assertEqual(improve(self.folder, FakeChat(answer), dry_run=True).after, GOOD)

    def test_failures_leave_the_folder_untouched(self) -> None:
        def broken(messages):
            raise AIError("down")

        before = self.snapshot()
        with self.assertRaises(AIError):
            improve(self.folder, broken)
        with self.assertRaisesRegex(ImproveError, "after 3 attempts"):
            improve(self.folder, FakeChat("bad", "bad", "bad"))
        improve(self.folder, FakeChat(GOOD), dry_run=True)
        improve(self.folder, FakeChat(self.original))  # the same text
        self.assertEqual(self.snapshot(), before)

    def test_damaged_or_empty_folders_are_refused_without_asking(self) -> None:
        fake = FakeChat()
        (self.folder / "video.mp4").write_bytes(b"changed after sealing")
        with self.assertRaisesRegex(ImproveError, "checksum_mismatch"):
            improve(self.folder, fake)
        self.assertTrue((self.folder / "ready.json").exists())
        self.set_description(" ")
        with self.assertRaisesRegex(ImproveError, "empty"):
            improve(self.folder, fake)
        self.assertEqual(fake.asked, [])

    def test_a_change_made_meanwhile_is_not_overwritten(self) -> None:
        def slow(messages):
            self.set_description("Edited by hand.")
            return GOOD

        with self.assertRaisesRegex(ImproveError, "changed while"):
            improve(self.folder, slow)
        self.assertEqual(self.metadata()["description"], "Edited by hand.")

    def test_a_second_run_starts_from_the_original(self) -> None:
        improve(self.folder, FakeChat(GOOD))
        fake = FakeChat(GOOD + "\nAgain.")
        improve(self.folder, fake)
        self.assertEqual(json.loads(fake.asked[0][1]["content"])["description"], self.original)
        self.assertEqual([p.name for p in sorted(self.notes.iterdir())],
                         ["description.improved.txt", "description.original.txt"])

    def test_a_hand_edited_text_becomes_a_second_original(self) -> None:
        improve(self.folder, FakeChat(GOOD))
        self.set_description("Edited by hand.")
        improve(self.folder, FakeChat("Better."))
        self.assertEqual((self.notes / "description.original.txt").read_text("utf-8"), self.original)
        self.assertEqual((self.notes / "description.original-2.txt").read_text("utf-8"), "Edited by hand.")
        restore(self.folder)
        self.assertEqual(self.metadata()["description"], "Edited by hand.")


class TestRestore(FolderCase):
    def test_restore(self) -> None:
        with self.assertRaisesRegex(ImproveError, "no original"):
            restore(self.folder)
        before = self.metadata()
        improve(self.folder, FakeChat(GOOD))
        seal(self.folder)
        self.assertTrue(restore(self.folder).reopened)
        self.assertEqual(self.metadata(), before)
        self.assertFalse(restore(self.folder).changed)


class TestSettings(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.env = self.tmp / ".env"

    def test_file_and_environment(self) -> None:
        self.env.write_text(
            "# comment\nexport SERENDIPITY_AI_URL='http://localhost:1/v1/'\n"
            'SERENDIPITY_AI_MODEL="file-model"\nSERENDIPITY_AI_KEY=k=1\n', "utf-8")
        settings = load_settings(self.env, environ={"SERENDIPITY_AI_MODEL": "env-model"})
        self.assertEqual(settings, Settings("http://localhost:1/v1", "env-model", "k=1"))
        self.assertNotIn("k=1", repr(settings))

    def test_errors(self) -> None:
        with self.assertRaisesRegex(SettingsError, "no such"):
            load_settings(self.env, environ={})
        self.env.write_text("SERENDIPITY_AI_MODEL=m\n", "utf-8")
        with self.assertRaisesRegex(SettingsError, "SERENDIPITY_AI_URL"):
            load_settings(self.env, environ={})
        self.assertIsNone(load_settings(self.env, environ={"SERENDIPITY_AI_URL": "http://a",
                                                           "SERENDIPITY_AI_MODEL": ""}).api_key)
        self.env.write_text("SERENDIPITY_AI_URL=http://a\nSERENDIPITY_AI_MODEL=\n", "utf-8")
        self.assertIsNone(load_settings(self.env, environ={}).model)
        with self.assertRaisesRegex(SettingsError, "http"):
            load_settings(self.env, environ={"SERENDIPITY_AI_URL": "file:///etc/hosts"})


class FakeServer(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.seen.append((self.path, self.headers.get("Authorization"), json.loads(body)))
        status, answer = self.server.answer
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/elsewhere")
        self.end_headers()
        self.wfile.write(answer if isinstance(answer, bytes) else json.dumps(answer).encode())

    def log_message(self, *args) -> None:
        pass


def answer(text, reason="stop") -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": reason}]}


class TestServer(FolderCase):
    def setUp(self) -> None:
        super().setUp()
        self.server = HTTPServer(("127.0.0.1", 0), FakeServer)
        self.server.seen = []
        self.server.answer = (200, answer(GOOD))
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def run_cli(self, *args: str, **env: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        # An empty env file keeps a developer's own .env out of the test.
        empty = self.tmp / "empty.env"
        empty.touch()
        if args[0] == "improve":
            args = (*args, "--env-file", str(empty))
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(out), redirect_stderr(err):
            return main(list(args)), out.getvalue(), err.getvalue()

    def test_request(self) -> None:
        messages = [{"role": "user", "content": "hello"}]
        self.assertEqual(chat(Settings(self.url, "m", "secret"), messages), GOOD)
        chat(Settings(self.url, "m"), messages)
        (path, key, body), (_, no_key, _) = self.server.seen
        self.assertEqual((path, key, no_key), ("/v1/chat/completions", "Bearer secret", None))
        self.assertEqual((body["model"], body["messages"]), ("m", messages))
        chat(Settings(self.url), messages)
        self.assertNotIn("model", self.server.seen[-1][2])

    def test_bad_answers(self) -> None:
        cases = [
            ((401, {"error": "bad key"}), "HTTP 401.*bad key"),
            ((302, b""), "HTTP 302"),
            ((200, b"<html>"), "chat format"),
            ((200, {"choices": []}), "chat format"),
            ((200, answer(None)), "no text"),
            ((200, answer("Half a sen", "length")), "cut the answer short"),
        ]
        for reply, pattern in cases:
            with self.subTest(pattern):
                self.server.answer = reply
                with self.assertRaisesRegex(AIError, pattern):
                    chat(Settings(self.url, "m", "secret"), [])
        self.assertEqual(len(self.server.seen), len(cases))  # the redirect was not followed

    def test_command_line(self) -> None:
        env = {"SERENDIPITY_AI_URL": self.url, "SERENDIPITY_AI_MODEL": "m"}
        status, out, _ = self.run_cli("improve", str(self.folder), "--dry-run", **env)
        self.assertEqual((status, self.codes()), (0, []))
        self.assertIn(GOOD, out)
        status, out, err = self.run_cli("improve", str(self.tmp / "none"), str(self.folder), **env)
        self.assertEqual(status, 1)  # one folder failed, the other was still handled
        self.assertIn("not a folder", err)
        self.assertIn("seal", out)
        self.assertEqual(self.metadata()["description"], GOOD)
        self.assertEqual(self.run_cli("restore", str(self.folder))[0], 0)
        self.assertEqual(self.metadata()["description"], self.original)
        self.assertEqual(self.run_cli("improve", str(self.folder))[0], 2)  # no settings


if __name__ == "__main__":
    unittest.main()
