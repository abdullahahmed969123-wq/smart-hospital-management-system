from flask import Blueprint, jsonify,request,session,redirect,render_template,url_for,flash,send_file
from datetime import date, datetime, timedelta
import re

from reportlab.lib.pagesizes import A4 # type: ignore
from reportlab.lib.styles import getSampleStyleSheet # type: ignore
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image # type: ignore
import qrcode #type:ignore
import io
from flask_bcrypt import Bcrypt
from modules.login_required import login_required
from modules.db import contact_collection,admin_collection,doctors_collection,appointment_collection,hospital_data_collection,hospital_discharge_collection,inventory_collection,patients_collection,superadmin_collection,stock_collection,feedback_collection
from flask import Flask, render_template, request, send_file, session
import io
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas


admin_blueprint = Blueprint('admin_blueprint',__name__)
bcrypt = Bcrypt()

_HOSPITAL_UPDATE_FIELDS = frozenset({
    "address", "contact_number", "emergency_contact_number",
    "email_address", "website_url", "address_line1", "city", "state", "postal_code",
    "number_of_general_beds", "occupied_general",
    "number_of_icu_beds", "occupied_icu", "number_of_ventilators",
    "occupied_ventilator", "emergency_department", "specialization",
    "hospital_operating_hours", "visiting_hours", "pharmacy_on_site",
    "total_doctors", "total_number_of_nurses", "administrative_staff_count",
    "inventory_distributors", "ambulance_services", "blood_bank",
    "diagnostic_services",
})
_HOSPITAL_NUMERIC_FIELDS = frozenset({
    "number_of_general_beds", "occupied_general", "number_of_icu_beds",
    "occupied_icu", "number_of_ventilators", "occupied_ventilator",
    "total_doctors", "total_number_of_nurses", "administrative_staff_count",
    "inventory_distributors",
})
_PATIENT_CAPACITY_FIELDS = {
    "general": (
        "number_of_general_beds", "occupied_general",
        "number_of_beds", "general_beds_occupied",
    ),
    "icu": (
        "number_of_icu_beds", "occupied_icu",
        "icu_beds", "icu_beds_occupied",
    ),
    "ventilator": (
        "number_of_ventilators", "occupied_ventilator",
        "ventilators", "ventilators_occupied",
    ),
}
_PATIENT_BED_PREFIXES = {
    "general": "G",
    "icu": "I",
    "ventilator": "V",
}


def _next_bed_number(hospital, bed_type, total, occupied):
    hospital_code = re.sub(
        r"[^A-Z0-9]+", "-", str(hospital.get("hospital_id", "")).upper()
    ).strip("-")
    if not hospital_code:
        return None

    for sequence in range(occupied + 1, total + 1):
        bed_number = "{}-{}-{:03d}".format(
            hospital_code, _PATIENT_BED_PREFIXES[bed_type], sequence
        )
        if not patients_collection.find_one({
            "hospital_name": hospital["hospital_name"],
            "bed no": bed_number,
        }):
            return bed_number
    return None


def _update_hospital_record(payload):
    role = session.get('role')
    if role not in ('admin', 'superadmin'):
        return jsonify(error="Sign in with an authorized account."), 401
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400

    hospital_id = str(payload.get('hospital_id', '')).strip()
    if not hospital_id:
        return jsonify(error="Hospital ID is required."), 400

    hospital = hospital_data_collection.find_one({'hospital_id': hospital_id})
    if not hospital:
        return jsonify(error="Hospital not found."), 404
    if role == 'admin' and hospital.get('hospital_name') != session.get('hospital_name'):
        return jsonify(error="You can only update your own hospital."), 403

    unknown_fields = set(payload) - _HOSPITAL_UPDATE_FIELDS - {'hospital_id'}
    if unknown_fields:
        return jsonify(error="Unsupported hospital fields were provided."), 400
    updated_data = {
        field: value
        for field, value in payload.items()
        if field in _HOSPITAL_UPDATE_FIELDS
    }
    if not updated_data:
        return jsonify(error="No hospital fields were provided to update."), 400

    for field in _HOSPITAL_NUMERIC_FIELDS.intersection(updated_data):
        try:
            updated_data[field] = int(updated_data[field])
        except (TypeError, ValueError):
            return jsonify(error="{} must be a whole number.".format(field)), 400
        if updated_data[field] < 0:
            return jsonify(error="{} cannot be negative.".format(field)), 400

    capacities = (
        ("number_of_general_beds", "occupied_general", "number_of_beds", "general_beds_occupied"),
        ("number_of_icu_beds", "occupied_icu", "icu_beds", "icu_beds_occupied"),
        ("number_of_ventilators", "occupied_ventilator", "ventilators", "ventilators_occupied"),
    )
    for total_field, occupied_field, legacy_total, legacy_occupied in capacities:
        total = updated_data.get(
            total_field, hospital.get(total_field, hospital.get(legacy_total, 0))
        ) or 0
        occupied = updated_data.get(
            occupied_field, hospital.get(occupied_field, hospital.get(legacy_occupied, 0))
        ) or 0
        if occupied > total:
            return jsonify(error="Occupied capacity cannot exceed total capacity."), 400

    result = hospital_data_collection.update_one(
        {'hospital_id': hospital_id},
        {'$set': updated_data},
    )
    return jsonify(success=True, modified=bool(result.modified_count))


