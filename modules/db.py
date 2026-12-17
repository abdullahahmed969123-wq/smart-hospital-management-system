import json
import os
import re
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal

import oracledb


@dataclass(frozen=True)
class CollectionSpec:
    table: str
    fields: dict
    json_fields: frozenset = frozenset()


_COLLECTIONS = {
    "patients": CollectionSpec("HMS_PATIENTS", {
        "name": "NAME", "dob": "DOB", "gender": "GENDER", "address": "ADDRESS",
        "phone": "PHONE", "email": "EMAIL", "aadhaar": "AADHAAR",
        "bed_type": "BED_TYPE", "bed no": "BED_NO", "hospital_name": "HOSPITAL_NAME",
    }),
    "doctors": CollectionSpec("HMS_DOCTORS", {
        "name": "NAME", "specialization": "SPECIALIZATION", "qualification": "QUALIFICATION",
        "email": "EMAIL", "username": "USERNAME", "password": "PASSWORD_HASH",
        "phone": "PHONE", "aadhar": "AADHAR", "hospital_name": "HOSPITAL_NAME",
    }),
    "users": CollectionSpec("HMS_USERS", {
        "name": "NAME", "username": "USERNAME", "email": "EMAIL",
        "number": "NUMBER_VALUE", "phone": "PHONE_NUMBER", "password": "PASSWORD_HASH",
    }),
    "admin": CollectionSpec("HMS_ADMINS", {
        "hospital_mail": "HOSPITAL_MAIL", "hospital_name": "HOSPITAL_NAME",
        "hospital_password": "HOSPITAL_PASSWORD_HASH", "password": "PASSWORD_HASH",
        "username": "USERNAME",
    }),
    "appointment": CollectionSpec("HMS_APPOINTMENTS", {
        "name": "NAME", "username": "USERNAME", "number": "PHONE_NUMBER",
        "email": "EMAIL", "address": "ADDRESS", "appointment_date": "APPOINTMENT_DATE",
        "time_slot": "TIME_SLOT", "speciality": "SPECIALITY",
        "disease_description": "DISEASE_DESCRIPTION", "hospital_name": "HOSPITAL_NAME",
        "queue_number": "QUEUE_NUMBER", "appointed_doc": "APPOINTED_DOC",
    }),
    "contact": CollectionSpec("HMS_CONTACTS", {
        "name": "NAME", "email": "EMAIL", "number": "PHONE_NUMBER", "city": "CITY",
        "nearest_hospital": "NEAREST_HOSPITAL", "subject": "SUBJECT",
        "message": "MESSAGE", "comment": "COMMENT_TEXT",
    }),
    "Superadmin": CollectionSpec("HMS_SUPERADMINS", {
        "username": "USERNAME", "password": "PASSWORD_HASH",
    }),
    "hospital_data": CollectionSpec("HMS_HOSPITAL_DATA", {
        "hospital_id": "HOSPITAL_ID", "hospital_name": "HOSPITAL_NAME",
        "address_line1": "ADDRESS_LINE1", "address": "ADDRESS", "city": "CITY",
        "state": "STATE", "postal_code": "POSTAL_CODE", "contact_number": "CONTACT_NUMBER",
        "emergency_contact_number": "EMERGENCY_CONTACT_NUMBER",
        "email_address": "EMAIL_ADDRESS", "email": "EMAIL",
        "website_url": "WEBSITE_URL", "website": "WEBSITE",
        "number_of_general_beds": "NUMBER_OF_GENERAL_BEDS",
        "occupied_general": "OCCUPIED_GENERAL", "number_of_icu_beds": "NUMBER_OF_ICU_BEDS",
        "occupied_icu": "OCCUPIED_ICU", "number_of_ventilators": "NUMBER_OF_VENTILATORS",
        "occupied_ventilator": "OCCUPIED_VENTILATOR", "number_of_beds": "NUMBER_OF_BEDS",
        "general_beds_occupied": "GENERAL_BEDS_OCCUPIED", "icu_beds": "ICU_BEDS",
        "icu_beds_occupied": "ICU_BEDS_OCCUPIED", "ventilators": "VENTILATORS",
        "ventilators_occupied": "VENTILATORS_OCCUPIED",
        "emergency_department": "EMERGENCY_DEPARTMENT",
        "specialization": "SPECIALIZATION_JSON", "specializations": "SPECIALIZATIONS_JSON",
        "hospital_operating_hours": "HOSPITAL_OPERATING_HOURS",
        "operating_hours": "OPERATING_HOURS", "visiting_hours": "VISITING_HOURS",
        "pharmacy_on_site": "PHARMACY_ON_SITE",
        "total_number_of_nurses": "TOTAL_NUMBER_OF_NURSES", "total_nurses": "TOTAL_NURSES",
        "administrative_staff_count": "ADMINISTRATIVE_STAFF_COUNT",
        "administrative_staff": "ADMINISTRATIVE_STAFF",
        "total_doctor": "TOTAL_DOCTOR", "total_doctors": "TOTAL_DOCTORS",
        "total_inventory_distributors": "TOTAL_INVENTORY_DISTRIBUTORS",
        "inventory_distributors": "INVENTORY_DISTRIBUTORS",
        "ambulance_services": "AMBULANCE_SERVICES", "blood_bank": "BLOOD_BANK",
        "diagnostic_services": "DIAGNOSTIC_SERVICES",
        "charge_general_ward": "CHARGE_GENERAL_WARD", "charge_icu": "CHARGE_ICU",
        "charge_ventilator": "CHARGE_VENTILATOR", "date": "SOURCE_DATE",
    }, frozenset({"specialization", "specializations"})),
    "discharged": CollectionSpec("HMS_DISCHARGED", {
        "Patient ID": "PATIENT_ID", "patient_id": "PATIENT_ID",
        "Patient Name": "PATIENT_NAME", "patient_name": "PATIENT_NAME",
        "Admission Date": "ADMISSION_DATE", "admission_date": "ADMISSION_DATE",
        "Discharge Date": "DISCHARGE_DATE", "discharge_date": "DISCHARGE_DATE",
        "Date of Birth": "DATE_OF_BIRTH", "Diagnosis": "DIAGNOSIS",
        "diagnosis": "DIAGNOSIS", "Treatment": "TREATMENT", "treatment": "TREATMENT",
        "Doctor Name": "DOCTOR_NAME", "doctor_name": "DOCTOR_NAME",
        "Discharge Summary": "DISCHARGE_SUMMARY", "discharge_summary": "DISCHARGE_SUMMARY",
        "Follow-Up Instructions": "FOLLOW_UP_INSTRUCTIONS",
        "follow_up_instructions": "FOLLOW_UP_INSTRUCTIONS",
        "Medications": "MEDICATIONS", "medications": "MEDICATIONS",
        "Contact Info": "CONTACT_INFO", "contact_info": "CONTACT_INFO",
        "Gender": "GENDER", "gender": "GENDER", "Address": "ADDRESS",
        "address": "ADDRESS", "Bed Type": "BED_TYPE", "National ID (Aadhar)": "NATIONAL_ID",
    }),
    "inventory": CollectionSpec("HMS_INVENTORY_ORDERS", {
        "medicine_name": "MEDICINE_NAME", "medicine_composition": "MEDICINE_COMPOSITION",
        "medicine_quantity": "MEDICINE_QUANTITY", "order_comment": "ORDER_COMMENT",
        "hospital_name": "HOSPITAL_NAME",
    }),
    "stock": CollectionSpec("HMS_STOCK", {}),
    "feedback": CollectionSpec("HMS_FEEDBACK", {
        "name": "NAME", "email": "EMAIL", "phone": "PHONE", "service": "SERVICE",
        "issue": "ISSUE", "city": "CITY", "nearest_hospital": "NEAREST_HOSPITAL",
        "message": "MESSAGE",
    }),
}

