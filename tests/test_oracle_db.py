import json
import unittest
from unittest.mock import MagicMock, patch

from modules.db import (
    OracleCollection,
    _COLLECTIONS,
    _append_scope,
    _compile_where,
    _decode_document,
)


class OracleMappingTests(unittest.TestCase):
    def test_where_uses_bind_parameters_and_null_checks(self):
        where, binds = _compile_where(
            _COLLECTIONS["users"],
            {"username": "abdullah", "email": None},
        )

        self.assertEqual(where, "USERNAME = :p0 AND EMAIL IS NULL")
        self.assertEqual(binds, {"p0": "abdullah"})

    def test_where_rejects_unknown_fields(self):
        with self.assertRaisesRegex(ValueError, "Unsupported Oracle filter field"):
            _compile_where(_COLLECTIONS["users"], {"not_a_field": "value"})

    def test_inventory_documents_are_isolated_from_hospital_stock(self):
        sql = _append_scope(
            _COLLECTIONS["stock"],
            "SELECT COUNT(*) FROM HMS_STOCK",
            "",
        )

        self.assertIn("JSON_VALUE(DOCUMENT_JSON, '$._inventory_type') IS NULL", sql)

    def test_document_codec_restores_json_fields_and_typed_values(self):
        spec = _COLLECTIONS["hospital_data"]
        row = {
            "SOURCE_ID": "hospital-1",
            "DOCUMENT_JSON": json.dumps({"synthetic": True}),
            "HOSPITAL_NAME": "Shamsi Hospital",
            "NUMBER_OF_GENERAL_BEDS": 0,
            "SPECIALIZATIONS_JSON": json.dumps(["Emergency"]),
        }

        document = _decode_document(spec, row)

        self.assertEqual(document["_id"], "hospital-1")
        self.assertTrue(document["synthetic"])
        self.assertEqual(document["hospital_name"], "Shamsi Hospital")
        self.assertEqual(document["number_of_general_beds"], 0)
        self.assertEqual(document["specializations"], ["Emergency"])

    def test_document_codec_accepts_oracle_decoded_json(self):
        document = _decode_document(
            _COLLECTIONS["Superadmin"],
            {
                "SOURCE_ID": "superadmin-1",
                "DOCUMENT_JSON": {"username": "abdullah"},
                "USERNAME": "abdullah",
            },
        )

        self.assertEqual(document["_id"], "superadmin-1")
        self.assertEqual(document["username"], "abdullah")

    def test_document_codec_accepts_oracle_decoded_json_fields(self):
        document = _decode_document(
            _COLLECTIONS["hospital_data"],
            {
                "SOURCE_ID": "hospital-1",
                "DOCUMENT_JSON": {"hospital_name": "Shamsi Hospital"},
                "SPECIALIZATIONS_JSON": ["Emergency", "Cardiology"],
            },
        )

        self.assertEqual(
            document["specializations"], ["Emergency", "Cardiology"])

    def test_document_codec_preserves_legacy_plain_text_json_field(self):
        document = _decode_document(
            _COLLECTIONS["hospital_data"],
            {
                "SOURCE_ID": "hospital-1",
                "DOCUMENT_JSON": {"hospital_name": "Shamsi Hospital"},
                "SPECIALIZATION_JSON": "General Medicine, Emergency",
            },
        )

        self.assertEqual(
            document["specialization"], "General Medicine, Emergency")

    def test_update_one_accepts_oracle_native_json_documents(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = (
            "superadmin-1",
            {"_id": "superadmin-1", "username": "old-name"},
        )
        cursor.rowcount = 1
        connection = MagicMock()
        connection.cursor.return_value = cursor
        context = MagicMock()
        context.__enter__.return_value = connection

        with patch("modules.db._connection", return_value=context):
            result = OracleCollection(_COLLECTIONS["Superadmin"]).update_one(
                {"_id": "superadmin-1"},
                {"$set": {"username": "new-name"}},
            )

        self.assertEqual(result.modified_count, 1)
        update_call = cursor.execute.call_args_list[-1]
        update_document = json.loads(update_call.args[1]["document_json"])
        self.assertEqual(update_document["username"], "new-name")


if __name__ == "__main__":
    unittest.main()
