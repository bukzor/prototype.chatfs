"""Tests for chatfs.shell.place -- place_meta's path derivation and view
dir-symlink maintenance, and the .chat/.data resolution helpers."""

import os
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest
import typed_json
from chatfs.layout import chat_dir_for, data_dir_for
from chatfs.shell import place as chatfs_place
from chatfs.shell.place import (
    find_view_path,
    link_data_dir,
    place_meta,
    resolve_chat_dir,
)

# Epoch matches the AI Studio demo capture fixture used elsewhere in this
# incubator; under America/Chicago (CDT, UTC-5) it's 2026-06-20T12:42:40.
DEMO_EPOCH = 1781977360


def use_chicago_tz(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TZ", "America/Chicago")
    time.tzset()


def forbid_searching(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the test if anything searches the view trees by identity.

    A chat carrying a back-pointer needs one readlink; a chat this cache
    has never placed needs nothing at all. The search is for the one case
    neither covers, and its cost is why this distinction exists.
    """

    def no_search(uuid: str, root: Path) -> Iterator[Path]:
        raise AssertionError(f"searched the view trees under {root} for {uuid}")

    monkeypatch.setattr(chatfs_place, "_view_symlinks", no_search)


def view_pointer(uuid: str, root: Path) -> Path:
    return data_dir_for(uuid, root) / "view"


class DescribePlaceMeta:
    def it_writes_meta_json_and_a_view_symlink(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        chat_dir = place_meta("abc123", "Hello", dt, {"foo": "bar"}, tmp_path).chat_dir

        assert chat_dir == chat_dir_for("abc123", tmp_path)
        assert not chat_dir.exists()  # place_meta doesn't touch .chat/ -- render's job
        meta = typed_json.loads(
            (data_dir_for("abc123", tmp_path) / "meta.json").read_text()
        )
        assert meta == {"foo": "bar"}

        link = tmp_path / "Created=2026/06/20/12:42:40-05:00" / "Hello"
        assert link.is_symlink()
        assert link.resolve() == chat_dir.resolve()  # dangling: resolves, doesn't exist

    def it_moves_the_symlink_when_a_later_call_uses_a_different_label(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # mirrors the real sequence: an index-only sighting places a
        # LastModified= symlink first; a later, richer sighting (real
        # create_time) replaces it under Created= — see no-partial-synthesis.md
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        _ = place_meta(
            "abc123", "Hello", dt, {"stub": True}, tmp_path, label="LastModified"
        )
        stale_link = tmp_path / "LastModified=2026/06/20/12:42:40-05:00" / "Hello"
        assert stale_link.is_symlink()

        chat_dir = place_meta("abc123", "Hello", dt, {"real": True}, tmp_path).chat_dir

        assert not stale_link.is_symlink()
        fresh_link = tmp_path / "Created=2026/06/20/12:42:40-05:00" / "Hello"
        assert fresh_link.is_symlink()
        assert fresh_link.resolve() == chat_dir.resolve()
        meta = typed_json.loads(
            (data_dir_for("abc123", tmp_path) / "meta.json").read_text()
        )
        assert meta == {"real": True}

    def it_does_not_purge_a_rendered_chats_data_inspection_symlink(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # regression: _purge_view_symlinks used to sweep by "target string
        # contains uuid", which also matched .chat/$UUID/.data's inspection
        # link (target ../../.data/$UUID) -- a re-place_meta after a render
        # must not delete it.
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        chat_dir = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path).chat_dir
        chat_dir.mkdir(parents=True)
        link_data_dir(chat_dir, "abc123")

        _ = place_meta("abc123", "Hello", dt, {"v": 2}, tmp_path)

        data_link = chat_dir / ".data"
        assert data_link.is_symlink()
        assert data_link.resolve() == data_dir_for("abc123", tmp_path).resolve()

    def it_does_not_purge_view_symlinks_preserved_in_trash(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # trashed content is a preserved artifact, not a view: re-capturing
        # a previously-trashed chat must not reach into trash/ and strip
        # the symlinks url-trash moved there.
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        trashed_link = tmp_path / "trash" / "2026-06-20T00:00:00,000000000" / "Hello"
        trashed_link.parent.mkdir(parents=True)
        trashed_link.symlink_to("../../.chat/abc123")

        _ = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)

        assert trashed_link.is_symlink()

    def it_leaves_a_link_to_the_chat_that_sits_outside_every_view_tree(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # the purge owns the labeled view trees and nothing else: a link
        # someone else put beside them names this chat but was not placed
        # as a view, so replacing the view must not delete it.
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        bookmark = tmp_path / "reading-list"
        bookmark.symlink_to(".chat/abc123")

        _ = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)

        assert bookmark.is_symlink()

    def it_records_the_view_it_placed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)

        placement = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)

        pointer = view_pointer("abc123", tmp_path)
        assert pointer.is_symlink()
        # relative, so the pointer survives the whole cache being moved
        assert os.readlink(pointer) == os.path.relpath(
            placement.view, start=pointer.parent
        )
        assert pointer.resolve() == placement.chat_dir.resolve()

    def it_purges_the_previous_view_without_searching_for_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        stale = place_meta(
            "abc123", "Hello", dt, {"stub": True}, tmp_path, label="LastModified"
        ).view
        forbid_searching(monkeypatch)

        fresh = place_meta("abc123", "Hello", dt, {"real": True}, tmp_path).view

        assert not stale.is_symlink()
        assert fresh.is_symlink()
        assert view_pointer("abc123", tmp_path).resolve() == fresh.resolve()

    def it_does_not_search_for_a_chat_it_has_never_placed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        forbid_searching(monkeypatch)

        placement = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)

        assert placement.view.is_symlink()

    def it_searches_once_for_a_chat_placed_before_back_pointers(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        stale = place_meta(
            "abc123", "Hello", dt, {"stub": True}, tmp_path, label="LastModified"
        ).view
        view_pointer("abc123", tmp_path).unlink()  # a cache written before this existed

        fresh = place_meta("abc123", "Hello", dt, {"real": True}, tmp_path).view

        assert not stale.is_symlink()
        assert fresh.is_symlink()
        # recorded on the way out: the next placement won't search again
        assert view_pointer("abc123", tmp_path).is_symlink()

    def it_places_the_fresh_symlink_before_purging_the_stale_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # place-then-purge (deterministic-regeneration.md): if a crash
        # lands between placing the fresh view symlink and purging stale
        # ones for the same uuid, the chat is briefly visible under two
        # paths -- never invisible from every view, which purge-then-place
        # risked.
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        _ = place_meta(
            "abc123", "Hello", dt, {"stub": True}, tmp_path, label="LastModified"
        )
        stale_link = tmp_path / "LastModified=2026/06/20/12:42:40-05:00" / "Hello"
        assert stale_link.is_symlink()
        fresh_link = tmp_path / "Created=2026/06/20/12:42:40-05:00" / "Hello"

        def failing_purge(
            uuid: str, root: Path, *, keep: Path, placed_before: bool
        ) -> None:
            # by the time purge would run, the fresh link must already exist
            assert uuid == "abc123"
            assert root == tmp_path
            assert keep == fresh_link
            assert placed_before  # meta.json from the first call is already there
            assert fresh_link.is_symlink()
            raise RuntimeError("simulated crash before purge")

        monkeypatch.setattr(chatfs_place, "_purge_prior_view", failing_purge)

        with pytest.raises(RuntimeError):
            _ = place_meta("abc123", "Hello", dt, {"real": True}, tmp_path)

        # both survive the interrupted purge -- never neither
        assert stale_link.is_symlink()
        assert fresh_link.is_symlink()


class DescribeFindViewPath:
    def it_follows_the_recorded_view(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        placement = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)
        forbid_searching(monkeypatch)

        assert find_view_path("abc123", tmp_path) == placement.view

    def it_searches_for_a_chat_placed_before_back_pointers(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        placement = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)
        view_pointer("abc123", tmp_path).unlink()

        assert find_view_path("abc123", tmp_path) == placement.view

    def it_reports_nothing_when_the_recorded_view_is_gone(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # a human moved or deleted the symlink: the pointer is stale and
        # there is nothing else to find, since a chat has one view at a time
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        placement = place_meta("abc123", "Hello", dt, {"v": 1}, tmp_path)
        placement.view.unlink()

        assert find_view_path("abc123", tmp_path) is None

    def it_reports_nothing_for_a_chat_that_was_never_placed(self, tmp_path: Path):
        assert find_view_path("abc123", tmp_path) is None


class DescribeLinkDataDir:
    def it_links_to_the_data_dir_from_the_final_chat_dir(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)
        chat_dir.mkdir(parents=True)
        data_dir_for("abc123", tmp_path).mkdir(parents=True)

        link_data_dir(chat_dir, "abc123")

        data_link = chat_dir / ".data"
        assert data_link.is_symlink()
        assert data_link.readlink().is_absolute()
        assert data_link.resolve() == data_dir_for("abc123", tmp_path).resolve()

    def it_uses_the_same_absolute_target_from_a_staged_scratch_sibling(
        self, tmp_path: Path
    ):
        # same-depth sibling of the real chat_dir (root/.chat/.{uuid}.tmp/),
        # per chatfs.shell.atomic's sibling-naming convention
        scratch = tmp_path / ".chat" / ".abc123.tmp"
        scratch.mkdir(parents=True)
        data_dir_for("abc123", tmp_path).mkdir(parents=True)

        link_data_dir(scratch, "abc123")

        data_link = scratch / ".data"
        assert data_link.is_symlink()
        assert data_link.readlink().is_absolute()
        assert data_link.resolve() == data_dir_for("abc123", tmp_path).resolve()

    def it_replaces_a_prior_link(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)
        chat_dir.mkdir(parents=True)
        (chat_dir / ".data").symlink_to("stale-target")

        link_data_dir(chat_dir, "abc123")

        assert (chat_dir / ".data").resolve() == data_dir_for(
            "abc123", tmp_path
        ).resolve()


class DescribeResolveChatDir:
    def it_resolves_the_chat_dir_itself_even_when_nonexistent(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)
        assert not chat_dir.exists()
        assert resolve_chat_dir(chat_dir) == chat_dir

    def it_resolves_a_file_inside_an_existing_chat_dir(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)
        chat_dir.mkdir(parents=True)
        _ = (chat_dir / "chat.md").write_text("hi")

        assert resolve_chat_dir(chat_dir / "chat.md") == chat_dir

    def it_resolves_through_an_existing_view_symlink(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)
        chat_dir.mkdir(parents=True)
        view_dir = tmp_path / "Created=2026" / "06" / "20"
        view_dir.mkdir(parents=True)
        view_link = view_dir / "Hello"
        view_link.symlink_to(os.path.relpath(chat_dir, start=view_dir))

        assert resolve_chat_dir(view_link).resolve() == chat_dir.resolve()

    def it_resolves_through_a_dangling_view_symlink(self, tmp_path: Path):
        chat_dir = chat_dir_for("abc123", tmp_path)  # never created
        view_dir = tmp_path / "Created=2026" / "06" / "20"
        view_dir.mkdir(parents=True)
        view_link = view_dir / "Hello"
        view_link.symlink_to(os.path.relpath(chat_dir, start=view_dir))

        assert resolve_chat_dir(view_link) == chat_dir.resolve()

    def it_resolves_a_path_inside_data_dir_directly(self, tmp_path: Path):
        data_dir = data_dir_for("abc123", tmp_path)
        data_dir.mkdir(parents=True)
        _ = (data_dir / "meta.json").write_text("{}")

        assert resolve_chat_dir(data_dir / "meta.json") == chat_dir_for(
            "abc123", tmp_path
        )

    def it_resolves_through_the_chat_dirs_own_data_inspection_symlink(
        self, tmp_path: Path
    ):
        chat_dir = chat_dir_for("abc123", tmp_path)
        chat_dir.mkdir(parents=True)
        data_dir_for("abc123", tmp_path).mkdir(parents=True)
        link_data_dir(chat_dir, "abc123")

        resolved = resolve_chat_dir(chat_dir / ".data" / "meta.json")
        assert resolved == chat_dir

    def it_raises_on_input_with_no_chat_or_data_ancestor(self, tmp_path: Path):
        stray = tmp_path / "unrelated" / "file.txt"
        stray.parent.mkdir(parents=True)
        _ = stray.write_text("x")
        with pytest.raises(AssertionError, match="reached fs root"):
            _ = resolve_chat_dir(stray)


class DescribePlacement:
    """place_meta's return value: the record index splat emits on stdout,
    so a consumer can act on what was just placed without re-deriving
    any of the layout logic that placed it."""

    def it_reports_the_chat_dir_and_the_live_view_symlink(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)

        placed = place_meta("abc123", "Hello", dt, {"foo": "bar"}, tmp_path)

        assert placed.chat_dir == chat_dir_for("abc123", tmp_path)
        assert placed.view == tmp_path / "Created=2026/06/20/12:42:40-05:00" / "Hello"
        assert placed.view.is_symlink()

    def it_records_identity_and_both_paths_as_json(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)

        placed = place_meta("abc123", "Hello", dt, {"foo": "bar"}, tmp_path)

        assert placed.record() == {
            "id": "abc123",
            "title": "Hello",
            "chat_dir": str(chat_dir_for("abc123", tmp_path)),
            "view": str(tmp_path / "Created=2026/06/20/12:42:40-05:00" / "Hello"),
            "updated": None,
        }

    def it_records_the_providers_updated_timestamp_as_iso_8601(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)
        updated = datetime(2026, 7, 17, 2, 22, 13, 883559, tzinfo=timezone.utc)

        placed = place_meta(
            "abc123", "Hello", dt, {"foo": "bar"}, tmp_path, updated=updated
        )

        assert placed.updated == updated
        assert placed.record()["updated"] == "2026-07-17T02:22:13.883559+00:00"

    def it_records_updated_as_null_when_the_index_supplied_none(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # the key is always present: a consumer filtering on staleness
        # reads one fixed shape, and null says "can't judge this one"
        use_chicago_tz(monkeypatch)
        dt = datetime.fromtimestamp(DEMO_EPOCH, tz=timezone.utc)

        placed = place_meta("abc123", "Hello", dt, {"foo": "bar"}, tmp_path)

        assert placed.updated is None
        assert placed.record()["updated"] is None