_CLOB_COLUMNS = {
    "HMS_PATIENTS": frozenset({"ADDRESS"}),
    "HMS_APPOINTMENTS": frozenset({"ADDRESS", "DISEASE_DESCRIPTION"}),
    "HMS_CONTACTS": frozenset({"MESSAGE", "COMMENT_TEXT"}),
    "HMS_HOSPITAL_DATA": frozenset({
        "EMERGENCY_DEPARTMENT", "SPECIALIZATION_JSON",
        "SPECIALIZATIONS_JSON", "DIAGNOSTIC_SERVICES",
    }),
    "HMS_DISCHARGED": frozenset({
        "DIAGNOSIS", "TREATMENT", "DISCHARGE_SUMMARY",
        "FOLLOW_UP_INSTRUCTIONS", "MEDICATIONS", "CONTACT_INFO", "ADDRESS",
    }),
    "HMS_INVENTORY_ORDERS": frozenset({"MEDICINE_COMPOSITION", "ORDER_COMMENT"}),
    "HMS_FEEDBACK": frozenset({"ISSUE", "MESSAGE"}),
}


def _is_clob(spec, column):
    return column == "DOCUMENT_JSON" or column in _CLOB_COLUMNS.get(spec.table, ())

_pool = None
_pool_lock = threading.Lock()


