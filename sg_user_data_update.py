# ============================================================
# ShotGrid User Update Daemon
# ============================================================

import os
import json
import time
import shotgun_api3

# ============================================================
# CONFIGURATION
# ============================================================

SHOTGUN_URL = "https://mystudio.shotgrid.autodesk.com"

SCRIPT_NAME = "user_update_daemon"
SCRIPT_KEY = "MY_SCRIPT_KEY"

JSON_FILE = "/mnt/pipeline/config/active_users.json"
STATE_FILE = "/mnt/pipeline/config/user_daemon_state.json"

# ============================================================
# SHOTGRID CONNECTION
# ============================================================

sg = shotgun_api3.Shotgun(SHOTGUN_URL, script_name=SCRIPT_NAME, api_key=SCRIPT_KEY)

# ============================================================
# FILE UTILITIES
# ============================================================

def ensure_directory(file_path):
    directory = os.path.dirname(file_path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory)

def load_users():
    if not os.path.exists(JSON_FILE):
        return {}
    try:
        with open(JSON_FILE, "r") as file:
            return json.load(file)

    except Exception as error:
        print("Failed to load user JSON: {}".format(error))
        return {}

# ============================================================
# SAVE USERS
# ============================================================

def save_users(users):
    ensure_directory(JSON_FILE)
    temp_file = JSON_FILE + ".tmp"
    try:
        with open(temp_file, "w") as file:
            json.dump(users, file, indent=4)
        os.replace(temp_file, JSON_FILE)

    except Exception as error:
        print("Failed to save user JSON: {}".format(error))

# ============================================================
# LOAD DAEMON STATE
# ============================================================

def load_state():
    if not os.path.exists(STATE_FILE):
        return {"last_event_id": None}

    try:
        with open(STATE_FILE, "r") as file:
            return json.load(file)

    except Exception as error:
        print("Failed to load daemon state: {}".format(error))
        return {"last_event_id": None}

# ============================================================
# SAVE DAEMON STATE
# ============================================================

def save_state(event_id):
    ensure_directory(STATE_FILE)
    state = {"last_event_id": event_id}
    temp_file = STATE_FILE + ".tmp"
    try:
        with open(temp_file, "w") as file:
            json.dump(state, file, indent=4)
        os.replace(temp_file, STATE_FILE)

    except Exception as error:
        print("Failed to save daemon state: {}".format(error))

# ============================================================
# GET DEPARTMENT NAMES
# ============================================================

def get_department_names(department):
    if not department:
        return []

    # Multiple departments
    if type(department) == list:
        departments = []
        for dept in department:
            if type(dept) == dict:
                name = dept.get("name")
                if name:
                    departments.append(name)

        return departments

    # Single department
    if type(department) == dict:
        name = department.get("name")
        if name:
            return [name]

    return []

# ============================================================
# GET PERMISSION GROUPS
# ============================================================

def get_permission_groups(permission_group):
    if not permission_group:
        return []

    # Multiple permission groups
    if type(permission_group) == list:
        groups = []
        for group in permission_group:
            if type(group) == dict:
                name = group.get("name")
                if name:
                    groups.append(name)

        return groups

    # Single permission group
    if type(permission_group) == dict:
        name = permission_group.get("name")
        if name:
            return [name]

    return []

# ============================================================
# GET USER FROM SHOTGRID
# ============================================================

def get_user(user_id):
    fields = ["id", "name", "login", "email", "department", "sg_status_list", "permission_group"]
    try:
        user = sg.find_one("HumanUser", [["id", "is", user_id]], fields)
        return user

    except Exception as error:
        print("Failed to fetch user {}: {}".format(user_id, error))
        return None

# ============================================================
# FORMAT USER DATA
# ============================================================

def format_user(user):
    if not user:
        return None

    name = user.get("name")
    if not name:
        return None

    departments = get_department_names(user.get("department"))
    permission_groups = get_permission_groups(user.get("permission_group"))
    user_data = {
        "id": user.get("id"),
        "name": user.get("name"),
        "login": user.get("login"),
        "email": user.get("email"),
        "department": departments,
        "status": user.get("sg_status_list"),
        "permission_group": permission_groups
    }

    return {name: user_data}

# ============================================================
# CHECK ACTIVE USER
# ============================================================

def is_active(user):
    if not user:
        return False

    return user.get("sg_status_list") == "act"

# ============================================================
# FIND USER BY ID
# ============================================================

def find_user_by_id(users, user_id):
    for name, data in users.items():
        if data.get("id") == user_id:
            return name

    return None