@admin_blueprint.route('/admin/', methods=['GET', 'POST'])
# @token_required('admin')
@login_required('admin')
def admin():
    hospital_name = session.get('hospital_name')
    total_appointment = appointment_collection.count_documents(
        {"hospital_name": hospital_name})
    data = hospital_data_collection.find_one({'hospital_name': hospital_name})
    if data:
        g_beds = int(data.get('number_of_general_beds', data.get('number_of_beds', 0)) or 0)
        occupied_general = int(data.get('occupied_general', data.get('general_beds_occupied', 0)) or 0)
        icu_beds = int(data.get('number_of_icu_beds', data.get('icu_beds', 0)) or 0)
        occupied_icu = int(data.get('occupied_icu', data.get('icu_beds_occupied', 0)) or 0)
        v_beds = int(data.get('number_of_ventilators', data.get('ventilators', 0)) or 0)
        occupied_ventilator = int(data.get('occupied_ventilator', data.get('ventilators_occupied', 0)) or 0)
        vacent_general = g_beds - occupied_general
        vacent_icu = icu_beds - occupied_icu
        vacent_ventilator = v_beds - occupied_ventilator
        total_patient = patients_collection.count_documents(
            {'hospital_name': hospital_name})
        total_doc = doctors_collection.count_documents(
            {"hospital_name": hospital_name})
        nurses = data.get('total_number_of_nurses', data.get('total_nurses', 0))
        staff = data.get('administrative_staff_count', data.get('administrative_staff', 0))
        recently_added_patient = None
        last_added_patient_id = session.get('last_added_patient_id')
        if last_added_patient_id:
            last_added_patient = patients_collection.find_one(
                {"_id": last_added_patient_id}
            )
            if (
                last_added_patient
                and last_added_patient.get("added_by") == session.get("username")
            ):
                recently_added_patient = {
                    "name": last_added_patient.get("name"),
                    "hospital_name": last_added_patient.get("hospital_name"),
                    "bed_type": last_added_patient.get("bed_type"),
                    "bed_number": last_added_patient.get("bed no"),
                }
            else:
                session.pop("last_added_patient_id", None)

        return render_template('admin_dashboard.html', count=total_appointment, general_total=g_beds, icu_total=icu_beds, vantilator_total=v_beds, patient=total_patient, doc=total_doc,
                               vacent_general=vacent_general, vacent_icu=vacent_icu, vacent_ventilator=vacent_ventilator, hospital_name=hospital_name, nurses=nurses, staff=staff,
                               demo_metrics=bool(data.get('demo_metrics')),
                               recently_added_patient=recently_added_patient)
    else:
        return redirect('/admin/add_detail')

