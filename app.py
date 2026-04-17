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
        age_val = request.form.get("age", "").strip()
        appt_date = request.form.get("date", "")
        appt_time = request.form.get("time", "")
        appt_type = request.form.get("type", "")

        # MANUALLY PREVENTING ADMIN NAME HIJACKING
        if username == admin_creds["username"].lower():
            flash("Username reserved for administrators.", "error")
            return render_template("register.html")

        if not all([username, password, name, address, age_val, appt_date, appt_time, appt_type]):
            flash("All fields are required.", "error")
            return render_template("register.html")

        try:
            age = int(age_val)
            if age < 1 or age > 120:
                flash("Invalid Age! Please enter between 1 and 120.", "error")
                return render_template("register.html")
        except ValueError:
            flash("Age must be a whole number.", "error")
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

        # ADMIN LOGIN PRIORITY
        if username.lower() == admin_creds["username"].lower() and password == admin_creds["password"]:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin_panel"))

        # PATIENT LOGIN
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
    return render_template("dashboard.html", user=user_data, appointments=user_data["appointments"])

@app.route("/profile/update", methods=["POST"])
def update_profile():
    if "username" not in session: return redirect(url_for("login"))
    
    old_username = session["username"]
    new_username = request.form.get("username", "").strip().lower()
    new_password = request.form.get("password", "").strip()
    new_name = request.form.get("name", "").strip()
    new_address = request.form.get("address", "").strip()
    new_age_input = request.form.get("age", "").strip()

    if not all([new_username, new_password, new_name, new_address, new_age_input]):
        flash("Update failed: Fields cannot be empty.", "error")
        return redirect(url_for("dashboard"))

    try:
        new_age = int(new_age_input)
        if not (1 <= new_age <= 120):
            flash("Age must be between 1 and 120.", "error")
            return redirect(url_for("dashboard"))
    except ValueError:
        flash("Invalid age format.", "error")
        return redirect(url_for("dashboard"))

    if new_username != old_username and (new_username in users or new_username == admin_creds["username"].lower()):
        flash("Username unavailable.", "error")
        return redirect(url_for("dashboard"))

    user_data = users.pop(old_username)
    user_data.update({"password": new_password, "name": new_name, "address": new_address, "age": new_age})
    
    users[new_username] = user_data
    session["username"] = new_username
    flash("Credentials updated!", "success")
    return redirect(url_for("dashboard"))

@app.route("/book", methods=["POST"])
def book_appointment():
    global appointment_id_counter
    if "username" not in session: return redirect(url_for("login"))
    date, time, appt_type = request.form.get("date"), request.form.get("time"), request.form.get("type")

    if not all([date, time, appt_type]):
        flash("Booking failed: Missing details.", "error")
        return redirect(url_for("dashboard"))

    new_appt = {
        "id": appointment_id_counter,
        "date": date, "time": time, "type": appt_type,
        "status": "Pending", "admin_notes": ""
    }
    users[session["username"]]["appointments"].append(new_appt)
    appointment_id_counter += 1
    flash("Appointment Booked!", "success")
    return redirect(url_for("dashboard"))

@app.route("/edit_appointment/<int:appt_id>", methods=["GET", "POST"])
def edit_appointment(appt_id):
    if "username" not in session: return redirect(url_for("login"))
    user_appts = users[session["username"]]["appointments"]
    appt = next((a for a in user_appts if a["id"] == appt_id), None)
    
    if request.method == "POST":
        date, time, appt_type = request.form.get("date"), request.form.get("time"), request.form.get("type")
        if not all([date, time, appt_type]):
            flash("Update failed.", "error")
            return render_template("edit_appointment.html", appt=appt)
        
        appt.update({"date": date, "time": time, "type": appt_type})
        flash("Appointment updated!", "success")
        return redirect(url_for("dashboard"))
    return render_template("edit_appointment.html", appt=appt)

@app.route("/delete_appointment/<int:appt_id>")
def delete_appointment(appt_id):
    if "username" not in session and not session.get("admin"): return redirect(url_for("login"))
    
    if session.get("admin"):
        for uname in users:
            users[uname]["appointments"] = [a for a in users[uname]["appointments"] if a["id"] != appt_id]
        flash(f"Appointment #{appt_id} deleted.", "success")
        return redirect(url_for("admin_panel"))

    u_appts = users[session["username"]]["appointments"]
    users[session["username"]]["appointments"] = [a for a in u_appts if a["id"] != appt_id]
    flash("Appointment removed.", "success")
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

# NEW: ROUTE FOR ADMIN NOTES
@app.route("/admin/add_note/<username>/<int:appt_id>", methods=["POST"])
def add_admin_note(username, appt_id):
    if not session.get("admin"): return redirect(url_for("login"))
    note_text = request.form.get("note", "").strip()
    
    if username in users:
        for appt in users[username]["appointments"]:
            if appt["id"] == appt_id:
                appt["admin_notes"] = note_text
                flash(f"Note updated for {username}.", "success")
                break
    return redirect(url_for("admin_panel"))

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

@app.route("/admin/edit_user/<username>", methods=["POST"])
def admin_edit_user(username):
    if not session.get("admin"): return redirect(url_for("login"))
    new_username = request.form.get("new_username", "").strip().lower()
    new_status = request.form.get("status", "").strip()

    if not new_username:
        flash("Username cannot be empty.", "error")
        return redirect(url_for("admin_panel"))

    if username in users:
        user_data = users.pop(username)
        user_data["locked"] = (new_status == "Locked")
        users[new_username] = user_data
        flash(f"User updated to {new_username}.", "success")
    
    return redirect(url_for("admin_panel"))

@app.route("/admin/delete_user/<username>")
def admin_delete_user(username):
    if not session.get("admin"): return redirect(url_for("login"))
    if username in users:
        del users[username]
        flash(f"User {username} deleted.", "success")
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