def _get_pool():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                required = ("ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_DSN")
                missing = [name for name in required if not os.environ.get(name)]
                if missing:
                    raise RuntimeError(
                        "Set these environment variables to use Oracle: "
                        + ", ".join(missing)
                    )
                _pool = oracledb.create_pool(
                    user=os.environ["ORACLE_USER"],
                    password=os.environ["ORACLE_PASSWORD"],
                    dsn=os.environ["ORACLE_DSN"],
                    min=1,
                    max=4,
                    increment=1,
                )
    return _pool


@contextmanager
def _connection(write=False):
    connection = _get_pool().acquire()
    try:
        yield connection
        if write:
            connection.commit()
    except Exception:
        if write:
            connection.rollback()
        raise
    finally:
        connection.close()


def _compile_where(spec, query):
    clauses = []
    binds = {}
    for index, (field, value) in enumerate((query or {}).items()):
        if field in ("_id", "source_id"):
            column = "SOURCE_ID"
        else:
            column = spec.fields.get(field)
        if column is None:
            raise ValueError("Unsupported Oracle filter field: {}".format(field))
        if value is None:
            clauses.append("{} IS NULL".format(column))
        else:
            bind_name = "p{}".format(index)
            clauses.append("{} = :{}".format(column, bind_name))
            binds[bind_name] = value
    return " AND ".join(clauses), binds


def _append_scope(spec, sql, where):
    if spec.table == "HMS_STOCK":
        scope = "JSON_VALUE(DOCUMENT_JSON, '$._inventory_type') IS NULL"
        where = "{} AND ({})".format(scope, where) if where else scope
    return sql + (" WHERE " + where if where else "")


def _read_lob(value):
    read = getattr(value, "read", None)
    return read() if callable(read) else value


def _normal_value(value):
    value = _read_lob(value)
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def _decode_document(spec, row):
    document_json = _read_lob(row.get("DOCUMENT_JSON"))
    if isinstance(document_json, (dict, list, int, float, bool)):
        document = document_json
    elif document_json:
        document = json.loads(document_json)
    else:
        document = {}

    if not isinstance(document, dict):
        raise ValueError("Oracle DOCUMENT_JSON must contain a JSON object")

    source_id = row.get("SOURCE_ID")
    if source_id is not None:
        document.setdefault("_id", str(source_id))
    for field, column in spec.fields.items():
        value = row.get(column)
        if value is None:
            continue
        if field in spec.json_fields:
            value = _read_lob(value)
            if isinstance(value, (str, bytes, bytearray)):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError:
                    value = value.decode("utf-8") if isinstance(value, (bytes, bytearray)) else value
        else:
            value = _normal_value(value)
        document.setdefault(field, value)
    return document


@dataclass(frozen=True)
class InsertOneResult:
    inserted_id: str


@dataclass(frozen=True)
class UpdateResult:
    modified_count: int


class OracleCursor:
    def __init__(self, documents):
        self._documents = iter(documents)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._documents)

    def next(self):
        return next(self._documents)


