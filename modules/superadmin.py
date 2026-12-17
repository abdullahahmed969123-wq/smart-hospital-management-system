from flask import request,session,redirect,flash,render_template,Blueprint,jsonify,current_app
from modules.db import superadmin_collection,hospital_data_collection,doctors_collection,patients_collection,admin_collection,feedback_collection
from modules.login_required import login_required
from flask_bcrypt import Bcrypt
from email.message import EmailMessage
import smtplib
import os


bcrypt = Bcrypt()
superadmin_blueprint = Blueprint('superadmin_blueprint',__name__)
@superadmin_blueprint.route("/superadmin_login", methods=['GET', 'POST'])
def superadmin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        account = superadmin_collection.find_one({"username": username})
        password_hash = account.get("password") if account else None
        if password_hash and bcrypt.check_password_hash(password_hash, password):
            session['username'] = username
            session['role'] = 'superadmin'
            return redirect('/superadmin')
        else:
            flash('Access Denied', 'error')
            return redirect('/superadmin_login')

    return render_template("Super_Admin_login.html")

@superadmin_blueprint.route('/superadmin/', methods=['GET', 'POST'])
@login_required('superadmin')
def superadmin():
    no_of_hospital = len(hospital_data_collection.distinct("hospital_name"))
    total_doctor = len(doctors_collection.distinct("username"))
    active_patient = len(patients_collection.distinct("name"))

    totals = hospital_data_collection.aggregate([
        {
            "$group": {
                "_id": None,
                "total_beds": {"$sum": "$number_of_general_beds"},
                "total_occupied_beds": {"$sum": "$occupied_general"},
                "total_icu_beds": {"$sum": "$number_of_icu_beds"},
                "total_occupied_icu_beds": {"$sum": "$occupied_icu"},
                "total_ventilators": {"$sum": "$number_of_ventilators"},
                "total_occupied_ventilators": {"$sum": "$occupied_ventilator"},
                "total_nurse": {"$sum": "$total_number_of_nurses"},
                "total_adminstaff": {"$sum": "$administrative_staff_count"},
            }
        }
    ]).next()

    total_beds = totals.get('total_beds', 0)
    available_beds = total_beds - totals.get('total_occupied_beds', 0)

    total_icu_beds = totals.get('total_icu_beds', 0)
    available_icu_beds = total_icu_beds - totals.get(
        'total_occupied_icu_beds', 0)
    total_ventilators = totals.get('total_ventilators', 0)
    available_ventilators = total_ventilators - totals.get(
        'total_occupied_ventilators', 0)
    total_nurse = totals.get('total_nurse', 0)
    total_adminstaff = totals.get('total_adminstaff', 0)

    return render_template('super_admin_dash.html',
                           no_hospital=no_of_hospital,
                           doctor=total_doctor,
                           patient=active_patient,
                           total_beds=total_beds,
                           available_beds=available_beds,
                           total_icu_beds=total_icu_beds,
                           available_icu_beds=available_icu_beds,
                           total_ventilators=total_ventilators,
                           available_ventilators=available_ventilators,
                           total_adminstaff=total_adminstaff, total_nurse=total_nurse)