@admin_blueprint.route('/add_patient',methods=['GET','POST'])
@login_required('admin')
def add_patient():
    if request.method == 'POST':
        name = request.form.get('Name', '').strip()
        dob = request.form.get('dob', '')
        gender = request.form.get('gender', '')
        address = request.form.get('address', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        national_id = request.form.get(
            'national_id', request.form.get('aadhaar', '')
        ).strip()
        selected_hospital_id = request.form.get('hospital_id', '').strip()
        bed_type = request.form.get('bedtype', '')
        if not re.fullmatch(r"[0-9]{5}-[0-9]{7}-[0-9]", national_id):
            flash('Enter a National ID in 12345-1234567-1 format.', 'error')
            return redirect(url_for(
                'admin_blueprint.add_patient',
                hospital_id=selected_hospital_id,
            ))
        if bed_type not in _PATIENT_CAPACITY_FIELDS:
            flash('Select a valid bed type.', 'error')
            return redirect(url_for(
                'admin_blueprint.add_patient',
                hospital_id=selected_hospital_id,
            ))

        hospital = hospital_data_collection.find_one(
            {'hospital_id': selected_hospital_id}
        )
        if not hospital:
            flash('Select a valid hospital.', 'error')
            return redirect(url_for('admin_blueprint.add_patient'))

        hospital_name_patient = hospital.get('hospital_name')
        total_field, occupied_field, legacy_total, legacy_occupied = (
            _PATIENT_CAPACITY_FIELDS[bed_type]
        )
        total = int(hospital.get(total_field, hospital.get(legacy_total, 0)) or 0)
        occupied = int(hospital.get(occupied_field, hospital.get(legacy_occupied, 0)) or 0)
        if total <= 0 or occupied >= total:
            flash('No beds of the selected type are currently available.', 'error')
            return redirect(url_for(
                'admin_blueprint.add_patient',
                hospital_id=selected_hospital_id,
            ))

        bed_number = _next_bed_number(hospital, bed_type, total, occupied)
        if not bed_number:
            flash('A bed number could not be assigned for this hospital.', 'error')
            return redirect(url_for(
                'admin_blueprint.add_patient',
                hospital_id=selected_hospital_id,
            ))

        data = {
            'name': name,
            'dob': dob,
            'gender': gender,
            'address': address,
            'phone': phone,
            'email': email,
            'aadhaar': national_id,
            'bed_type': bed_type,
            'bed no': bed_number,
            'hospital_id': selected_hospital_id,
            'hospital_name': hospital_name_patient,
            'added_by': session.get('username'),
        }
        inserted = patients_collection.insert_one(data)
        session['last_added_patient_id'] = str(inserted.inserted_id)

        increment_fields = {occupied_field: 1}
        if legacy_occupied != occupied_field:
            increment_fields[legacy_occupied] = 1
        hospital_data_collection.update_one(
            {'hospital_id': selected_hospital_id},
            {'$inc': increment_fields}
        )
        return redirect(url_for('admin_blueprint.admin'))

    hospitals = [
        {
            "hospital_id": hospital.get("hospital_id"),
            "hospital_name": hospital.get("hospital_name"),
        }
        for hospital in hospital_data_collection.find({})
        if hospital.get("hospital_id") and hospital.get("hospital_name")
    ]
    default_hospital_id = next(
        (
            hospital["hospital_id"]
            for hospital in hospitals
            if hospital["hospital_name"] == session.get("hospital_name")
        ),
        "",
    )
    selected_hospital_id = request.args.get(
        "hospital_id", default_hospital_id
    )
    return render_template(
        'add patient.html',
        hospitals=hospitals,
        selected_hospital_id=selected_hospital_id,
    )


@admin_blueprint.route('/admin/patient_details', methods=['GET', 'POST'])
@login_required('admin')
def patient_details():
    patients = patients_collection.find(
        {'hospital_name': session.get('hospital_name')})
    return render_template('manage_patient.html', patients=patients)


@admin_blueprint.route("/admin/contact-us")
@login_required('admin')
def admin_contact_us():
    contacts = contact_collection.find()
    return render_template("manage_appointment.html", contacts=contacts)


@admin_blueprint.route('/admin/confirmation')
@login_required('admin')
def confirmation():
    return render_template('success_admin.html')


@admin_blueprint.route('/admin/manage_appointment', methods=['GET', 'POST'])
@login_required('admin')
def manage():
    hospital_name = session.get('hospital_name')
    appointments = appointment_collection.find(
        {"hospital_name": hospital_name})
    return render_template('manage_appointment.html', appointments=appointments)


@admin_blueprint.route('/admin_login', methods=["GET", "POST"])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        pa = request.form.get('password', '')
        admin = admin_collection.find_one({'hospital_mail': username})
        if admin:
            password_hash = admin.get('hospital_password') or admin.get('password')
            if password_hash and bcrypt.check_password_hash(password_hash, pa):
                session['username'] = username
                session['role'] = 'admin'
                session['hospital_name'] = admin.get("hospital_name")
                return redirect('/admin')

        flash('Invalid hospital email or password.', 'error')
        return redirect('/admin_login')
    return render_template("login_admin.html")


# @admin.route("/admin/contact-us")
# @login_required('admin')
# def admin_contact_us():
#     contacts = contact_collection.find()
#     return render_template("manage_appointment.html", contacts=contacts)


@admin_blueprint.route('/admin/add_detail', methods=['GET', 'POST'])
@login_required('admin')
def add_details():
    if request.method == 'POST':
        name = session.get('hospital_name') or request.form.get('hospitalName', '').strip()
        ID = request.form.get('hospitalID', '').strip()
        if not ID:
            ID = "HOSP-" + name.strip().upper().replace(" ", "-")
        address1 = request.form['addressLine1']
        city = request.form['city']
        state = request.form['stateProvince']
        postal_code = request.form['postalCode']
        contact_number = request.form['contactNumber']
        emergency = request.form['emergencyContactNumber']
        email = request.form['emailAddress']
        website = request.form['websiteURL']
        no_beds = int(request.form['numberOfBeds'])
        occupied_beds = int(request.form['Beds_occupied'])
        no_icu = int(request.form['numberOfICUBeds'])
        occupied_icu = int(request.form['icu_occupied'])
        no_ventilator = int(request.form['numberOfVentilators'])
        occupied_ventilator = int(request.form['ventilator_occupied'])
        emergency_dept = request.form['emergencyDepartment']
        spetialisation = request.form.getlist('specialization[]')
        operating_hour = request.form['hospitalOperatingHours']
        visiting_hour = request.form['visitingHours']
        pharmacy_onsite = request.form['pharmacyOnSite']
        no_nurse = int(request.form['totalNumberOfNurses'])
        no_admin_staff = int(request.form['administrativeStaffCount'])
        ambulance = request.form['ambulanceServices']
        bload_bank = request.form['bloodBank']
        diagonis_services = request.form['diagnosticServices']

        data = {
            "hospital_name": name,
            "hospital_id": ID,
            "address_line1": address1,
            "city": city,
            "state": state,
            "postal_code": postal_code,
            "contact_number": contact_number,
            "emergency_contact_number": emergency,
            "email_address": email,
            "website_url": website,
            "number_of_general_beds": no_beds,
            "occupied_general": occupied_beds,
            "number_of_icu_beds": no_icu,
            "occupied_icu": occupied_icu,
            "number_of_ventilators": no_ventilator,
            "occupied_ventilator": occupied_ventilator,
            "emergency_department": emergency_dept,
            "specialization": spetialisation,
            "hospital_operating_hours": operating_hour,
            "visiting_hours": visiting_hour,
            "pharmacy_on_site": pharmacy_onsite,
            "total_number_of_nurses": no_nurse,
            "administrative_staff_count": no_admin_staff,
            "ambulance_services": ambulance,
            "blood_bank": bload_bank,
            "diagnostic_services": diagonis_services}

    # Insert the data into the hospital collection
        hospital_data_collection.insert_one(data)
        return redirect('/admin') 
    return render_template(
        'hospital_details.html',
        hospital_name=session.get('hospital_name'),
    )


@admin_blueprint.route('/add_doc', methods=['POST', 'GET'])
# @token_required('admin')
@login_required('admin')
def doctor_register():
    if request.method == 'POST':
        name = request.form['doctor_name']
        specialization = request.form['specialization']
        qualification = request.form['qualification']
        email = request.form['email']
        username = request.form['username']
        password = request.form['password']
        hash_password = bcrypt.generate_password_hash(password).decode('utf-8')
        phone = request.form['phone']
        aadhar = request.form['aadhaar']
        # Doctor and hospital relation
        session['doctor_name'] = name
        admin_email = session['username']
        hospital_data = admin_collection.find_one(
            {"hospital_mail": admin_email})
        hospital_name_doctor = hospital_data.get("hospital_name")
        session['hospital_name'] = hospital_name_doctor

        # print(hospital_name_patient)
        doctor_data = {
            'name': name,
            'specialization': specialization,
            'qualification': qualification,
            'email': email,
            'username': username,
            'password': hash_password,
            'phone': phone,
            'aadhar': aadhar,
            "hospital_name": hospital_name_doctor
        }
        if doctors_collection.find_one({'username': username}) or doctors_collection.find_one({'email': email}):
            flash('A doctor with that username or email already exists.', 'error')
            return redirect('/add_doc')
        else:
            doctors_collection.insert_one(doctor_data)
            flash('Doctor added successfully.', 'success')
            return redirect('/admin')
        # return render_template('add doc.html')
    return render_template('add doc.html')


@admin_blueprint.route('/admin/inv_admin', methods=['GET', 'POST'])
@login_required('admin')
def inv_details():
    return render_template('inv_admin.html')


@admin_blueprint.route('/admin/inv_med_order', methods=['GET', 'POST'])
@login_required('admin')
def inv_med():
    if request.method == 'POST':
        medicine_name = request.form.get('medicine-name')
        medicine_composition = request.form.get('medicine-composition')
        medicine_quantity = request.form.get('medicine-quantity')
        order_comment = request.form.get('order-comment')
        hospital_name = session.get('hospital_name')
        # Create the inventory order document.
        order_data = {
            "medicine_name": medicine_name,
            "medicine_composition": medicine_composition,
            "medicine_quantity": int(medicine_quantity),  # Convert to integer
            "order_comment": order_comment,
            "hospital_name": hospital_name
        }

        # Insert the document into the inventory collection
        inventory_collection.insert_one(order_data)

    # return "Order submitted successfully!"
    return render_template('inv_med_order.html')

@admin_blueprint.route('/admin/inv_order_status', methods=['GET', 'POST'])
@login_required('admin')
def order_status():
    # data=
    datas = inventory_collection.find(
        {'hospital_name': session.get('hospital_name')})

    return render_template('inv_order_status.html', datas=datas)


@admin_blueprint.route('/admin/inv_stock_product', methods=['GET', 'POST'])
@login_required('admin')
def stock_details():
    return render_template('inv_stock_product.html')


@admin_blueprint.route('/admin/discharge', methods=['POST', 'GET'])
@login_required('admin')
def submit_discharge():
    if request.method == 'POST':
        # Extract form data
        patient_data = {
            'Patient ID': request.form.get('patient_id'),
            'Patient Name': request.form.get('patient_name'),
            'Admission Date': request.form.get('admission_date'),
            'Discharge Date': request.form.get('discharge_date'),
            'Diagnosis': request.form.get('diagnosis'),
            'Treatment': request.form.get('treatment'),
            'Doctor Name': request.form.get('doctor_name'),
            'Discharge Summary': request.form.get('discharge_summary'),
            'Follow-Up Instructions': request.form.get('follow_up_instructions'),
            'Medications': request.form.get('medications'),
            'Contact Info': request.form.get('contact_info'),
            'Gender': request.form.get('gender'),
            'Address': request.form.get('address'),
            'Bed Type': request.form.get('bedtype')
        }

        hospital_name_patient = session.get('hospital_name', 'City Hospital')

        # Save the discharged patient record.
        hospital_discharge_collection.insert_one(patient_data)
        hospital_data_collection.update_one(
            {'hospital_name': hospital_name_patient},
            {'$inc': {f'occupied_{patient_data["Bed Type"]}': -1}}
        )

        # Generate PDF
        pdf_buffer = io.BytesIO()
        doc = SimpleDocTemplate(pdf_buffer, pagesize=A4)
        styles = getSampleStyleSheet()

        elements = []

        # Add Background Image (Optional: Replace with your hospital logo or theme)
        # Provide a valid path if using a real background image
        background_image_path = "hospital_bg.jpg"

        # Title Section
        elements.append(
            Paragraph(f"<b>{hospital_name_patient}</b>", styles['Title']))
        elements.append(Spacer(1, 12))
        elements.append(
            Paragraph(" <b>Patient Discharge Summary</b>", styles['Heading2']))
        elements.append(Spacer(1, 12))

        # Patient Details Table
        table_data = [[Paragraph(f"<b>{key}</b>", styles['Normal']), Paragraph(str(value), styles['Normal'])]
                      for key, value in patient_data.items()]

        table = Table(table_data, colWidths=[180, 300])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 12))

        # Important Health & Recovery Tips
        elements.append(
            Paragraph("<b> Health & Wellness Tips for Recovery:</b>", styles['Heading3']))
        health_tips = [
            " Drink Plenty of Water – Stay hydrated to help your body recover faster.",
            " Take a Bath Daily – Maintain good hygiene to prevent infections. ",
            " Eat an Apple Every Day – 'An apple a day keeps the doctor away!' ",
            " Consume a Balanced Diet – Include proteins, vitamins, and minerals.",
            " Avoid Junk Food – Say NO to excessive sugar, salt, and oily foods. ",
            " Take Your Medicines on Time – Follow the prescribed dosage carefully.",
            " Get Enough Rest & Sleep – Allow your body to heal and regain energy. ",
            " Avoid Smoking & Alcohol – These slow down recovery and harm your health. ",
            " Do Light Exercise – Gentle movements help in faster recovery. ",
            " Keep Your Surroundings Clean – Prevent infections and maintain hygiene.",
            " Regularly Change Wound Dressings – If applicable, as per doctor’s advice.",
            " Follow Your Doctor’s Instructions – Always stick to medical advice.",
            " Keep Emergency Contacts Handy – Save the hospital and doctor’s numbers.",
            " Wash Hands Frequently – Avoid germs and stay safe. ",
            " Monitor Your Symptoms – Report any unusual pain, fever, or discomfort. ",
            " Attend All Follow-Up Appointments – Ensure complete recovery. ",
            " Stay Positive & Stress-Free – Mental health is just as important. ",
        ]

        for tip in health_tips:
            elements.append(Paragraph(tip, styles['Normal']))

        elements.append(Spacer(1, 12))

        # Generate QR Code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr_data = "\n".join(
            [f"{key}: {value}" for key, value in patient_data.items()])
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill='black', back_color='white')
        qr_buffer = io.BytesIO()
        img.save(qr_buffer, 'PNG')
        qr_buffer.seek(0)

        # Add QR Code to PDF
        elements.append(
            Paragraph("<b> Scan QR for Full Details:</b>", styles['Heading3']))
        elements.append(Spacer(1, 6))
        elements.append(Image(qr_buffer, width=100, height=100))

        elements.append(Spacer(1, 12))

        # Footer Section
        elements.append(Paragraph(
            "Thank you for choosing our hospital. Wishing you a speedy recovery! ", styles['Italic']))
        elements.append(Spacer(1, 6))
        elements.append(
            Paragraph(" Hospital Address: 123, Main Street, City XYZ", styles['Normal']))
        elements.append(
            Paragraph(" Emergency Helpline: +91-9999999999", styles['Normal']))

        doc.build(elements)

        pdf_buffer.seek(0)

        return send_file(pdf_buffer, as_attachment=True, download_name='Patient_Discharge_Summary.pdf', mimetype='application/pdf')

    return render_template('Patient_discharge.html')

