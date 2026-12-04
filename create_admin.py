
from getpass import getpass
from werkzeug.security import generate_password_hash
from database import init_db, get_db_connection


def create_admin():

    init_db()

    connection = get_db_connection()

    existing_admin = connection.execute(
        "SELECT id FROM users WHERE role = ?",
        ("Administrator",)
    ).fetchone()

    if existing_admin:
        print("An administrator account already exists.")
        connection.close()
        return

    print("\n===== OPENCLINDU ADMIN SETUP =====\n")

    full_name = input("Administrator full name: ").strip()
    username = input("Choose username: ").strip()

    if not full_name or not username:
        print("Name and username cannot be empty.")
        connection.close()
        return

    password = getpass("Choose password: ")
    confirm_password = getpass("Confirm password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        connection.close()
        return

    if password != confirm_password:
        print("Passwords do not match.")
        connection.close()
        return

    password_hash = generate_password_hash(
    password,
    method="pbkdf2:sha256"
)

    try:

        connection.execute(
            """
            INSERT INTO users (
                full_name,
                username,
                password_hash,
                role
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                full_name,
                username,
                password_hash,
                "Administrator"
            )
        )

        connection.commit()

        print("\nAdministrator created successfully!")
        print("Username:", username)
        print("Role: Administrator")

    except Exception as error:

        print("Could not create administrator:", error)

    finally:
        connection.close()


if __name__ == "__main__":
    create_admin()
