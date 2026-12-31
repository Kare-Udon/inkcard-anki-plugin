"""版本间隙的原生评分回归；只打开本测试创建的临时合成库。"""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_compact_service import (
    DEVICE,
    NATIVE_TEMP,
    PROFILE,
    SESSION,
    SyntheticFixture,
    count_active_answers,
)
from inkcards_anki_bridge.services.compact_application import CompactApplicationError
from inkcards_anki_bridge.storage import ReceiptRegressionError


class GenerationCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(
            prefix="inkcards-native-service-", dir=NATIVE_TEMP
        )
        self.f = SyntheticFixture(Path(self.tmp.name))

    def tearDown(self):
        self.f.close()
        self.tmp.cleanup()

    def pending(self, rows=None):
        snapshot = self.f.publish_production_snapshot()
        self.f.receive(snapshot, rows or [[1, 3, self.f.times()[0], 120]])
        self.f.store.set_collection_generation(1)
        return snapshot

    def test_unchanged_gap_applies_once_and_keeps_event_identity(self):
        self.pending()
        event = self.f.store.query_compact_events(DEVICE, SESSION)[0]
        with count_active_answers(self.f) as calls:
            result = self.f.apply_one()
            self.assertEqual(result.status, "applied", result.to_dict())
            again = self.f.service.recover_pending(
                self.f.collection,
                DEVICE,
                SESSION,
                collection_identity=PROFILE,
                expected_generation=2,
            )
        self.assertEqual((calls[0], again.status), (1, "idle"))
        self.assertEqual(self.f.store.query_compact_events(DEVICE, SESSION)[0], event)
        app = self.f.store.query_compact_applications(DEVICE, SESSION)[0]
        proof = json.loads(
            json.loads(app.policy_json)["authorization"]["baseline_proof_json"]
        )
        self.assertEqual(proof["gaps"], [[0, 1]])
        self.assertEqual(
            (app.collection_generation, app.collection_generation_after), (1, 2)
        )

    def test_same_card_receipts_and_later_gap_survive_reopen(self):
        times = self.f.times()
        snapshot = self.f.publish_production_snapshot()
        self.f.receive(snapshot, [[1, 3, times[0], 120], [1, 4, times[1], 130]])
        self.assertEqual(self.f.apply_one().status, "applied")
        self.f.store.set_collection_generation(2)
        with count_active_answers(self.f) as calls:
            result = self.f.apply_one()
        self.assertEqual(result.status, "applied", result.to_dict())
        self.assertEqual(calls[0], 1)
        self.f.close()
        self.f = SyntheticFixture(Path(self.tmp.name), create=False)
        with count_active_answers(self.f, forbid=True):
            result = self.f.service.recover_pending(
                self.f.collection,
                DEVICE,
                SESSION,
                collection_identity=PROFILE,
                expected_generation=3,
            )
        self.assertEqual(result.status, "idle")
        self.assertTrue(self.f.store.pull_gate(DEVICE, SESSION).allowed)

    def _sync_previous_score(self, *, gap=True):
        times = self.f.times()
        snapshot = self.f.publish_production_snapshot()
        self.f.receive(snapshot, [[1, 3, times[0], 120], [1, 4, times[1], 130]])
        self.assertEqual(self.f.apply_one().status, "applied")
        cid = self.f.meta["card_ids"][0]
        db = self.f.collection.db
        self.assertEqual(db.scalar("SELECT usn FROM cards WHERE id=?", cid), -1)
        self.assertEqual(db.scalar("SELECT usn FROM revlog WHERE cid=?", cid), -1)
        db.execute("UPDATE cards SET usn=599 WHERE id=?", cid)
        db.execute("UPDATE revlog SET usn=599 WHERE cid=?", cid)
        if gap:
            self.f.store.set_collection_generation(2)
        return cid

    def test_synced_predecessor_applies_once_across_generation_gap(self):
        cid = self._sync_previous_score()
        with count_active_answers(self.f) as calls:
            result = self.f.apply_one()
            self.assertEqual(result.status, "applied", result.to_dict())
            again = self.f.service.recover_pending(
                self.f.collection, DEVICE, SESSION, collection_identity=PROFILE, expected_generation=3
            )
        self.assertEqual((calls[0], again.status), (1, "idle"))
        self.assertEqual(self.f.collection.db.list(
            "SELECT usn FROM revlog WHERE cid=? ORDER BY id", cid
        ), [599, -1])

    def _sync_after_new_snapshot(self):
        times = self.f.times()
        self.f.receive(self.f.publish_production_snapshot(), [[1, 3, times[0], 120]])
        self.assertEqual(self.f.apply_one().status, "applied")
        self.f.store.set_collection_generation(2)
        snapshot = self.f.publish_production_snapshot()
        receipts, conflict = self.f.store.receive_compact_batch(
            DEVICE, SESSION, snapshot, 2, [[1, 4, times[1], 130]]
        )
        self.assertTrue(receipts and not conflict)
        cid = self.f.meta["card_ids"][0]
        db = self.f.collection.db
        db.execute("UPDATE cards SET usn=601 WHERE id=?", cid)
        db.execute("UPDATE revlog SET usn=601 WHERE cid=?", cid)
        self.f.store.set_collection_generation(3)
        return cid

    def test_synced_receipt_after_new_snapshot_applies_once(self):
        cid = self._sync_after_new_snapshot()
        with count_active_answers(self.f) as calls:
            self.assertEqual(self.f.apply_one().status, "applied")
            again = self.f.service.recover_pending(
                self.f.collection, DEVICE, SESSION, collection_identity=PROFILE, expected_generation=4
            )
        self.assertEqual((calls[0], again.status), (1, "idle"))
        self.assertEqual(self.f.collection.db.list(
            "SELECT usn FROM revlog WHERE cid=? ORDER BY id", cid
        ), [601, -1])

    def test_synced_snapshot_anchor_survives_later_gap(self):
        cid = self._sync_after_new_snapshot()
        event = self.f.store.query_compact_events(DEVICE, SESSION)[1]
        receipts, conflict = self.f.store.receive_compact_batch(
            DEVICE, SESSION, event.snapshot_id, 3, [[1, 3, self.f.times()[2], 120]]
        )
        self.assertTrue(receipts and not conflict)
        with count_active_answers(self.f) as calls:
            self.assertEqual(self.f.apply_one().status, "applied")
            self.f.store.set_collection_generation(5)
            self.assertEqual(self.f.apply_one().status, "applied")
        self.assertEqual(calls[0], 2)
        self.assertEqual(self.f.collection.db.scalar("SELECT count(*) FROM revlog WHERE cid=?", cid), 3)

    def test_store_rechecks_synced_snapshot_history_before_intent(self):
        self._sync_after_new_snapshot()
        original = self.f.store.begin_compact_apply

        def forged(*args, **kwargs):
            kwargs = copy.deepcopy(kwargs)
            kwargs["plan_json"]["before"]["native_revlogs"][0][7] += 1
            return original(*args, **kwargs)

        with patch.object(self.f.store, "begin_compact_apply", side_effect=forged):
            with count_active_answers(self.f, forbid=True), self.assertRaises(ReceiptRegressionError) as caught:
                self.f.apply_one()
        self.assertEqual(caught.exception.code, "compact_snapshot_baseline_invalid")
        self.assertIsNone(self.f.store.query_compact_applications(DEVICE, SESSION)[1].intent_id)

    def test_synced_new_snapshot_still_rejects_history_drift(self):
        cid = self._sync_after_new_snapshot()
        db = self.f.collection.db
        for field in ("usn", "time", "ease", "ivl"):
            with self.subTest(field=field), count_active_answers(self.f, forbid=True):
                db.execute(f"UPDATE revlog SET {field}={field}+1 WHERE cid=?", cid)
                try:
                    with self.assertRaises(CompactApplicationError) as caught:
                        self.f.apply_one()
                    self.assertEqual(caught.exception.code, "snapshot_last_review_source_conflict")
                    self.assertIsNone(self.f.store.query_compact_applications(DEVICE, SESSION)[1].intent_id)
                finally:
                    db.execute(f"UPDATE revlog SET {field}={field}-1 WHERE cid=?", cid)

    def test_synced_predecessor_without_generation_gap(self):
        self._sync_previous_score(gap=False)
        self.assertEqual(self.f.apply_one().status, "applied")

    def test_sync_requires_consistent_assignment_and_keeps_prior_usns(self):
        from anki.cards_pb2 import Card
        from inkcards_anki_bridge.anki.compact_260903 import CompactNativeError, verify_receipt_native

        def card_hex(usn):
            return Card(id=7, usn=usn).SerializeToString(deterministic=True).hex()

        def review(row_id, usn):
            return [row_id, 7, usn, 3, 5, 2, 2500, 500, 1]

        receipt = {"native_card_hex": card_hex(-1), "native_revlogs": [review(1, 12), review(2, -1)]}
        synced = [review(1, 12), review(2, 599)]
        verify_receipt_native(receipt, card_hex(599), synced)
        self.assertEqual(synced[1][2], 599)
        self.assertEqual(receipt["native_revlogs"][1][2], -1)
        for history in (
            [review(1, 599), review(2, 599)],
            [review(1, 12), review(2, 600)],
            synced[:1], synced[::-1], synced + [review(3, 599)],
        ):
            with self.subTest(history=history), self.assertRaises(CompactNativeError):
                verify_receipt_native(receipt, card_hex(599), history)
        confirmed = {"native_card_hex": card_hex(599), "native_revlogs": synced}
        for usn in (-1, 600):
            with self.subTest(usn=usn), self.assertRaises(CompactNativeError):
                verify_receipt_native(confirmed, card_hex(usn), synced)

    def test_sync_between_authorization_and_apply_requires_fresh_authorization(self):
        cid = self._sync_previous_score()
        args = dict(collection_identity=PROFILE, expected_generation=2)
        auth = self.f.service.authorize_next(self.f.collection, DEVICE, SESSION, **args)
        self.f.collection.db.execute("UPDATE revlog SET usn=600 WHERE cid=?", cid)
        with count_active_answers(self.f, forbid=True):
            result = self.f.service.apply_pending(
                self.f.collection, DEVICE, SESSION, authorization=auth, **args
            )
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(self.f.store.query_compact_applications(DEVICE, SESSION)[1].intent_id)

    def test_sync_does_not_hide_native_or_history_edits(self):
        cid = self._sync_previous_score()
        db = self.f.collection.db
        for table, key, field in (
            ("cards", "id", "mod"), ("cards", "id", "flags"), ("cards", "id", "ivl"),
            ("revlog", "cid", "factor"), ("revlog", "cid", "ease"),
        ):
            with self.subTest(field=field), count_active_answers(self.f, forbid=True):
                db.execute(f"UPDATE {table} SET {field}={field}+1 WHERE {key}=?", cid)
                try:
                    with self.assertRaises(CompactApplicationError):
                        self.f.apply_one()
                    self.assertIsNone(
                        self.f.store.query_compact_applications(DEVICE, SESSION)[1].intent_id
                    )
                finally:
                    db.execute(f"UPDATE {table} SET {field}={field}-1 WHERE {key}=?", cid)

    def test_changed_state_still_rejects_before_intent(self):
        self.pending()
        card = self.f.collection.get_card(self.f.meta["card_ids"][0])
        card.ivl += 1
        self.f.collection.update_card(card)
        before = self.f.native_frame()
        with count_active_answers(self.f, forbid=True):
            with self.assertRaises(CompactApplicationError):
                self.f.apply_one()
        self.assertEqual(self.f.native_frame(), before)
        self.assertIsNone(
            self.f.store.query_compact_applications(DEVICE, SESSION)[0].intent_id
        )

    def test_store_rejects_forged_or_missing_gap_proof(self):
        self.pending()
        original = self.f.store.begin_compact_apply
        for tamper in ("missing", "generation", "counters", "receipts"):
            with self.subTest(tamper=tamper):

                def forged(*args, **kwargs):
                    kwargs = copy.deepcopy(kwargs)
                    policy = kwargs["plan_json"]["policy"]
                    proof = json.loads(policy["baseline_proof_json"])
                    if tamper == "missing":
                        policy.pop("baseline_proof_json")
                    else:
                        if tamper == "generation":
                            proof["to_generation"] += 1
                        elif tamper == "counters":
                            proof["counters_sha256"] = "f" * 64
                        else:
                            proof["receipts"] = ["f" * 64]
                        policy["baseline_proof_json"] = json.dumps(proof)
                    kwargs["policy_json"]["authorization"] = policy
                    return original(*args, **kwargs)

                with patch.object(
                    self.f.store, "begin_compact_apply", side_effect=forged
                ):
                    with count_active_answers(self.f, forbid=True):
                        with self.assertRaises(ReceiptRegressionError):
                            self.f.apply_one()
                self.assertIsNone(
                    self.f.store.query_compact_applications(DEVICE, SESSION)[
                        0
                    ].intent_id
                )

    def test_gap_authorization_is_invalidated_by_later_native_change(self):
        self.pending()
        auth = self.f.service.authorize_next(
            self.f.collection,
            DEVICE,
            SESSION,
            collection_identity=PROFILE,
            expected_generation=1,
        )
        card = self.f.collection.get_card(self.f.meta["card_ids"][0])
        card.ivl += 1
        self.f.collection.update_card(card)
        before = self.f.native_frame()
        with count_active_answers(self.f, forbid=True):
            result = self.f.service.apply_pending(
                self.f.collection,
                DEVICE,
                SESSION,
                collection_identity=PROFILE,
                expected_generation=1,
                authorization=auth,
            )
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.f.native_frame(), before)
        self.assertIsNone(
            self.f.store.query_compact_applications(DEVICE, SESSION)[0].intent_id
        )

    def test_two_devices_and_interleaved_receipts_keep_shared_counters(self):
        snapshot = self.pending()
        self.f.store.register_device("device-b", "token-b")
        self.f.store.open_session("device-b", "session-b")
        self.f.store.receive_compact_batch(
            "device-b", "session-b", snapshot, 1, [[2, 3, self.f.times()[1], 120]]
        )
        auth = self.f.service.authorize_next(
            self.f.collection,
            "device-b",
            "session-b",
            collection_identity=PROFILE,
            expected_generation=1,
        )
        result = self.f.service.apply_pending(
            self.f.collection,
            "device-b",
            "session-b",
            collection_identity=PROFILE,
            expected_generation=1,
            authorization=auth,
        )
        self.assertEqual(result.status, "applied", result.to_dict())
        with count_active_answers(self.f) as calls:
            result = self.f.apply_one()
        self.assertEqual((result.status, calls[0]), ("applied", 1), result.to_dict())
        self.assertEqual(self.f.store.get_collection_generation(), 3)
        self.assertTrue(self.f.store.pull_gate(DEVICE, SESSION).allowed)

    def test_committed_native_score_without_receipt_recovers_without_rescoring(self):
        self.pending()
        with patch.object(
            self.f.store,
            "finish_compact_apply",
            side_effect=OSError("test interruption"),
        ):
            with count_active_answers(self.f) as calls:
                result = self.f.apply_one()
        self.assertEqual((result.status, calls[0]), ("unknown", 1))
        self.f.close()
        self.f = SyntheticFixture(Path(self.tmp.name), create=False)
        with count_active_answers(self.f, forbid=True):
            result = self.f.service.recover_pending(
                self.f.collection,
                DEVICE,
                SESSION,
                collection_identity=PROFILE,
                expected_generation=1,
            )
        self.assertEqual(result.status, "applied", result.to_dict())
        self.assertEqual(self.f.store.get_collection_generation(), 2)

    def test_gap_never_hides_real_counter_or_preset_changes(self):
        self.pending()
        for change in ("counter", "preset"):
            with self.subTest(change=change):
                if change == "counter":
                    deck = self.f.collection._backend.get_deck(self.f.meta["parent"])
                    deck.common.review_studied += 1
                    self.f.collection._backend.update_deck(deck)
                else:
                    config = self.f.collection.decks.config_dict_for_deck_id(
                        self.f.meta["deck_ids"][0]
                    )
                    config["rev"]["maxIvl"] = 1234
                    self.f.collection.decks.save(config)
                before = self.f.native_frame()
                with count_active_answers(self.f, forbid=True):
                    with self.assertRaises(CompactApplicationError):
                        self.f.apply_one()
                self.assertEqual(self.f.native_frame(), before)

    def test_cached_last_review_time_does_not_hide_history_only_change(self):
        self.pending()
        cid = self.f.meta["card_ids"][0]
        self.f.collection.db.execute(
            "INSERT INTO revlog(id,cid,usn,ease,ivl,lastIvl,factor,time,type) VALUES(?,?,?,?,?,?,?,?,?)",
            self.f.times()[0] - 1000,
            cid,
            -1,
            3,
            7,
            7,
            2500,
            100,
            1,
        )
        before = self.f.native_frame()
        with count_active_answers(self.f, forbid=True):
            with self.assertRaises(CompactApplicationError):
                self.f.apply_one()
        self.assertEqual(self.f.native_frame(), before)
