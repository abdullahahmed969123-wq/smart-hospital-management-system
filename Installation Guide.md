# Installation Guide

---

## Backend Setup (Python/Flask)

1. **Clone the repository:**
   ```sh
   git clone https://github.com/abhisek2004/Minor-Project-II-Smart-Hospital-Management-System.git
   cd Minor-Project-II-Smart-Hospital-Management-System
   ```

2. **Install dependencies:**
   ```sh
   pip install -r requirements.txt
   ```

3. **Configure Oracle and Flask:**

   ```powershell
   Copy-Item .\Inventory-management-system\server\.env.default .\Inventory-management-system\server\.env
   notepad .\Inventory-management-system\server\.env
   ```

   Replace the Oracle and secret placeholders. Flask reads this file as well as the inventory API.

4. **Start the backend server:**
   ```sh
   python app.py
   ```

5. **Visit the application:**
   - Open your browser and go to: [http://localhost:8000](http://localhost:8000)

---

## Inventory Management Project (Node.js)

### Steps to Run Inventory Management Project

1. **Configure and run the inventory API from the project root:**
   ```sh
   cd Inventory-management-system\server
   npm install
   npm run dev
   ```

2. **In a separate terminal, configure and run the inventory frontend:**
   ```sh
   cd Inventory-management-system\client
   Copy-Item .env.default .env
   npm install
   npm run dev
   ```

---

**Note:**  
- Replace the Oracle and secret placeholders with values from your own account. Do not commit credentials.
- Make sure Node.js and Python are installed on your system.
- For any issues, refer to the [SUPPORT.md](./SUPPORT.md) file.