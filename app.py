from flask import Flask, render_template, request, redirect, session, url_for, flash
from datetime import timedelta

app = Flask(__name__)
app.secret_key = "super_secret_key_123"

# --- Session Timeout ---
app.permanent_session_lifetime = timedelta(minutes=10)

@app.before_request
def make_session_permanent():
    session.permanent = True

# DATA STORAGE (DICTIONARY ONLY)
users = {}
admin_creds = {
    "username": "Dr. Quimno", 
    "password": "Heroicmanner_14"
}
appointment_id_counter = 1

def is_strong_password(password):
    if len(password) < 8: return False
    has_upper = any(char.isupper() for char in password)
    has_digit = any(char.isdigit() for char in password)
    has_special = any(char in "!@#$%^&*()-_=+[{]};:'\",<.>/? " for char in password)
    return has_upper and has_digit and has_special

# -------------------------
# PATIENT ROUTES
# -------------------------

@app.route("/")
def home():
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    global appointment_id_counter
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()
        address = request.form.get("address", "").strip()
        appt_date = request.form.get("date", "")
        appt_time = request.form.get("time", "")
        appt_type = request.form.get("type", "")

        # --- Age Validation Logic (Criterion 4) ---
        try:
            age_val = request.form.get("age", "")
            if not age_val:
                flash("Age field cannot be empty.", "error")
                return render_template("register.html")
            
            age = int(age_val)
            if age < 1 or age > 120:
                flash("Invalid Age! Please enter an age between 1 and 120.", "error")
                return render_template("register.html")
        except ValueError:
            flash("Age must be a whole number.", "error")
            return render_template("register.html")

        # --- Manual Empty Field Check (No 'required' attribute) ---
        if not all([username, password, name, address, appt_date, appt_time]):
            flash("All fields are required.", "error")
            return render_template("register.html")

        if username in users:
            flash("Username already exists.", "error")
            return render_template("register.html")

        if not is_strong_password(password):
            flash("Weak password! Use 8+ chars, Uppercase, Number, and Symbol.", "error")
            return render_template("register.html")

        users[username] = {
            "password": password,
            "name": name,
            "age": age,
            "address": address,
            "appointments": [{
                "id": appointment_id_counter,
                "date": appt_date,
                "time": appt_time,
                "type": appt_type,
                "status": "Pending",
                "admin_notes": ""
            }],
            "failed_attempts": 0,
            "locked": False
        }
        appointment_id_counter += 1
        flash("Account created! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please fill out all fields.", "error")
            return render_template("login.html")

        if username.lower() == admin_creds["username"].lower() and password == admin_creds["password"]:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin_panel"))

        username_lower = username.lower()
        if username_lower in users:
            user = users[username_lower]
            if user["locked"]:
                flash("Account locked. Contact Admin.", "error")
                return render_template("login.html")
            
            if user["password"] == password:
                session.clear()
                session["username"] = username_lower
                user["failed_attempts"] = 0 
                return redirect(url_for("dashboard"))
            else:
                user["failed_attempts"] += 1
                if user["failed_attempts"] >= 3:
                    user["locked"] = True
                    flash("ACCOUNT LOCKED. Too many failed attempts.", "error")
                else:
                    flash("Incorrect credentials.", "error")
                return render_template("login.html")
        
        flash("Incorrect credentials.", "error")
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "username" not in session: return redirect(url_for("login"))
    user_data = users[session["username"]]
    
    filter_date = request.args.get("date")
    filter_type = request.args.get("type")
    
    filtered_appts = user_data["appointments"]
    if filter_date:
        filtered_appts = [a for a in filtered_appts if a["date"] == filter_date]
    if filter_type:
        filtered_appts = [a for a in filtered_appts if a["type"] == filter_type]
        
    return render_template("dashboard.html", user=user_data, appointments=filtered_appts)

@app.route("/profile/update", methods=["POST"])
def update_profile():
    if "username" not in session: return redirect(url_for("login"))
    u = users[session["username"]]
    
    # Age Validation for profile updates
    try:
        age_input = request.form.get("age")
        if age_input:
            new_age = int(age_input)
            if 1 <= new_age <= 120:
                u["age"] = new_age
            else:
                flash("Age must be between 1 and 120.", "error")
                return redirect(url_for("dashboard"))
    except ValueError:
        flash("Invalid age format.", "error")
        return redirect(url_for("dashboard"))

    u["name"] = request.form.get("name")
    u["address"] = request.form.get("address")
    flash("Profile Updated!", "success")
    return redirect(url_for("dashboard"))

@app.route("/book", methods=["POST"])
def book_appointment():
    global appointment_id_counter
    if "username" not in session: return redirect(url_for("login"))
    
    date = request.form.get("date")
    time = request.form.get("time")
    if not date or not time:
        flash("Please select a valid date and time.", "error")
        return redirect(url_for("dashboard"))

    new_appt = {
        "id": appointment_id_counter,
        "date": date,
        "time": time,
        "type": request.form.get("type"),
        "status": "Pending",
        "admin_notes": ""
    }
    users[session["username"]]["appointments"].append(new_appt)
    appointment_id_counter += 1
    flash("Appointment Booked!", "success")
    return redirect(url_for("dashboard"))

# -------------------------
# ADMIN ROUTES
# -------------------------

@app.route("/admin")
def admin_panel():
    if not session.get("admin"): return redirect(url_for("login"))
    
    search_q = request.args.get("search", "").lower()
    filtered_users = {k: v for k, v in users.items() if search_q in v['name'].lower() or search_q in k} if search_q else users

    stats = {"total": 0, "pending": 0, "confirmed": 0}
    for u in users.values():
        for a in u["appointments"]:
            stats["total"] += 1
            if a["status"] == "Pending": stats["pending"] += 1
            elif a["status"] == "Confirmed": stats["confirmed"] += 1
            
    return render_template("admin.html", users=filtered_users, stats=stats)

@app.route("/approve/<username>/<int:appt_id>")
def approve_appt(username, appt_id):
    if not session.get("admin"): return redirect(url_for("login"))
    for a in users.get(username, {}).get("appointments", []):
        if a["id"] == appt_id: a["status"] = "Confirmed"
    return redirect(url_for("admin_panel"))

@app.route("/reject/<username>/<int:appt_id>")
def reject_appt(username, appt_id):
    if not session.get("admin"): return redirect(url_for("login"))
    for a in users.get(username, {}).get("appointments", []):
        if a["id"] == appt_id: a["status"] = "Cancelled"
    return redirect(url_for("admin_panel"))

@app.route("/admin/approve_all", methods=["POST"])
def approve_all():
    if not session.get("admin"): return redirect(url_for("login"))
    for u in users.values():
        for a in u["appointments"]:
            if a["status"] == "Pending": a["status"] = "Confirmed"
    flash("All Pending Approved!", "success")
    return redirect(url_for("admin_panel"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)