class OracleCollection:
    def __init__(self, spec):
        self._spec = spec

    def _select_columns(self):
        columns = ["SOURCE_ID", "DOCUMENT_JSON"]
        columns.extend(column for column in dict.fromkeys(self._spec.fields.values())
                       if column not in columns)
        return ", ".join(columns)

    def _select(self, query, single=False, for_update=False):
        where, binds = _compile_where(self._spec, query)
        sql = "SELECT {} FROM {}".format(self._select_columns(), self._spec.table)
        sql = _append_scope(self._spec, sql, where)
        if single:
            sql += " AND ROWNUM = 1" if " WHERE " in sql else " WHERE ROWNUM = 1"
        if for_update:
            sql += " FOR UPDATE"
        with _connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(sql, binds)
                names = [column[0] for column in cursor.description]
                rows = cursor.fetchall()
                return [
                    _decode_document(self._spec, dict(zip(names, row)))
                    for row in rows
                ]
            finally:
                cursor.close()

    def find_one(self, query=None):
        documents = self._select(query, single=True)
        return documents[0] if documents else None

    def find(self, query=None):
        return OracleCursor(self._select(query))

    def insert_one(self, document):
        payload = dict(document)
        source_id = str(payload.get("_id") or uuid.uuid4())
        payload["_id"] = source_id
        values = {
            "SOURCE_ID": source_id,
            "DOCUMENT_JSON": json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
        }
        for field, column in self._spec.fields.items():
            if field in payload:
                value = payload[field]
                if field in self._spec.json_fields:
                    value = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
                values[column] = value

        columns = list(values)
        placeholders = [":v{}".format(index) for index in range(len(columns))]
        binds = {"v{}".format(index): values[column] for index, column in enumerate(columns)}
        sql = "INSERT INTO {} ({}) VALUES ({})".format(
            self._spec.table, ", ".join(columns), ", ".join(placeholders)
        )
        with _connection(write=True) as connection:
            cursor = connection.cursor()
            try:
                cursor.setinputsizes(**{
                    "v{}".format(index): oracledb.DB_TYPE_CLOB
                    for index, column in enumerate(columns)
                    if _is_clob(self._spec, column)
                })
                cursor.execute(sql, binds)
            finally:
                cursor.close()
        return InsertOneResult(source_id)

    def update_one(self, query, update):
        where, binds = _compile_where(self._spec, query)
        sql = "SELECT {}, DOCUMENT_JSON FROM {}".format(
            "SOURCE_ID", self._spec.table
        )
        sql = _append_scope(self._spec, sql, where)
        sql += " AND ROWNUM = 1 FOR UPDATE" if " WHERE " in sql else " WHERE ROWNUM = 1 FOR UPDATE"

        with _connection(write=True) as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(sql, binds)
                row = cursor.fetchone()
                if row is None:
                    return UpdateResult(0)
                source_id, document_json = row
                document = _decode_document(
                    self._spec,
                    {"SOURCE_ID": source_id, "DOCUMENT_JSON": document_json},
                )
                original = dict(document)

                for operator, values in update.items():
                    if operator == "$set":
                        document.update(values)
                    elif operator == "$inc":
                        for field, amount in values.items():
                            document[field] = (document.get(field) or 0) + amount
                    else:
                        raise ValueError("Unsupported Oracle update operator: {}".format(operator))

                if document == original:
                    return UpdateResult(0)

                assignments = ["DOCUMENT_JSON = :document_json"]
                update_binds = {
                    "document_json": json.dumps(
                        document, separators=(",", ":"), ensure_ascii=False
                    ),
                    "source_id": source_id,
                }
                updated_columns = set()
                clob_binds = {}
                changed_fields = {
                    field for field in set(document) | set(original)
                    if document.get(field) != original.get(field)
                }
                for field in changed_fields:
                    column = self._spec.fields.get(field)
                    if column is None or column in updated_columns:
                        continue
                    value = document.get(field)
                    if field in self._spec.json_fields and value is not None:
                        value = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
                    bind_name = "u{}".format(len(updated_columns))
                    assignments.append("{} = :{}".format(column, bind_name))
                    update_binds[bind_name] = value
                    if _is_clob(self._spec, column):
                        clob_binds[bind_name] = oracledb.DB_TYPE_CLOB
                    updated_columns.add(column)

                cursor.setinputsizes(document_json=oracledb.DB_TYPE_CLOB, **clob_binds)
                cursor.execute(
                    "UPDATE {} SET {} WHERE SOURCE_ID = :source_id".format(
                        self._spec.table, ", ".join(assignments)
                    ),
                    update_binds,
                )
                return UpdateResult(cursor.rowcount)
            finally:
                cursor.close()

    def count_documents(self, query=None):
        where, binds = _compile_where(self._spec, query)
        sql = "SELECT COUNT(*) FROM {}".format(self._spec.table)
        sql = _append_scope(self._spec, sql, where)
        with _connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(sql, binds)
                return cursor.fetchone()[0]
            finally:
                cursor.close()

    def distinct(self, field):
        if field in ("_id", "source_id"):
            column = "SOURCE_ID"
        else:
            column = self._spec.fields.get(field)
        if column is None:
            raise ValueError("Unsupported Oracle distinct field: {}".format(field))
        with _connection() as connection:
            cursor = connection.cursor()
            try:
                sql = "SELECT DISTINCT {} FROM {}".format(column, self._spec.table)
                sql = _append_scope(self._spec, sql, "{} IS NOT NULL".format(column))
                cursor.execute(sql)
                return [_normal_value(row[0]) for row in cursor.fetchall()]
            finally:
                cursor.close()

    def aggregate(self, pipeline):
        query = {}
        group = None
        for stage in pipeline:
            if "$match" in stage:
                query = stage["$match"]
            elif "$group" in stage:
                group = stage["$group"]
            else:
                raise ValueError("Unsupported Oracle aggregate stage")
        if group is None or group.get("_id") is not None:
            raise ValueError("Oracle aggregate requires a single ungrouped $sum stage")

        expressions = []
        aliases = []
        for alias, expression in group.items():
            if alias == "_id":
                continue
            if not isinstance(expression, dict) or "$sum" not in expression:
                raise ValueError("Only $sum aggregate expressions are supported")
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", alias):
                raise ValueError("Invalid Oracle aggregate alias: {}".format(alias))
            source = expression["$sum"]
            if source == 1:
                sql_expression = "COUNT(*)"
            elif isinstance(source, str) and source.startswith("$"):
                field = source[1:]
                column = self._spec.fields.get(field)
                if column is None:
                    raise ValueError("Unsupported Oracle aggregate field: {}".format(field))
                sql_expression = "COALESCE(SUM({}), 0)".format(column)
            else:
                raise ValueError("Unsupported Oracle $sum source: {}".format(source))
            expressions.append("{} AS {}".format(sql_expression, alias.upper()))
            aliases.append(alias)

        where, binds = _compile_where(self._spec, query)
        sql = "SELECT {} FROM {}".format(", ".join(expressions), self._spec.table)
        sql = _append_scope(self._spec, sql, where)
        with _connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(sql, binds)
                row = cursor.fetchone()
                if row is None:
                    return OracleCursor([])
                return OracleCursor([{
                    alias: _normal_value(value)
                    for alias, value in zip(aliases, row)
                }])
            finally:
                cursor.close()


patients_collection = OracleCollection(_COLLECTIONS["patients"])
doctors_collection = OracleCollection(_COLLECTIONS["doctors"])
users_collection = OracleCollection(_COLLECTIONS["users"])
admin_collection = OracleCollection(_COLLECTIONS["admin"])
appointment_collection = OracleCollection(_COLLECTIONS["appointment"])
contact_collection = OracleCollection(_COLLECTIONS["contact"])
superadmin_collection = OracleCollection(_COLLECTIONS["Superadmin"])
hospital_data_collection = OracleCollection(_COLLECTIONS["hospital_data"])
hospital_discharge_collection = OracleCollection(_COLLECTIONS["discharged"])
inventory_collection = OracleCollection(_COLLECTIONS["inventory"])
stock_collection = OracleCollection(_COLLECTIONS["stock"])
feedback_collection = OracleCollection(_COLLECTIONS["feedback"])