@admin_blueprint.route('/admin_feedback',methods=['POST','GET'])
@login_required('admin')
def admin_feedback():
    if request.method == 'POST':
        satisfaction = request.form['satisfy']
        feedback_collection.insert_one({
            'name': request.form['uname'],
            'email': request.form['email'],
            'phone': request.form['phone'],
            'service': satisfaction,
            'satisfied': 'Yes' if satisfaction.lower() == 'yes' else 'No',
            'issue': request.form['msg'],
            'hospital_name': session.get('hospital_name'),
            'solved': 'No',
        })
        flash('Feedback submitted successfully.', 'success')
        return redirect('/admin_feedback')
    return render_template('feedback.html')

@admin_blueprint.route('/admin_appointment',methods=['POST','GET'])
@login_required('admin')
def appointment():
    hospital_name = session.get('hospital_name')
    if not hospital_name:
        return redirect('/admin/add_detail')

    if request.method == 'POST':
        appointment_date = request.form.get('dat', '').strip()
        try:
            parsed_date = datetime.strptime(appointment_date, '%Y-%m-%d').date()
        except ValueError:
            flash('Choose a valid appointment date.', 'error')
            return redirect('/admin_appointment')
        if parsed_date < date.today():
            flash('Appointment date cannot be in the past.', 'error')
            return redirect('/admin_appointment')

        time_slot = request.form.get('time_slot', '').strip()
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        speciality = request.form.get('diseaseInput', '').strip()
        if not all((time_slot, name, phone, speciality)):
            flash('Complete all required appointment fields.', 'error')
            return redirect('/admin_appointment')

        queue_number = appointment_collection.count_documents(
            {'hospital_name': hospital_name}
        ) + 1
        appointment_collection.insert_one({
            'name': name,
            'username': session.get('username', ''),
            'number': phone,
            'email': request.form.get('email', '').strip(),
            'address': request.form.get('Address', '').strip(),
            'appointment_date': appointment_date,
            'time_slot': time_slot,
            'speciality': speciality,
            'disease_description': request.form.get('diseaseDescription', '').strip(),
            'hospital_name': hospital_name,
            'queue_number': queue_number,
            'appointed_doc': 'Not assigned',
        })
        flash('Appointment booked successfully.', 'success')
        return redirect('/admin/manage_appointment')

    hospital = hospital_data_collection.find_one({'hospital_name': hospital_name}) or {}
    specializations = hospital.get('specialization') or hospital.get('specializations') or []
    if isinstance(specializations, str):
        specializations = [item.strip() for item in specializations.split(',') if item.strip()]
    if not specializations:
        specializations = ['General Medicine', 'Emergency Medicine']
    return render_template(
        'add appointment.html',
        hospital_name=hospital_name,
        specializations=specializations,
        today=date.today().isoformat(),
        mx_date=(date.today() + timedelta(days=30)).isoformat(),
    )