# ============================================================
# UPDATE USER
# ============================================================

def update_user(user):
    if not user:
        return

    users = load_users()
    user_id = user.get("id")
    user_name = user.get("name")

    if not user_id:
        return

    if not user_name:
        return

    # ========================================================
    # USER DEACTIVATED
    # ========================================================

    if not is_active(user):
        old_name = find_user_by_id(users, user_id)
        if old_name:
            del users[old_name]
            save_users(users)
            print("User removed because inactive:", old_name)

        return

    # ========================================================
    # ACTIVE USER
    # ========================================================

    formatted_user = format_user(user)
    if not formatted_user:
        return

    # ========================================================
    # FIND OLD NAME
    # ========================================================

    old_name = find_user_by_id(users, user_id)

    # ========================================================
    # NAME CHANGED
    # ========================================================

    if old_name and old_name != user_name:
        del users[old_name]
        print("User name changed: {} -> {}".format(old_name, user_name))

    # ========================================================
    # ADD / UPDATE USER
    # ========================================================

    users[user_name] = formatted_user[user_name]
    save_users(users)
    print("User synchronized:", user_name)

# ============================================================
# INITIAL FULL SYNC
# ============================================================

def initial_sync():
    print("=" * 60)
    print("Starting initial user synchronization...")
    print("=" * 60)

    filters = [["type", "is", "HumanUser"], ["sg_status_list", "is", "act"]]
    fields = ["id", "name", "login", "email", "department", "sg_status_list", "permission_group"]
    try:
        users = sg.find("HumanUser", filters, fields)
        user_data = {}
        for user in users:
            formatted = format_user(user)
            if formatted:
                user_data.update(formatted)

        save_users(user_data)
        print("Initial synchronization completed.")
        print("Active users:", len(user_data))

    except Exception as error:
        print("Initial synchronization failed:", error)

# ============================================================
# GET NEW EVENT LOG EVENTS
# ============================================================

def get_new_events(last_event_id=None):
    filters = [["entity", "type_is", "HumanUser"]]
    if last_event_id:
        filters.append(["id", "greater_than", last_event_id])
    fields = ["id", "event_type", "entity", "attribute_name", "meta", "created_at"]
    try:
        events = sg.find("EventLogEntry", filters, fields, order=[{"field_name": "id", "direction": "asc"}])
        return events

    except Exception as error:
        print("Failed to read ShotGrid Event Log:", error)
        return []

# ============================================================
# PROCESS EVENT
# ============================================================

def process_event(event):
    event_id = event.get("id")
    event_type = event.get("event_type")
    attribute_name = event.get("attribute_name")
    entity = event.get("entity")
    if not entity:
        return

    if entity.get("type") != "HumanUser":
        return

    user_id = entity.get("id")
    if not user_id:
        return

    print("")
    print("-" * 60)

    print("Event ID:", event_id)
    print("Event Type:", event_type)
    print("Attribute:", attribute_name)
    print("User ID:", user_id)

    # ========================================================
    # GET LATEST USER DATA
    # ========================================================

    user = get_user(user_id)

    # ========================================================
    # USER NOT FOUND
    # ========================================================

    if not user:
        users = load_users()
        old_name = find_user_by_id(users, user_id)
        if old_name:
            del users[old_name]
            save_users(users)
            print("Removed deleted user:", old_name)

        return

    # ========================================================
    # UPDATE USER
    # ========================================================

    update_user(user)

# ============================================================
# DAEMON
# ============================================================

def run_daemon():
    print("=" * 60)
    print("       SHOTGRID USER UPDATE DAEMON")
    print("=" * 60)

    state = load_state()
    last_event_id = state.get("last_event_id")

    # ========================================================
    # FIRST RUN
    # ========================================================

    if not os.path.exists(JSON_FILE):
        initial_sync()
    print("Last processed event:", last_event_id)
    print("Polling interval:", 30, "seconds")
    print("")
    print("Daemon started...")
    print("")

    # ========================================================
    # MAIN LOOP
    # ========================================================

    while True:
        try:
            events = get_new_events(last_event_id)
            if events:
                print("New events detected:", len(events))
                for event in events:
                    try:
                        process_event(event)
                        last_event_id = event.get("id")
                        save_state(last_event_id)

                    except Exception as error:
                        print("Event processing failed:", error)

            time.sleep(30)

        except KeyboardInterrupt:
            print("")
            print("Daemon stopped.")

            break


        except Exception as error:
            print("Daemon error:")
            print(error)
            time.sleep(30)
run_daemon()