@superadmin_blueprint.route('/superadmin/addHospital', methods=['GET', 'POST'])
@login_required('superadmin')
def add_hospital():
    if request.method == 'POST':
        hospital_name = request.form.get('hospitalName', '').strip()
        hospital_mail = request.form.get('hospitalmail', '').strip().lower()
        raw_password = request.form.get('hospitalpass', '')
        if not hospital_name or not hospital_mail or len(raw_password) < 8:
            flash('Enter a hospital name, a valid email address, and a password of at least 8 characters.', 'error')
            return redirect('/superadmin/addHospital')

        existing_hospital = admin_collection.find_one(
            {'hospital_name': hospital_name})
        existing_hospital_email = admin_collection.find_one(
            {'hospital_mail': hospital_mail})

        if existing_hospital:
            flash('An admin account already exists for this hospital.', 'error')
            return redirect('/superadmin/addHospital')

        if existing_hospital_email:
            flash('This email is already in use.', 'error')
            return redirect('/superadmin/addHospital')

        smtp_email = os.environ.get("SMTP_EMAIL")
        smtp_password = os.environ.get("SMTP_APP_PASSWORD")
        hospitalData = {
            "hospital_name": hospital_name,
            "hospital_mail": hospital_mail,
            "hospital_password": bcrypt.generate_password_hash(raw_password).decode('utf-8')
        }
        admin_collection.insert_one(hospitalData)

        if smtp_email and smtp_password:
            message = EmailMessage()
            message["Subject"] = "Hospital administrator account created"
            message["From"] = smtp_email
            message["To"] = hospital_mail
            message.set_content(
                "A hospital administrator account has been created for {}. "
                "Contact the account creator to receive your password securely."
                .format(hospital_name)
            )
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as connection:
                    connection.starttls()
                    connection.login(user=smtp_email, password=smtp_password)
                    connection.send_message(message)
            except (smtplib.SMTPException, OSError, ValueError):
                current_app.logger.exception("Failed to send hospital account notification")
                flash('Account created, but the notification email could not be sent.', 'warning')
            else:
                flash('Hospital admin account created. The notification email was sent.', 'success')
        else:
            flash('Hospital admin account created. SMTP is not configured, so no email was sent.', 'success')
        return redirect('/superadmin/addHospital')
    return render_template('super_add_hospital.html')


@superadmin_blueprint.route('/superadmin/checkHospitalStatus', methods=['GET', 'POST'])
@login_required('superadmin')
def check_hospital():
    if request.method == 'POST':
        hospital_name = request.form.get('hname')

        if not hospital_name:
            return "Hospital name is missing", 400  # Bad Request

        data = hospital_data_collection.find_one(
            {'hospital_name': hospital_name})

        if data:
            no_doc = doctors_collection.count_documents(
                {"hospital_name": hospital_name})
            return render_template('superadmin_hospital_status.html', data=data, no_doc=no_doc)
        else:
            return "No hospital found"
    hospital_names = hospital_data_collection.distinct("hospital_name")
    return render_template('super_admin_check_hospital.html', hospitals=hospital_names)

@superadmin_blueprint.route('/superadmin/feedback', methods=['GET', 'POST'])
@login_required('superadmin')
def feedback():
    if request.method == 'POST':
        feedback_id = request.form.get('feedback_id', '').strip()
        resolution_message = request.form.get('resolution_message', '').strip()
        if not feedback_id or not resolution_message:
            return jsonify(error="Feedback and a resolution message are required."), 400

        feedback_record = feedback_collection.find_one({'_id': feedback_id})
        if not feedback_record:
            return jsonify(error="Feedback not found."), 404

        feedback_collection.update_one(
            {'_id': feedback_id},
            {'$set': {'solved': 'Yes', 'resolution_message': resolution_message}},
        )

        smtp_email = os.environ.get("SMTP_EMAIL")
        smtp_password = os.environ.get("SMTP_APP_PASSWORD")
        recipient = feedback_record.get('email')
        if not smtp_email or not smtp_password:
            return jsonify(
                message="Resolution saved, but email was not sent because SMTP is not configured."
            )
        if not recipient:
            return jsonify(
                message="Resolution saved, but this feedback has no email address."
            )

        email = EmailMessage()
        email["Subject"] = "Your hospital feedback has been resolved"
        email["From"] = smtp_email
        email["To"] = recipient
        email.set_content(resolution_message)

        try:
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as server:
                server.starttls()
                server.login(smtp_email, smtp_password)
                server.send_message(email)
        except (smtplib.SMTPException, OSError, ValueError):
            current_app.logger.exception("Failed to send feedback resolution email")
            return jsonify(
                message="Resolution saved, but email delivery failed."
            ), 502

        return jsonify(message="Resolution saved and email sent.")

    feedbacks = feedback_collection.find()
    return render_template('Admin_feedback.html', feedbacks=feedbacks)