@admin_blueprint.route('/admin_settings',methods=['POST','GET'])
@login_required('admin')
def admin_settings():
    hospital_name = session.get('hospital_name')
    if request.method == 'POST':
        return _update_hospital_record(request.get_json(silent=True))

    data = hospital_data_collection.find_one({'hospital_name': hospital_name})
    if not data:
        return redirect('/admin/add_detail')
    no_doc = doctors_collection.count_documents({'hospital_name': hospital_name})
    return render_template('superadmin_hospital_status.html', data=data, no_doc=no_doc)


@admin_blueprint.route('/update_hospital', methods=['POST'])
@login_required('admin')
def update_hospital():
    payload = {
        "hospital_id": request.form.get('hospitalID', ''),
        "address": request.form.get('address', ''),
        "contact_number": request.form.get('contact_number', ''),
        "emergency_contact_number": request.form.get('emergency_contact_number', ''),
        "email_address": request.form.get('email', ''),
        "website_url": request.form.get('website', ''),
        "number_of_general_beds": request.form.get('no_beds', ''),
        "occupied_general": request.form.get('general_beds_occupied', ''),
        "number_of_icu_beds": request.form.get('icu_beds', ''),
        "occupied_icu": request.form.get('icu_beds_occupied', ''),
        "number_of_ventilators": request.form.get('ventilators', ''),
        "occupied_ventilator": request.form.get('ventilators_occupied', ''),
        "emergency_department": request.form.get('emergency_department', ''),
        "specialization": request.form.get('specialization', ''),
        "hospital_operating_hours": request.form.get('operating_hours', ''),
        "visiting_hours": request.form.get('visiting_hours', ''),
        "pharmacy_on_site": request.form.get('pharmacy_on_site', ''),
        "total_doctors": request.form.get('total_doctors', ''),
        "total_number_of_nurses": request.form.get('total_nurses', ''),
        "administrative_staff_count": request.form.get('administrative_staff', ''),
        "inventory_distributors": request.form.get('total_inventory_distributors', ''),
        "ambulance_services": request.form.get('ambulance_services', ''),
        "blood_bank": request.form.get('blood_bank', ''),
        "diagnostic_services": request.form.get('diagnostic_services', ''),
    }
    response, status = _update_hospital_record(payload)
    if status != 200:
        return response, status
    return redirect('/admin_settings')


@admin_blueprint.route('/update_hospital_data', methods=['POST'])
def update_hospital_data():
    return _update_hospital_record(request.get_json(silent=True))