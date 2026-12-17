import unittest
from unittest.mock import MagicMock, patch

from app import app
from modules.admin import bcrypt as admin_bcrypt
from modules.superadmin import bcrypt as superadmin_bcrypt


class AppRouteTests(unittest.TestCase):
    def test_hospital_data_update_route_is_registered_for_post(self):
        route = next(
            rule
            for rule in app.url_map.iter_rules()
            if rule.rule == "/update_hospital_data"
        )

        self.assertIn("POST", route.methods)
        self.assertEqual(
            route.endpoint, "admin_blueprint.update_hospital_data")

    def test_hospital_data_update_route_applies_json_changes(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="superadmin", role="superadmin")

        with patch("modules.admin.hospital_data_collection.update_one") as update:
            with patch("modules.admin.hospital_data_collection.find_one") as find_one:
                find_one.return_value = {
                    "hospital_id": "test-hospital",
                    "hospital_name": "Test Hospital",
                }
                update.return_value.modified_count = 1
                response = client.post(
                    "/update_hospital_data",
                    json={"hospital_id": "test-hospital", "city": "Karachi"},
                )

        self.assertEqual(response.status_code, 200)
        update.assert_called_once_with(
            {"hospital_id": "test-hospital"},
            {"$set": {"city": "Karachi"}},
        )

    def test_hospital_data_update_requires_an_authorized_role(self):
        response = app.test_client().post(
            "/update_hospital_data",
            json={"hospital_id": "test-hospital", "city": "Karachi"},
        )

        self.assertEqual(response.status_code, 401)

    def test_inventory_stock_template_is_available_to_flask(self):
        response = app.test_client().get("/stock_detail")

        self.assertEqual(response.status_code, 200)

    def test_admin_login_sets_hospital_session(self):
        password_hash = admin_bcrypt.generate_password_hash(
            "temporary-test-password"
        ).decode("utf-8")
        client = app.test_client()
        with patch("modules.admin.admin_collection.find_one") as find_one:
            find_one.return_value = {
                "hospital_mail": "admin@example.com",
                "hospital_password": password_hash,
                "hospital_name": "Test Hospital",
            }
            response = client.post(
                "/admin_login",
                data={"username": "admin@example.com", "password": "temporary-test-password"},
            )

        self.assertEqual(response.status_code, 302)
        with client.session_transaction() as session:
            self.assertEqual(session["hospital_name"], "Test Hospital")
            self.assertEqual(session["role"], "admin")

    def test_superadmin_add_hospital_works_without_smtp(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="superadmin", role="superadmin")

        with patch.dict("os.environ", {"SMTP_EMAIL": "", "SMTP_APP_PASSWORD": ""}), \
                patch("modules.superadmin.admin_collection.find_one", return_value=None), \
                patch("modules.superadmin.admin_collection.insert_one") as insert:
            response = client.post(
                "/superadmin/addHospital",
                data={
                    "hospitalName": "Demo Hospital",
                    "hospitalmail": "demo@example.com",
                    "hospitalpass": "temporary-test-password",
                },
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"SMTP is not configured", response.data)
        document = insert.call_args.args[0]
        self.assertTrue(
            superadmin_bcrypt.check_password_hash(
                document["hospital_password"], "temporary-test-password"
            )
        )

    def test_admin_feedback_post_persists_feedback_and_redirects(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.feedback_collection.insert_one") as insert:
            response = client.post(
                "/admin_feedback",
                data={
                    "uname": "Test",
                    "email": "test@example.com",
                    "phone": "5550100",
                    "satisfy": "yes",
                    "msg": "Test feedback",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/admin_feedback")
        payload = insert.call_args.args[0]
        self.assertEqual(payload["satisfied"], "Yes")
        self.assertEqual(payload["solved"], "No")

    def test_admin_appointment_post_saves_hospital_scoped_booking(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.appointment_collection.count_documents", return_value=2), \
                patch("modules.admin.appointment_collection.insert_one") as insert:
            response = client.post(
                "/admin_appointment",
                data={
                    "name": "Demo Patient",
                    "phone": "+923000000000",
                    "email": "demo@example.com",
                    "Address": "Karachi",
                    "dat": "2099-01-01",
                    "time_slot": "10:00",
                    "diseaseInput": "General Medicine",
                    "diseaseDescription": "Routine checkup",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/admin/manage_appointment")
        payload = insert.call_args.args[0]
        self.assertEqual(payload["hospital_name"], "Test Hospital")
        self.assertEqual(payload["queue_number"], 3)
        self.assertEqual(payload["time_slot"], "10:00")

    def test_admin_add_patient_persists_record_and_updates_bed_count(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.hospital_data_collection.find_one") as find_hospital, \
                patch("modules.admin.patients_collection.find_one", return_value=None), \
                patch("modules.admin.patients_collection.insert_one") as insert_patient, \
                patch("modules.admin.hospital_data_collection.update_one") as update_hospital:
            find_hospital.return_value = {
                    "hospital_id": "HMS-OTHER-HOSPITAL",
                    "hospital_name": "Other Hospital",
                    "number_of_general_beds": 5,
                    "occupied_general": 2,
            }
            insert_patient.return_value.inserted_id = "patient-1"
            response = client.post(
                "/add_patient",
                data={
                    "Name": "Demo Patient",
                    "dob": "1990-01-01",
                    "gender": "other",
                    "address": "Demo address",
                    "phone": "0000000000",
                    "email": "demo.patient@example.com",
                    "national_id": "12345-1234567-1",
                    "hospital_id": "HMS-OTHER-HOSPITAL",
                    "bedtype": "general",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/admin/")
        patient = insert_patient.call_args.args[0]
        self.assertEqual(patient["bed no"], "HMS-OTHER-HOSPITAL-G-003")
        self.assertEqual(patient["hospital_name"], "Other Hospital")
        self.assertEqual(patient["aadhaar"], "12345-1234567-1")
        self.assertEqual(patient["added_by"], "admin@example.com")
        update_hospital.assert_called_once_with(
            {"hospital_id": "HMS-OTHER-HOSPITAL"},
            {"$inc": {"occupied_general": 1, "general_beds_occupied": 1}},
        )

    def test_admin_add_patient_rejects_malformed_national_id(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.hospital_data_collection.find_one") as find_hospital, \
                patch("modules.admin.patients_collection.insert_one") as insert_patient:
            response = client.post(
                "/add_patient",
                data={
                    "Name": "Demo Patient",
                    "national_id": "123456-1234567-1",
                    "hospital_id": "HMS-OTHER-HOSPITAL",
                    "bedtype": "general",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/add_patient", response.headers["Location"])
        find_hospital.assert_not_called()
        insert_patient.assert_not_called()

    def test_admin_add_patient_form_lists_hospitals_and_defaults_to_admin_hospital(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        hospitals = [
            {"hospital_id": "HMS-TEST-HOSPITAL", "hospital_name": "Test Hospital"},
            {"hospital_id": "HMS-OTHER-HOSPITAL", "hospital_name": "Other Hospital"},
        ]
        with patch("modules.admin.hospital_data_collection.find", return_value=hospitals):
            response = client.get("/add_patient")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="HMS-TEST-HOSPITAL"', response.data)
        self.assertIn(b'value="HMS-OTHER-HOSPITAL"', response.data)
        self.assertIn(b'National ID:', response.data)
        self.assertNotIn(b'National ID (Aadhar)', response.data)

    def test_admin_rejects_patient_assignment_when_no_beds_are_available(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.hospital_data_collection.find_one") as find_hospital, \
                patch("modules.admin.patients_collection.insert_one") as insert_patient:
            find_hospital.return_value = {
                "hospital_id": "HMS-TEST-HOSPITAL",
                "hospital_name": "Test Hospital",
                "number_of_general_beds": 1,
                "occupied_general": 1,
            }
            response = client.post(
                "/add_patient",
                data={
                    "Name": "Demo Patient",
                    "dob": "1990-01-01",
                    "gender": "other",
                    "address": "Demo address",
                    "phone": "0000000000",
                    "email": "demo.patient@example.com",
                    "national_id": "12345-1234567-1",
                    "hospital_id": "HMS-TEST-HOSPITAL",
                    "bedtype": "general",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/add_patient", response.headers["Location"])
        insert_patient.assert_not_called()

    def test_admin_dashboard_shows_only_the_recent_patient_added_by_this_admin(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(
                username="admin@example.com",
                role="admin",
                hospital_name="Test Hospital",
                last_added_patient_id="patient-1",
            )

        with patch("modules.admin.appointment_collection.count_documents", return_value=0), \
                patch("modules.admin.hospital_data_collection.find_one", return_value={
                    "number_of_general_beds": 10,
                    "occupied_general": 1,
                    "number_of_icu_beds": 4,
                    "occupied_icu": 0,
                    "number_of_ventilators": 2,
                    "occupied_ventilator": 0,
                }), \
                patch("modules.admin.patients_collection.count_documents", return_value=1), \
                patch("modules.admin.patients_collection.find_one", return_value={
                    "_id": "patient-1",
                    "name": "Recently Added",
                    "hospital_name": "Other Hospital",
                    "bed_type": "general",
                    "bed no": "HMS-OTHER-HOSPITAL-G-003",
                    "added_by": "admin@example.com",
                    "aadhaar": "12345-1234567-1",
                }) as find_patient, \
                patch("modules.admin.doctors_collection.count_documents", return_value=0):
            response = client.get("/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Patient Just Added", response.data)
        self.assertIn(b"Recently Added", response.data)
        self.assertIn(b"Other Hospital", response.data)
        self.assertIn(b"HMS-OTHER-HOSPITAL-G-003", response.data)
        self.assertNotIn(b"12345-1234567-1", response.data)
        find_patient.assert_called_once_with({"_id": "patient-1"})

    def test_admin_settings_update_uses_shared_oracle_update_handler(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Test Hospital")

        with patch("modules.admin.hospital_data_collection.find_one") as find_one, \
                patch("modules.admin.hospital_data_collection.update_one") as update:
            find_one.return_value = {
                "hospital_id": "test-hospital",
                "hospital_name": "Test Hospital",
                "number_of_general_beds": 10,
                "occupied_general": 2,
            }
            update.return_value.modified_count = 1
            response = client.post(
                "/admin_settings",
                json={
                    "hospital_id": "test-hospital",
                    "number_of_general_beds": "12",
                },
            )

        self.assertEqual(response.status_code, 200)
        update.assert_called_once_with(
            {"hospital_id": "test-hospital"},
            {"$set": {"number_of_general_beds": 12}},
        )

    def test_admin_cannot_update_another_hospital(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="admin@example.com", role="admin", hospital_name="Own Hospital")

        with patch("modules.admin.hospital_data_collection.find_one") as find_one, \
                patch("modules.admin.hospital_data_collection.update_one") as update:
            find_one.return_value = {
                "hospital_id": "other-hospital",
                "hospital_name": "Other Hospital",
            }
            response = client.post(
                "/update_hospital_data",
                json={"hospital_id": "other-hospital", "city": "Karachi"},
            )

        self.assertEqual(response.status_code, 403)
        update.assert_not_called()

    def test_doctor_feedback_post_persists_hospital_and_redirects(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(
                username="ahad",
                role="doctor",
                hospital_name="Shamsi Hospital",
            )

        with patch("modules.doctor.feedback_collection.insert_one") as insert:
            response = client.post(
                "/doctor_feedback",
                data={
                    "uname": "Test",
                    "email": "test@example.com",
                    "phone": "5550100",
                    "satisfy": "yes",
                    "msg": "Test feedback",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/doctor_feedback")
        payload = insert.call_args.args[0]
        self.assertEqual(payload["hospital_name"], "Shamsi Hospital")
        self.assertEqual(payload["satisfied"], "Yes")

    def test_superadmin_feedback_resolution_is_saved_without_smtp(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="superadmin", role="superadmin")

        with patch.dict("os.environ", {"SMTP_EMAIL": "", "SMTP_APP_PASSWORD": ""}), \
                patch("modules.superadmin.feedback_collection.find_one") as find_one, \
                patch("modules.superadmin.feedback_collection.update_one") as update:
            find_one.return_value = {"_id": "feedback-1", "email": "user@example.com"}
            response = client.post(
                "/superadmin/feedback",
                data={
                    "feedback_id": "feedback-1",
                    "resolution_message": "We resolved the reported issue.",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"email was not sent because SMTP is not configured", response.data)
        update.assert_called_once_with(
            {"_id": "feedback-1"},
            {"$set": {
                "solved": "Yes",
                "resolution_message": "We resolved the reported issue.",
            }},
        )

    def test_superadmin_feedback_page_renders_feedback_id_for_resolution(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="superadmin", role="superadmin")

        with patch("modules.superadmin.feedback_collection.find") as find:
            find.return_value = [{
                "_id": "feedback-1",
                "name": "Test user",
                "hospital_name": "Test Hospital",
                "email": "user@example.com",
                "phone": "5550100",
                "satisfied": "Yes",
                "issue": "Test issue",
                "solved": "No",
            }]
            response = client.get("/superadmin/feedback")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-feedback-id="feedback-1"', response.data)

    def test_superadmin_feedback_resolution_sends_email_when_smtp_is_configured(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(username="superadmin", role="superadmin")

        smtp_context = MagicMock()
        smtp_server = smtp_context.__enter__.return_value
        with patch.dict("os.environ", {
            "SMTP_EMAIL": "hospital@example.com",
            "SMTP_APP_PASSWORD": "test-password",
        }), patch("modules.superadmin.feedback_collection.find_one") as find_one, \
                patch("modules.superadmin.feedback_collection.update_one"), \
                patch("modules.superadmin.smtplib.SMTP", return_value=smtp_context) as smtp:
            find_one.return_value = {"_id": "feedback-1", "email": "user@example.com"}
            response = client.post(
                "/superadmin/feedback",
                data={
                    "feedback_id": "feedback-1",
                    "resolution_message": "We resolved the reported issue.",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Resolution saved and email sent.", response.data)
        smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=10)
        smtp_server.send_message.assert_called_once()


if __name__ == "__main__":
    unittest.main()
