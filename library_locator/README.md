# Library Navigator v2: Student catalogue + librarian dashboard

## Requirements
Python 3 only. No third-party packages needed.

## Start the project
Open a terminal in this folder and set an admin password **before** starting the server.

**Windows PowerShell:**
```powershell
$env:LIBRARY_ADMIN_PASSWORD="Choose-A-Strong-Unique-Password"
python server.py
```
**macOS/Linux:**
```bash
export LIBRARY_ADMIN_PASSWORD='Choose-A-Strong-Unique-Password'
python3 server.py
```
Visit **http://localhost:8000**. Click **Librarian login** and enter your chosen password.

## Features
- Public: search by title/author, filter by CS, ECE, Robotics, Mechanical, Civil, and view row, column, and availability. Public pages do **not** reveal borrowers' names or student IDs.
- Librarian: password login, add and edit books, change department/location/total copies, issue books to students, see active loans, and record returns.
- SQLite database (`library.db`) is automatically created with 14 example titles and sample copy counts. Borrowing and changes persist across restarts.
- If a book's initial available count is below total, those sample missing copies are illustrative and are not associated with student loan records.

## Notes and security
This is a local development project, not a public deployment. The server listens only on localhost. Admin sessions expire after 8 hours and are kept in memory. Password is read from an environment variable, not stored in code. Set a strong password. For internet deployment, add HTTPS (and Secure cookies), proper staff accounts and password hashing, CSRF defenses, rate limiting, database backups, and production-grade server infrastructure. Never publish the `library.db` file or real student records. The server blocks HTTP access to the database and Python files. A browser must use the running Python server, not open `index.html` directly.
