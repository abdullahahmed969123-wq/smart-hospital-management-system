<div align="center">

# 🏥 Smart Hospital Management System

### One platform for patients, doctors, beds, appointments, and inventory.

A full-stack hospital operations platform powered by **Flask**, **Oracle Database**, and a modern **React + Node.js** inventory module.

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-Backend-000000?logo=flask&logoColor=white)
![Oracle](https://img.shields.io/badge/Oracle-Database-F80000?logo=oracle&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Node.js](https://img.shields.io/badge/Node.js-Express-339933?logo=nodedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-Frontend-646CFF?logo=vite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

[Features](#-features) · [Architecture](#-architecture) · [Quick start](#-quick-start) · [Screenshots](#-screenshots) · [Roadmap](#-roadmap)

<!-- Add a banner or demo GIF here -->
<!-- ![Demo](docs/demo.gif) -->

</div>

---

## 💡 Why this project?

Hospitals juggle patient records, doctor schedules, bed availability, and supplies, often across disconnected tools. **Smart Hospital Management System** brings these workflows into one database-driven platform so staff spend less time on paperwork and more time on patients.

Built for the *Advanced Database Management Systems (ADMS)* course at Bahria University, Karachi, with a focus on structured data modeling and real-world workflows on Oracle Database.

> ⚠️ **Note:** The app requires an Oracle database configured with the project's expected tables. Some features will not work until the database and credentials are set up.

## ✨ Features

### 🩺 Hospital management

| | |
|---|---|
| 🧑‍⚕️ **Patients** | Registration and complete record management |
| 👨‍⚕️ **Doctors** | Doctor profiles and doctor-facing workflows |
| 📅 **Appointments** | Scheduling and management |
| 🛏️ **Beds** | Bed availability and occupancy tracking |
| 🛡️ **Dashboards** | Admin and super-admin control panels |
| 🏨 **Hospital info** | Centralized hospital information management |
| 💬 **Communication** | Feedback and contact forms |
| 🚪 **Operations** | Patient discharge and hospital operations pages |

### 📦 Inventory management

| | |
|---|---|
| 🔐 **Accounts** | Registration, login, and profile management |
| 🏷️ **Catalog** | Products, categories, brands, and sellers |
| 🔎 **Search** | Filtering, pagination, and quick updates |
| 💰 **Transactions** | Sales and purchase management |
| 📈 **History** | Sales history grouped by time period |
| 🔌 **Decoupled** | Inventory frontend and API run separately from Flask |

## 🏗️ Architecture

```mermaid
flowchart LR
    A[👤 Hospital Staff / Patients] --> B[Flask Hospital App<br/>Jinja + HTML/CSS/JS]
    A --> C[React Inventory UI<br/>Vite + Redux + Ant Design]
    C --> D[Node.js + Express API<br/>TypeScript]
    B --> E[(Oracle Database)]
    D --> E
```

## 🧰 Tech stack

| Layer | Technologies |
|---|---|
| **Hospital app** | Python, Flask, Jinja templates, HTML, CSS, JavaScript |
| **Inventory API** | Node.js, TypeScript, Express |
| **Inventory frontend** | React, TypeScript, Vite, Redux Toolkit, Ant Design |
| **Database** | Oracle Database |

## 📁 Repository structure

```text
.
├── app.py                          # Flask application entry point
├── modules/                        # Hospital routes and database helpers
├── templates/                      # Hospital application templates
├── static/                         # Hospital application assets
├── tests/                          # Python tests
├── requirements.txt                # Python dependencies
└── Inventory-management-system/
    ├── server/                     # Inventory API (Node.js, TypeScript, Express)
    └── client/                     # Inventory web frontend (React, Vite)
```

## 🚀 Quick start

### Prerequisites

- Python 3.9+
- Node.js 18+ and npm
- Oracle Database (local, Oracle XE, or remote)
- Git

### 1. Clone

```bash
git clone https://github.com/<your-username>/smart-hospital-management-system.git
cd smart-hospital-management-system
```

### 2. Prepare the database

1. Create an Oracle user/schema for the project.
2. Run the table creation scripts: `<path/to/schema.sql>`
3. (Optional) Load sample data: `<path/to/seed.sql>`

### 3. Hospital app (Flask)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

### 4. Inventory API

```bash
cd Inventory-management-system/server
npm install
npm run dev
```

### 5. Inventory frontend

```bash
cd Inventory-management-system/client
npm install
npm run dev
```

Flask typically runs at `http://127.0.0.1:5000` and Vite at `http://localhost:5173`. Adjust ports if they conflict.

## ⚙️ Configuration

Never commit real credentials. Create these `.env` files:

**Hospital app** (`.env` in project root)

```env
DB_USER=your_oracle_user
DB_PASSWORD=your_oracle_password
DB_DSN=localhost:1521/XEPDB1
SECRET_KEY=change_me
```

**Inventory API** (`Inventory-management-system/server/.env`)

```env
PORT=5000
DB_USER=your_oracle_user
DB_PASSWORD=your_oracle_password
DB_CONNECT_STRING=localhost:1521/XEPDB1
JWT_SECRET=change_me
```

> Variable names are examples. Match them to what your code reads.

## 🧪 Testing

```bash
pytest tests/
```

## 📸 Screenshots
<img width="2553" height="1208" alt="image" src="https://github.com/user-attachments/assets/1458c32c-a375-42bb-9b60-cb63e4e8232c" />
<img width="2536" height="1214" alt="image" src="https://github.com/user-attachments/assets/4b8420b7-097c-4dab-8b54-1805bbc90f7a" />
<img width="2549" height="1205" alt="image" src="https://github.com/user-attachments/assets/3b444ccc-7d58-4dbb-a323-dddef90c0f5e" />
<img width="811" height="540" alt="image" src="https://github.com/user-attachments/assets/bad2f3ce-c0d7-4077-a19a-66057211a421" />
<img width="2553" height="1210" alt="image" src="https://github.com/user-attachments/assets/9935fc9a-ebc3-412f-9042-2e53f7989e67" />


<!-- | Admin dashboard | Appointments |
|---|---|
| ![Admin](docs/screenshots/admin.png) | ![Appointments](docs/screenshots/appointments.png) | -->

## 🗺️ Roadmap

- [ ] Docker Compose setup for one-command startup
- [ ] Role-based access control improvements
- [ ] Appointment reminders (email/SMS)
- [ ] Analytics dashboard for hospital KPIs
- [ ] Unified login across hospital and inventory modules
- [ ] REST API documentation (Swagger/OpenAPI)

*Edit this list to match your real plans.*

## 🤝 Contributing

Contributions are welcome!

1. Fork the repository
2. Create a branch: `git checkout -b feature/amazing-feature`
3. Commit: `git commit -m "Add amazing feature"`
4. Push: `git push origin feature/amazing-feature`
5. Open a Pull Request

## 👤 Author

**Abdullah Ahmed Khan**
Computer Science student, Bahria University, Karachi
GitHub: [@<your-username>](https://github.com/abdullahahmed969123-wq)

## 📄 License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details.

---

<div align="center">

⭐ If you found this project useful, consider giving it a star!

</div>
